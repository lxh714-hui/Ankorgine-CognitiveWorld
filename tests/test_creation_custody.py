"""Creation custody evidence, independent of business acceptance."""
from concurrent.futures import Future
from threading import RLock
from types import SimpleNamespace

import pytest

from cognitive_world.runtime.creation_custody import (
    CreationAttempt, retain_creation_resource,
)


@pytest.fixture(autouse=True)
def isolated_warmup_admissions(monkeypatch):
    from anchor_desktop import model_warmup

    monkeypatch.setattr(model_warmup, "_ADMISSIONS", [])


def _historical_warmup_subscription(view, attempt, job, *, retained=True):
    """Seed a historical fact for tests, never a current authorized operation."""
    from anchor_desktop.model_warmup import WarmupSubscription
    item = WarmupSubscription(attempt, job)
    view._attempts[attempt.attempt_id] = attempt
    view._subscriptions.append(item)
    if retained:
        attempt.retain(item.subscription_id, item)
    return item


def _warmup_history(view, *attempts):
    return (
        view.view_id, dict(view._attempts), set(view._detached_attempts),
        tuple(view._subscriptions), tuple(dict(vars(s)) for s in view._subscriptions),
        tuple((a.attempt_id, a.owner_id, a.continuing_bearer, a.resources,
               a.resource_evidence, a.execution_evidence, a.failures) for a in attempts),
    )


@pytest.fixture
def detach_scope():
    from anchor_desktop.model_warmup import LocalModelWarmup

    view, job = LocalModelWarmup(), Future()
    job.warmup_job_id = "historical-detach-job"
    attempts = [CreationAttempt("gateway", ("historical", i)) for i in range(3)]
    items = [_historical_warmup_subscription(view, attempt, job) for attempt in attempts]
    return view, job, attempts, items


def test_detach_claim_failure_has_no_effects(detach_scope, monkeypatch):
    view, job, attempts, items = detach_scope
    failure = RuntimeError("claim publication failure")

    class UnavailableHistory(list):
        def append(self, operation):
            raise failure

    monkeypatch.setattr(view, "_detach_operations", UnavailableHistory())
    before = _warmup_history(view, *attempts)
    for call in (view.detach, view.start, view.close):
        with pytest.raises(RuntimeError) as caught:
            call()
        assert caught.value is failure
        assert _warmup_history(view, *attempts) == before
    assert view._detach_claim_traceback is not None
    assert not job.cancelled()


@pytest.mark.parametrize("break_mapping", ["missing_before", "missing_after", "replacement", "wrong_resource"])
def test_detach_requires_original_attempt_and_subscription(detach_scope, monkeypatch, break_mapping):
    view, job, attempts, items = detach_scope
    first, second, third = items
    original = attempts[0]
    replacement = CreationAttempt("another-owner", original.request)
    before = original.resource_evidence, original.execution_evidence
    if break_mapping == "missing_before":
        del view._attempts[first.attempt_id]
    elif break_mapping == "wrong_resource":
        original._resources[first.subscription_id] = second
        before = original.resource_evidence, original.execution_evidence

    detach = first.detach

    def detach_then_change_mapping():
        detach()
        if break_mapping == "missing_after":
            del view._attempts[first.attempt_id]
        elif break_mapping == "replacement":
            view._attempts[first.attempt_id] = replacement

    monkeypatch.setattr(first, "detach", detach_then_change_mapping)
    expected = KeyError if break_mapping.startswith("missing") else PermissionError
    with pytest.raises(expected) as caught:
        view.detach()
    operation = view._current_detach_operation
    assert operation.items[0].subscription is first
    assert operation.items[0].attempt is (None if break_mapping == "missing_before" else original)
    if break_mapping == "replacement":
        assert operation.items[0].observed_attempt is replacement
    assert operation.items[0].effect == "known_detached"
    assert operation.items[0].evidence == "not_invoked"
    assert first.detached and not second.detached and not third.detached
    assert (original.resource_evidence, original.execution_evidence) == before
    assert replacement.resources == ()
    after = _warmup_history(view, *attempts)
    for call in (view.detach, view.start, view.close):
        with pytest.raises(expected) as repeated:
            call()
        assert repeated.value is caught.value
        assert _warmup_history(view, *attempts) == after
    assert not view._closed and not job.cancelled()


@pytest.mark.parametrize("aggregate_failure", [False, True])
def test_detach_partial_evidence_failure_stops_and_preserves_primary(
    detach_scope, monkeypatch, aggregate_failure,
):
    view, job, attempts, items = detach_scope
    attempt = attempts[1]
    original_mapping = dict(view._attempts)
    primary = RuntimeError("resource evidence failure")
    secondary = ValueError("local failure recording failed")
    resource_before = attempt.resource_evidence
    events_before = attempt.execution_evidence
    calls = []

    def fail(*args):
        calls.append(args)
        raise primary

    monkeypatch.setattr(attempt, "note" if aggregate_failure else "resource_effect", fail)

    def fail_record(*args):
        # The saved traceback begins at the resource-call boundary. Propagation
        # to the operation handler can add outer frames to the exception.
        recorded = view._current_detach_operation.traceback
        traceback = primary.__traceback__
        assert recorded is not None
        while traceback is not None and traceback is not recorded:
            traceback = traceback.tb_next
        assert traceback is recorded
        raise secondary

    monkeypatch.setattr(view, "_record_item_failure", fail_record)
    with pytest.raises(RuntimeError) as caught:
        view.detach()
    operation = view._current_detach_operation
    first_traceback = operation.traceback
    assert caught.value is primary
    assert first_traceback is not None
    assert operation.recording_failure is secondary
    assert operation.recording_traceback is not None
    assert operation.failed_item is operation.items[1]
    assert [i.evidence for i in operation.items] == ["returned", "raised_unknown", "not_invoked"]
    assert operation.items[2].invocation == "unentered"
    assert [item.detached for item in items] == [True, True, False]
    assert attempt.execution_evidence == events_before
    if aggregate_failure:
        assert attempt.resource_evidence[0][2][:-1] == resource_before[0][2]
        assert attempt.resource_evidence[0][2][-1] == (
            "disposal_confirmed", (view.view_id, "subscription_detached_only"),
        )
    else:
        assert attempt.resource_evidence == resource_before
    for call in (view.detach, view.start, view.close):
        with pytest.raises(RuntimeError) as repeated:
            call()
        assert repeated.value is primary and operation.traceback is first_traceback
    assert len(calls) == 1 and not view._closed and not job.cancelled()
    assert view._attempts == original_mapping


def test_detach_evidence_call_is_pending_until_it_returns(detach_scope, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event

    view, _, attempts, _ = detach_scope
    attempt = attempts[0]
    original_effect = attempt.resource_effect
    entered, finish = Event(), Event()
    evidence_before = attempt.resource_evidence

    def pause(*args):
        entered.set()
        assert finish.wait(5)
        original_effect(*args)

    monkeypatch.setattr(attempt, "resource_effect", pause)
    with ThreadPoolExecutor(max_workers=2) as pool:
        worker = pool.submit(view.detach)
        try:
            assert entered.wait(3)
            with view._operation_lock:
                operation = view._current_detach_operation
                assert operation.items[0].evidence == "entered_pending"
                assert operation.items[1].evidence == "not_invoked"
            with pytest.raises(BlockingIOError):
                pool.submit(view.close).result(timeout=2)
            assert attempt.resource_evidence == evidence_before
        finally:
            finish.set()
        assert worker.result(timeout=3) is None
    assert operation.items[0].evidence == "returned"
    recorded = attempt.resource_evidence
    assert len(recorded[0][2]) == len(evidence_before[0][2]) + 1
    assert view.detach() is None and view.close() is None
    assert attempt.resource_evidence == recorded


@pytest.mark.parametrize("publish_first", [False, True])
def test_detach_post_return_publication_failure_never_claims_resource_raise(
    detach_scope, monkeypatch, publish_first,
):
    view, _, attempts, items = detach_scope
    attempt = attempts[0]
    original_publish = view._publish_evidence_outcome
    failure = RuntimeError("local evidence publication failed")
    resource_before = attempt.resource_evidence
    aggregate_before = attempt.execution_evidence

    def fail_publish(item, outcome):
        assert item.subscription is items[0]
        assert outcome == "returned"
        if publish_first:
            original_publish(item, outcome)
        raise failure

    monkeypatch.setattr(view, "_publish_evidence_outcome", fail_publish)
    with pytest.raises(RuntimeError) as caught:
        view.detach()
    operation = view._current_detach_operation
    traceback = operation.traceback
    assert caught.value is operation.failure is failure
    assert traceback is not None and operation.recording_failure is None
    assert operation.items[0].evidence == ("returned" if publish_first else "entered_pending")
    recorded = attempt.resource_evidence
    aggregate = attempt.execution_evidence
    assert len(recorded[0][2]) == len(resource_before[0][2]) + 1
    assert len(aggregate) == len(aggregate_before) + 1
    assert items[0].detached and not items[1].detached
    for call in (view.detach, view.start, view.close):
        with pytest.raises(RuntimeError) as repeated:
            call()
        assert repeated.value is failure and operation.traceback is traceback
    assert attempt.resource_evidence == recorded
    assert attempt.execution_evidence == aggregate
    assert not view._closed


def test_detach_resource_raise_survives_outcome_publication_failure(detach_scope, monkeypatch):
    view, _, attempts, _ = detach_scope
    failure = RuntimeError("resource call failed")
    recording_failure = ValueError("outcome publication failed")

    def fail_effect(*args):
        raise failure

    def fail_publish(item, outcome):
        assert outcome == "raised_unknown"
        raise recording_failure

    monkeypatch.setattr(attempts[0], "resource_effect", fail_effect)
    monkeypatch.setattr(view, "_publish_evidence_outcome", fail_publish)
    with pytest.raises(RuntimeError) as caught:
        view.detach()
    operation = view._current_detach_operation
    assert caught.value is operation.failure is failure
    assert operation.traceback is not None
    assert operation.recording_failure is recording_failure
    assert operation.recording_traceback is not None
    assert operation.items[0].evidence == "entered_pending"
    assert operation.items[1].invocation == "unentered"


def test_historical_detached_gap_blocks_following_items_in_new_scope(detach_scope, monkeypatch):
    from anchor_desktop import model_warmup
    from cognitive_world.player.input_understanding import OllamaPlayerInputUnderstandingProvider

    view, job, attempts, items = detach_scope
    provider = OllamaPlayerInputUnderstandingProvider("http://127.0.0.1:11434/v1", "historical-gap", 1)
    key = ("ollama", provider.base_url.rstrip("/"), provider.model)
    monkeypatch.setattr(model_warmup, "_JOBS", {key: job})
    assert view.detach() is None
    earlier, = view._detach_operations
    view.start(provider)
    gap, later = [CreationAttempt("gateway", ("historical", name)) for name in ("gap", "later")]
    _historical_warmup_subscription(view, gap, job).detach()
    later_item = _historical_warmup_subscription(view, later, job)
    before = _warmup_history(view, *attempts, gap, later)
    with pytest.raises(RuntimeError, match="historical.*unresolved") as caught:
        view.detach()
    operation = view._current_detach_operation
    assert view._detach_operations == [earlier, operation]
    assert earlier.state == "returned" and earlier.scope != operation.scope
    assert operation.state == "unknown"
    assert [i.invocation for i in operation.items] == ["unentered"] * 2
    for call in (view.detach, view.start, view.close):
        with pytest.raises(RuntimeError) as repeated:
            call()
        assert repeated.value is caught.value
    assert _warmup_history(view, *attempts, gap, later) == before
    assert not later_item.detached
    assert not view._closed and not job.cancelled()


def test_detach_call_that_raises_does_not_replay_an_unknown_effect(detach_scope, monkeypatch):
    view, _, attempts, items = detach_scope
    first = items[0]
    original = first.detach
    failure = RuntimeError("local detach interrupted")

    def interrupted():
        original()
        raise failure

    monkeypatch.setattr(first, "detach", interrupted)
    evidence = attempts[0].resource_evidence
    for call in (view.detach, view.close):
        with pytest.raises(RuntimeError) as caught:
            call()
        assert caught.value is failure
    operation = view._current_detach_operation
    assert operation.items[0].invocation == "raised"
    assert operation.items[0].effect == "unknown"
    assert operation.items[0].evidence == "not_invoked"
    assert first.detached and not items[1].detached
    assert attempts[0].resource_evidence == evidence


def test_detach_scopes_keep_history_and_reuse_the_shared_job(detach_scope, monkeypatch):
    from anchor_desktop import model_warmup
    from cognitive_world.player.input_understanding import OllamaPlayerInputUnderstandingProvider

    view, job, attempts, items = detach_scope
    provider = OllamaPlayerInputUnderstandingProvider("http://127.0.0.1:11434/v1", "scope", 1)
    key = ("ollama", provider.base_url.rstrip("/"), provider.model)
    monkeypatch.setattr(model_warmup, "_JOBS", {key: job})
    view.start(provider)
    assert view.detach() is None
    first, = view._detach_operations
    before = _warmup_history(view, *attempts)
    assert view.detach() is None
    assert _warmup_history(view, *attempts) == before
    view.start(provider)
    assert view._job is job
    newly_observed_attempt = CreationAttempt("gateway", ("historical", "new scope"))
    item = _historical_warmup_subscription(view, newly_observed_attempt, job)
    assert view.detach() is None
    previous, second = view._detach_operations
    assert previous is first and first.scope != second.scope
    assert all(record.subscription is original for record, original in zip(first.items, items))
    assert len(second.items) == 1 and second.items[0].subscription is item
    assert _warmup_history(view, *attempts)[-1] == before[-1]
    assert view.close() is None and view.close() is None
    assert view._current_detach_operation is second
    assert view.status().state == "closed"
    assert view._attempts[newly_observed_attempt.attempt_id] is newly_observed_attempt
    assert all(view._attempts[a.attempt_id] is a for a in attempts)
    assert not job.cancelled()


@pytest.mark.parametrize("operation", ["detach", "close", "start"])
def test_warmup_operation_rejects_reentrant_and_concurrent_requests(
    detach_scope, monkeypatch, operation,
):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event

    view, job, attempts, items = detach_scope
    entered, finish = Event(), Event()
    calls = (view.detach, view.close, view.start)
    original = view._start_reserved_binding if operation == "start" else items[0].detach

    def pause(*args, **kwargs):
        for call in calls:
            with pytest.raises(BlockingIOError):
                call()
        entered.set()
        assert finish.wait(5)
        return original(*args, **kwargs)

    if operation == "start":
        monkeypatch.setattr(view, "_start_reserved_binding", pause)
        monkeypatch.delenv("COGNITIVEWORLD_INPUT_UNDERSTANDING_PROVIDER", raising=False)
    else:
        monkeypatch.setattr(items[0], "detach", pause)
    with ThreadPoolExecutor(max_workers=2) as pool:
        running = pool.submit(getattr(view, operation))
        try:
            assert entered.wait(3)
            for call in calls:
                with pytest.raises(BlockingIOError):
                    pool.submit(call).result(timeout=2)
            assert not view._closed
        finally:
            finish.set()
        assert running.result(timeout=3) is None
    assert view._closed is (operation == "close")
    if operation == "close":
        assert view.start() is None
        assert view.status().state == "closed"
    assert len(view._detach_operations) == (0 if operation == "start" else 1)
    assert all(view._attempts[a.attempt_id] is a for a in attempts)
    assert not job.cancelled()


def test_exact_attempt_detach_never_inspects_its_argument(detach_scope):
    view, _, attempts, _ = detach_scope

    class Uninspectable:
        def __getattribute__(self, name):
            pytest.fail("exact detach inspected its argument")

    before = _warmup_history(view, *attempts)
    fields = dict(vars(view))
    for value in (None, Uninspectable(), *attempts):
        with pytest.raises(PermissionError):
            view.detach_attempt(value)
    assert vars(view) == fields
    assert _warmup_history(view, *attempts) == before
    assert view._detach_operations == []


def test_equal_requests_are_independent_and_keep_original_owner():
    first = CreationAttempt("gateway", ("new", "world"))
    second = CreationAttempt("gateway", first.request)
    assert first.attempt_id != second.attempt_id
    assert first.owner_id == second.owner_id == "gateway"
    assert first.release_blockers == ("creation_execution_not_terminated",)


def test_exact_custody_cannot_be_replaced_and_does_not_escape_context():
    attempt = CreationAttempt("gateway", ("restore", "save"))
    resource = object()
    with attempt.execution():
        assert retain_creation_resource("runtime", resource) is resource
        retain_creation_resource("runtime", resource)
        with pytest.raises(PermissionError):
            retain_creation_resource("runtime", object())
    retain_creation_resource("outside", object())
    assert attempt.resources == (("runtime", resource),)


@pytest.mark.parametrize("kind", [ValueError, KeyboardInterrupt, SystemExit])
def test_failure_identity_traceback_and_custody_survive(kind):
    attempt = CreationAttempt("gateway", ("new", "world"))
    resource, failure = object(), kind("original")
    with pytest.raises(kind) as caught:
        with attempt.execution():
            retain_creation_resource("runtime", resource)
            raise failure
    assert caught.value is failure
    assert attempt.failures[0].error is failure
    assert attempt.failures[0].traceback is not None
    assert attempt.resources == (("runtime", resource),)
    assert "failure_reconciliation_unproven" in attempt.release_blockers


def test_foreground_adoption_is_exact_and_does_not_release_resources():
    attempt = CreationAttempt("gateway", ("new", "world"))
    result = object()
    attempt.returned(result)
    with pytest.raises(PermissionError):
        attempt.adopted(object())
    assert "unadopted_result" in attempt.release_blockers
    attempt.adopted(result)
    assert "unadopted_result" not in attempt.release_blockers
    assert "resource_disposition_unproven" in attempt.release_blockers


def test_public_result_does_not_complete_creation_worker():
    attempt = CreationAttempt("gateway", ("new", "world"))
    public = Future()
    public.set_result("ready")
    assert "creation_execution_not_terminated" in attempt.release_blockers


@pytest.mark.parametrize("mode", ["ready", "unconfigured", "custom", "start_failure"])
@pytest.mark.parametrize("submit_fails", [False, True])
def test_gateway_acquires_before_warmup_and_preserves_submission_failure(monkeypatch, mode, submit_fails):
    from anchor_desktop.product_gateway import DesktopProductGateway
    from anchor_desktop import model_warmup
    from cognitive_world.player.input_understanding import OllamaPlayerInputUnderstandingProvider

    gateway = object.__new__(DesktopProductGateway)
    gateway._lock = RLock()
    gateway._closed = False
    gateway._init_claims()
    gateway._creation_owner_id = "original-gateway"
    gateway._creation_attempts = {}
    failure = RuntimeError("executor rejected submission")
    start_failure = RuntimeError("worker start failed")
    observed = []
    submitted = []
    public = Future()
    view = model_warmup.LocalModelWarmup()
    provider = OllamaPlayerInputUnderstandingProvider("http://127.0.0.1:11434/v1", "gateway-isolation", 1)
    key = ("ollama", provider.base_url, provider.model)
    old = Future()
    old.warmup_job_id = "historical-gateway-job"
    old.set_result(model_warmup.ModelWarmupStatus("ready"))
    monkeypatch.setattr(model_warmup, "_JOBS", {key: old})
    historical = CreationAttempt("old-owner", ("unrelated",))
    _historical_warmup_subscription(view, historical, old)
    before = _warmup_history(view, historical)
    monkeypatch.delenv("COGNITIVEWORLD_INPUT_UNDERSTANDING_PROVIDER", raising=False)

    def forbidden(*args, **kwargs):
        pytest.fail("unexpected Provider request")

    def fail_start(worker):
        raise start_failure

    monkeypatch.setattr(model_warmup, "_post_loopback_json", forbidden)
    monkeypatch.setattr(model_warmup.Thread, "start", fail_start)
    if mode == "start_failure":
        model_warmup._JOBS.clear()
    actual_start = view.start

    def warmup(provider):
        records = gateway.creation_attempts()
        assert len(records) == 1
        observed.append(records[0])
        actual_start(provider)

    def submit(work):
        assert observed[0] is gateway.creation_attempts()[0]
        submitted.append(work)
        if submit_fails:
            raise failure
        return public

    monkeypatch.setattr(view, "start", warmup)
    gateway._warmup = view
    gateway._input_understanding_provider = None if mode == "unconfigured" else object() if mode == "custom" else provider
    gateway._executor = SimpleNamespace(submit=submit)
    if mode == "start_failure" or submit_fails:
        with pytest.raises(RuntimeError) as caught:
            gateway._submit_creation(("new_world", "world"), lambda attempt: None)
        expected = start_failure if mode == "start_failure" else failure
        assert caught.value is expected
    else:
        gateway._submit_creation(("new_world", "world"), lambda attempt: None)
    record, = gateway.creation_attempts()
    assert record.owner_id == "original-gateway"
    assert _warmup_history(view, historical) == before
    assert record.resources == ()
    facts = [fact for fact, detail in record.execution_evidence]
    assert "responsibility_acquired" in facts and "worker_started" not in facts
    assert not any(fact.startswith("resource_") or fact == "warmup_readiness_view" for fact in facts)
    if mode == "start_failure":
        assert not submitted
        assert "submission_not_requested" in facts
        assert view._job.warmup_failures[0][0] is start_failure
        assert view._job.warmup_failures[0][1] is not None
    elif submit_fails:
        assert len(submitted) == 1
        assert "submission_not_confirmed" in facts and "result_unknown" in facts
    else:
        assert len(submitted) == 1
        assert record.submitted_future is public and gateway._entry is public
        assert "submission_accepted" in facts
    if mode == "start_failure" or submit_fails:
        assert record.failures[0].error is expected
        assert record.failures[0].traceback is not None
    if mode == "unconfigured":
        assert view.status().state == "not_configured"
    elif mode == "custom":
        assert view.status().state == "not_required"
    elif mode == "ready":
        assert view._job is old and view.status().state == "ready"
    assert record.release_blockers


def test_foreground_future_replacement_keeps_each_original_attempt():
    from anchor_desktop.product_gateway import DesktopProductGateway

    gateway = object.__new__(DesktopProductGateway)
    gateway._lock = RLock()
    gateway._closed = False
    gateway._init_claims()
    gateway._creation_owner_id = "original-gateway"
    gateway._creation_attempts = {}
    gateway._warmup = SimpleNamespace(start=lambda provider: None)
    gateway._input_understanding_provider = None
    queued = []

    def submit(work):
        future = Future()
        queued.append((work, future))
        return future

    gateway._executor = SimpleNamespace(submit=submit)
    results = [object(), object()]
    attempts = [gateway._submit_creation(("new_world", "same"),
                lambda attempt, result=result: (attempt.returned(result), result)[1])
                for result in results]
    for work, future in reversed(queued):
        future.set_result(work())
    assert gateway.creation_attempts() == tuple(attempts)
    assert attempts[0].attempt_id != attempts[1].attempt_id
    assert attempts[0].resources == (("session", results[0]),)
    assert attempts[1].resources == (("session", results[1]),)
    assert all("unadopted_result" in attempt.release_blockers for attempt in attempts)


def facts(attempt):
    return [fact for fact, detail in attempt.execution_evidence]


def test_exact_done_future_without_body_exit_is_unknown():
    attempt = CreationAttempt("gateway", ("new",))
    future = Future()
    attempt.submission_accepted(future)
    future.set_result(None)
    attempt.worker_exited(future)
    assert "worker_exit_unknown" in facts(attempt)
    assert "creation_execution_not_terminated" in attempt.release_blockers
    assert "callback_started" in facts(attempt)
    assert facts(attempt)[-1] == "callback_finished"
    with pytest.raises(PermissionError):
        attempt.worker_exited(Future())


def test_queued_cancel_is_distinct_from_started_execution():
    attempt = CreationAttempt("gateway", ("new",))
    future = Future()
    attempt.submission_accepted(future)
    future.add_done_callback(attempt.worker_exited)
    assert attempt.cancel()
    assert not future.set_running_or_notify_cancel()
    assert "worker_started" not in facts(attempt)
    assert "worker_confirmed_not_started" in facts(attempt)
    assert "cancellation_accepted" in facts(attempt)


def test_running_cancel_close_and_late_result_keep_original_attempt(tmp_path, monkeypatch):
    from threading import Event
    from anchor_desktop.product_gateway import DesktopProductGateway
    from anchor_desktop import product_gateway

    started, finish = Event(), Event()
    result = SimpleNamespace(close=lambda: None)

    def build(*args, **kwargs):
        started.set()
        assert finish.wait(3)
        return result

    monkeypatch.setattr(product_gateway, "start_new_world", build)
    gateway = DesktopProductGateway(saves_root=tmp_path, trust_supplier=lambda: object(),
                                    input_understanding_provider=object())
    try:
        gateway.begin_world("rain-harbor")
        attempt, = gateway.creation_attempts()
        assert started.wait(2)
        assert not attempt.cancel()
        gateway.close()
        assert gateway.creation_release_blockers()
        assert attempt.continuing_bearer == attempt.owner_id
        original = next(op for op in gateway.lifecycle_evidence().operations if op.kind == "creation")
        assert original.stages[-1].future[:2] == (id(attempt.submitted_future), "PENDING")
        gateway._entry = None
        gateway._active = None
        assert gateway.creation_attempts() == (attempt,)
        finish.set()
        assert attempt.submitted_future.result(timeout=3) is result
        gateway._executor.shutdown(wait=True)
        assert "worker_callable_exited" in facts(attempt)
        assert "result_produced" in facts(attempt)
        assert dict(attempt.resources)["session"] is result
        evidence = gateway.lifecycle_evidence()
        completed = next(op for op in evidence.operations if op.identity == original.identity)
        assert completed.stages[-1].future[:2] == (id(attempt.submitted_future), "SUCCEEDED")
        assert evidence.creation_attempts[0][:3] == (
            attempt.attempt_id, attempt.owner_id, id(attempt.submitted_future),
        )
        assert evidence.responsibility_release == "UNKNOWN"
        assert "result_rejected" not in facts(attempt)
        assert "result_adopted" not in facts(attempt)
        assert gateway.creation_release_blockers()
        with pytest.raises(Exception):
            gateway.begin_world("rain-harbor")
    finally:
        finish.set()
        gateway.close()
        gateway._executor.shutdown(wait=True)


def test_completion_observer_failure_is_independently_preserved():
    failure = KeyboardInterrupt("observer")

    class BrokenFuture(Future):
        def exception(self, timeout=None):
            raise failure

    attempt = CreationAttempt("gateway", ("new",))
    future = BrokenFuture()
    attempt.submission_accepted(future)
    with attempt.execution():
        pass
    future.set_result(None)
    with pytest.raises(KeyboardInterrupt) as caught:
        attempt.worker_exited(future)
    assert caught.value is failure
    assert attempt.failures[0].error is failure
    assert attempt.failures[0].traceback is not None
    assert facts(attempt)[-1] == "callback_finished"
    assert "failure_reconciliation_unproven" in attempt.release_blockers


@pytest.fixture
def creation_host_inputs():
    from pathlib import Path
    from anchor_desktop.world_packages import WorldPackageCatalog
    from cognitive_world.core.persistence import HmacPersistenceTrust
    package = WorldPackageCatalog(Path(__file__).parents[1] / "src/anchor_desktop/worlds").package("rain-harbor")
    return package, HmacPersistenceTrust(b"creation-custody-regression" * 4)


@pytest.fixture
def p42_gateway(tmp_path):
    from anchor_desktop.product_gateway import DesktopProductGateway

    gateway = DesktopProductGateway(saves_root=tmp_path, input_understanding_provider=object())
    executor = gateway._executor
    yield gateway
    executor.shutdown(wait=True, cancel_futures=True)


def test_p42_reserved_operation_cannot_enter_after_cutoff(p42_gateway):
    gateway = p42_gateway
    calls = []
    with pytest.raises(RuntimeError, match="host_closed"):
        with gateway._operation("test", (), (), ("first",)) as claim:
            assert claim.state == "RESERVED"
            gateway.close()
            gateway._run_stage(claim, "first", lambda: calls.append("first"))
    assert claim.stages["first"].state == "NOT_ENTERED"
    assert gateway._close_snapshot().state == "RETURNED"
    assert calls == []


def test_p42_incumbent_leave_keeps_exact_scope_after_close_collision(p42_gateway, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event

    gateway = p42_gateway
    began, finish = Event(), Event()
    calls = []

    def close_session():
        assert not gateway._lock._is_owned()
        snapshot = gateway._close_snapshot()
        assert snapshot.incumbent_count == 1
        with gateway._lock:
            claim, = gateway._claims
            assert claim.state == "ENTERED"
            assert claim.stages["session_close"].state == "EFFECT_ENTERED"
        with pytest.raises(PermissionError, match="outside"):
            gateway._run_stage(claim, "different_session", lambda: calls.append("unauthorized"))
        calls.append("session")
        began.set()
        assert finish.wait(5)

    session = SimpleNamespace(close=close_session)
    gateway._active = session
    monkeypatch.setattr(gateway._warmup, "detach", lambda: calls.append("detach"))
    monkeypatch.setattr(gateway._warmup, "close", lambda: calls.append("unexpected view close"))
    monkeypatch.setattr(gateway._executor, "shutdown", lambda **kw: calls.append("gateway shutdown"))
    with ThreadPoolExecutor(max_workers=1) as pool:
        owned = pool.submit(gateway.leave_world)
        try:
            assert began.wait(5)
            with pytest.raises(BlockingIOError) as first:
                gateway.close()
            before = gateway._close_snapshot()
            assert before.session is session and before.admission_sealed and before.collision
            assert all(state == "NOT_ENTERED" for _, state, *_ in before.stages)
            assert calls == ["session"]
        finally:
            finish.set()
        assert owned.result(timeout=5) is None
    with pytest.raises(BlockingIOError) as repeated:
        gateway.close()
    after = gateway._close_snapshot()
    assert repeated.value is first.value is after.failure
    assert before.traceback is after.traceback and before.collision == after.collision
    assert gateway._active is None and after.retired_sessions[0][0] is session
    assert after.stages == before.stages and calls == ["session", "detach"]


@pytest.mark.parametrize("accepted", [True, False])
def test_p42_entered_handoff_settles_once_after_collision(p42_gateway, monkeypatch, accepted):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event

    gateway = p42_gateway
    entered, finish = Event(), Event()
    physical = []
    failure = RuntimeError("submit may have accepted")
    future = Future()

    def submit(work, *args):
        assert not gateway._lock._is_owned()
        entered.set()
        assert finish.wait(5)
        physical.append(work)
        if not accepted:
            raise failure
        return future

    shutdowns = []
    monkeypatch.setattr(gateway._executor, "submit", submit)
    monkeypatch.setattr(gateway._executor, "shutdown", lambda **kw: shutdowns.append(kw))
    with ThreadPoolExecutor(max_workers=1) as pool:
        admitted = pool.submit(gateway.begin_save_listing, "rain-harbor")
        try:
            assert entered.wait(5)
            with pytest.raises(BlockingIOError):
                gateway.close()
            with pytest.raises(RuntimeError, match="host_closed"):
                gateway.begin_save_listing("rain-harbor")
            assert physical == [] and shutdowns == []
        finally:
            finish.set()
        if accepted:
            assert admitted.result(timeout=5) == gateway._listing[0]
        else:
            with pytest.raises(RuntimeError) as caught:
                admitted.result(timeout=5)
            assert caught.value is failure
    handoff = gateway._operation_history[0].stages["submit"]
    assert handoff.outcome == ("RETURNED" if accepted else "UNKNOWN")
    assert handoff.result is (future if accepted else None)
    assert handoff.failure is (None if accepted else failure)
    with pytest.raises(BlockingIOError):
        gateway.close()
    assert len(physical) == 1 and shutdowns == []


def test_p42_preserves_warmup_and_attempt_if_cutoff_denies_submit(p42_gateway, monkeypatch):
    gateway = p42_gateway
    closes, submitted = [], []

    def warmup(provider):
        assert not gateway._lock._is_owned()
        with pytest.raises(BlockingIOError) as blocked:
            gateway.close()
        closes.append(blocked.value)

    monkeypatch.setattr(gateway._warmup, "start", warmup)
    monkeypatch.setattr(gateway._executor, "submit", lambda *a: submitted.append(a))
    with pytest.raises(RuntimeError, match="host_closed"):
        gateway.begin_world("rain-harbor")
    attempt, = gateway.creation_attempts()
    operation = gateway._operation_history[0]
    assert operation.stages["attempt"].result is attempt
    assert operation.stages["warmup"].outcome == "RETURNED"
    assert operation.stages["submit"].state == "NOT_ENTERED"
    assert "submission_not_requested" in facts(attempt)
    assert submitted == [] and gateway._entry is None
    assert gateway._close_snapshot().failure is closes[0]


def test_p42_callback_reentry_and_failed_publication_keep_accepted_future(p42_gateway, monkeypatch):
    gateway = p42_gateway
    future = Future()
    future.set_result(None)
    callbacks, submits = [], []
    error = RuntimeError("callback recording failure")
    publication = RuntimeError("handoff publication failure")

    def observer(attempt, done):
        assert not gateway._lock._is_owned()
        assert attempt.submitted_future is done is future
        with pytest.raises(BlockingIOError):
            gateway.close()
        with pytest.raises(RuntimeError, match="host_closed"):
            gateway.begin_save_listing("rain-harbor")
        callbacks.append(done)
        # BaseException is propagated by an inline Future callback.
        raise SystemExit(error)

    def submit(work):
        submits.append(work)
        return future

    monkeypatch.setattr(CreationAttempt, "worker_exited", observer)
    monkeypatch.setattr(gateway._executor, "submit", submit)
    with pytest.raises(SystemExit) as caught:
        gateway.begin_world("rain-harbor")
    attempt, = gateway.creation_attempts()
    stage = gateway._operation_history[0].stages["submit"]
    assert caught.value.code is error
    assert stage.result is future is attempt.submitted_future
    assert stage.outcome == "UNKNOWN"
    assert stage.publication_failure[0] is caught.value
    assert stage.external_entry and stage.call_returned
    assert stage.callback_registration == "RAISED_UNKNOWN"
    assert stage.callback_registration_failure[0] is caught.value
    assert stage.callback_registration_failure[1] is not None
    assert callbacks == [future] and len(submits) == 1
    assert all(state == "NOT_ENTERED" for _, state, *_ in gateway._close_snapshot().stages)

    # A later, separately constructed Gateway can fail at outcome publication.
    from anchor_desktop.product_gateway import DesktopProductGateway
    fresh = DesktopProductGateway(saves_root=gateway._saves_root)
    executor = fresh._executor
    original = fresh._publish_stage

    def publish(stage):
        if stage.result is future:
            raise publication
        original(stage)

    monkeypatch.setattr(executor, "submit", lambda *args: future)
    monkeypatch.setattr(fresh, "_publish_stage", publish)
    try:
        with pytest.raises(RuntimeError) as caught:
            fresh.begin_save_listing("rain-harbor")
        stage = fresh._operation_history[0].stages["submit"]
        assert caught.value is publication is stage.publication_failure[0]
        assert stage.result is fresh._listing[1] is future and stage.outcome == "UNKNOWN"
        assert fresh._claims == []
    finally:
        executor.shutdown(wait=True)


def test_p42_cutoff_preserves_display_and_opening_and_suppresses_diagnostics(p42_gateway, monkeypatch):
    import anchor_desktop.product_gateway as product

    gateway = p42_gateway
    calls = []
    status = SimpleNamespace(execution=SimpleNamespace(value="completed"))
    tasks = SimpleNamespace(
        get_status=lambda handle: (calls.append(("read", handle)), status)[1],
        retry_presentation=lambda handle: calls.append("retry"),
        submit_input=lambda request: calls.append("submit input"),
    )
    gateway._active = SimpleNamespace(player_tasks=tasks)
    token = object()
    gateway._handles["known"] = token
    gateway._opening_pending = "original opening"
    gateway._display_counts = (1, 2, 3, 4, 5)
    monkeypatch.setattr(product, "input_diagnostics_enabled", lambda: True)
    monkeypatch.setattr(product, "emit_input_diagnostic", lambda *a, **kw: calls.append("diagnostic"))

    def collide():
        with pytest.raises(BlockingIOError):
            gateway.close()

    with gateway._operation("test", (), (), ("effect",)) as claim:
        gateway._run_stage(claim, "effect", collide)
    assert gateway.take_opening() == "" and gateway.read_display() == ()
    assert gateway.input_status("known") is status
    with pytest.raises(RuntimeError, match="host_closed"):
        gateway.retry_display("known")
    with pytest.raises(RuntimeError, match="host_closed"):
        gateway.submit_input("unadmitted input")
    assert gateway._opening_pending == "original opening"
    assert gateway._display_counts == (1, 2, 3, 4, 5)
    assert gateway._diagnosed_terminal_inputs == {}
    assert calls == [("read", token)]


@pytest.fixture
def close_session(creation_host_inputs):
    from anchor_desktop.host import start_new_world

    package, trust = creation_host_inputs
    return start_new_world(package, trust=trust)


def _fail_coordinator_shutdown(session, monkeypatch):
    tasks = session.player_tasks
    close = tasks.close
    error = RuntimeError("Coordinator executor shutdown failed")
    calls = []

    def counted_close():
        calls.append(tasks)
        close()

    def fail_shutdown(*, wait, cancel_futures):
        assert tasks._closed
        assert not wait and cancel_futures
        raise error

    monkeypatch.setattr(tasks, "close", counted_close)
    monkeypatch.setattr(tasks._executor, "shutdown", fail_shutdown)
    return error, calls


def test_session_close_never_replays_partial_coordinator_failure(close_session, monkeypatch):
    session = close_session
    failure, calls = _fail_coordinator_shutdown(session, monkeypatch)
    fence = session.runtime.write_fence
    generation = fence.restore_generation
    assert session._close_snapshot()[:3] == ("NOT_STARTED", "NOT_ENTERED", "NOT_ENTERED")

    with pytest.raises(RuntimeError) as first:
        session.close()
    evidence = session._close_snapshot()
    assert evidence[:3] == ("FAILED", "RAISED_UNKNOWN", "NOT_ENTERED")
    assert evidence.failure is first.value is failure
    assert evidence.traceback is first.value.__traceback__.tb_next
    assert first.traceback[-1].name == "fail_shutdown"

    with pytest.raises(RuntimeError) as repeated:
        session.close()
    assert repeated.value is failure
    assert session._close_snapshot() == evidence
    assert calls == [session.player_tasks]
    assert fence.restore_generation == generation


def test_session_close_success_is_idempotent(close_session, monkeypatch):
    session = close_session
    tasks = session.player_tasks
    close = tasks.close
    calls = []

    def counted_close():
        calls.append(tasks)
        close()

    monkeypatch.setattr(tasks, "close", counted_close)
    fence = session.runtime.write_fence
    generation = fence.restore_generation
    assert session.close() is None
    assert session.close() is None
    assert calls == [tasks]
    assert fence.restore_generation == generation + 1
    assert session._close_snapshot() == ("RETURNED", "RETURNED", "RETURNED", None, None)


@pytest.mark.parametrize("close_fails", [False, True])
@pytest.mark.parametrize("final_capture_fails", [False, True])
def test_p49_bound_attempt_keeps_scheduler_history_without_changing_close(
    creation_host_inputs, monkeypatch, close_fails, final_capture_fails,
):
    from dataclasses import replace
    from anchor_desktop import host
    from cognitive_world.runtime.scheduler import ScheduledEvent
    from _trusted_event_support import make_system_event

    package, trust = creation_host_inputs
    attempt = CreationAttempt("p49-owner", ("start",))
    with attempt.execution():
        session = host.start_new_world(package, trust=trust)
        lookalike = replace(session)
    assert lookalike.runtime is session.runtime
    assert lookalike._scheduler_attempt is None
    scheduler = session.runtime.context.scheduler
    scheduled = ScheduledEvent(1, make_system_event(event_id="p49-session"))
    scheduler.schedule(scheduled)
    if close_fails:
        original, calls = _fail_coordinator_shutdown(session, monkeypatch)
    capture = host._capture_runtime_scheduler_history
    captures = []

    def capture_then_fail(runtime):
        assert not session._close_lock.locked()
        assert not attempt._lock._is_owned()
        captures.append(runtime)
        if len(captures) == 2 and final_capture_fails:
            raise RuntimeError("scheduler history capture failed")
        return capture(runtime)

    monkeypatch.setattr(host, "_capture_runtime_scheduler_history", capture_then_fail)
    if close_fails:
        with pytest.raises(RuntimeError) as raised:
            session.close()
        assert raised.value is original and calls == [session.player_tasks]
        assert session._close_snapshot()[:3] == ("FAILED", "RAISED_UNKNOWN", "NOT_ENTERED")
    else:
        assert session.close() is None
        assert session._close_snapshot()[:3] == ("RETURNED", "RETURNED", "RETURNED")
        assert session.close() is None

    history = session.scheduler_history()
    assert attempt.scheduler_history() is history
    if final_capture_fails:
        assert history.after_close is None
    else:
        assert history.after_close.coverage == "UNKNOWN"
        assert history.after_close.event.observe().queued[0].scheduled is scheduled
    assert history.before_close.coverage == "UNKNOWN"
    assert history.before_close.event.observe().queued[0].scheduled is scheduled
    assert captures == [session.runtime, session.runtime]


def test_session_close_never_replays_partial_freeze_failure(close_session, monkeypatch):
    session = close_session
    failure = SystemExit("failure after generation advanced")
    freeze = session.runtime.freeze_writes
    close = session.player_tasks.close
    calls = []

    def counted_close():
        calls.append("coordinator")
        close()

    def fail_freeze():
        calls.append("freeze")
        freeze()
        raise failure

    monkeypatch.setattr(session.player_tasks, "close", counted_close)
    monkeypatch.setattr(session.runtime, "freeze_writes", fail_freeze)
    fence = session.runtime.write_fence
    generation = fence.restore_generation
    with pytest.raises(SystemExit) as first:
        session.close()
    evidence = session._close_snapshot()
    assert evidence[:3] == ("FAILED", "RETURNED", "RAISED_UNKNOWN")
    assert evidence.failure is first.value is failure
    assert evidence.traceback is first.value.__traceback__.tb_next
    assert first.traceback[-1].name == "fail_freeze"
    with pytest.raises(SystemExit) as repeated:
        session.close()
    assert repeated.value is failure
    assert session._close_snapshot() == evidence
    assert calls == ["coordinator", "freeze"]
    assert fence.restore_generation == generation + 1


def test_session_close_does_not_replay_after_stage_publication_failure(close_session, monkeypatch):
    session = close_session
    failure = RuntimeError("freeze outcome publication failed")
    assign = type(session).__setattr__
    fence = session.runtime.write_fence
    generation = fence.restore_generation

    def fail_publication(self, name, value):
        if self is session and name == "_runtime_freeze" and value == "RETURNED":
            raise failure
        assign(self, name, value)

    monkeypatch.setattr(type(session), "__setattr__", fail_publication)
    with pytest.raises(RuntimeError) as first:
        session.close()
    evidence = session._close_snapshot()
    assert evidence[:3] == ("FAILED", "RETURNED", "ENTERED_PENDING")
    assert evidence.failure is first.value is failure
    assert evidence.traceback is first.value.__traceback__.tb_next
    with pytest.raises(RuntimeError) as repeated:
        session.close()
    assert repeated.value is failure
    assert session._close_snapshot() == evidence
    assert fence.restore_generation == generation + 1


def test_session_close_rejects_concurrent_and_reentrant_callers(close_session, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event

    session = close_session
    close = session.player_tasks.close
    entered, proceed = Event(), Event()
    fence = session.runtime.write_fence
    generation = fence.restore_generation
    calls = []

    def paused_close():
        calls.append("coordinator")
        with pytest.raises(BlockingIOError):
            session.close()
        entered.set()
        assert proceed.wait(5)
        close()

    monkeypatch.setattr(session.player_tasks, "close", paused_close)
    with ThreadPoolExecutor(max_workers=1) as executor:
        owner = executor.submit(session.close)
        try:
            assert entered.wait(5)
            with pytest.raises(BlockingIOError):
                session.close()
            assert session._close_snapshot() == (
                "IN_PROGRESS", "ENTERED_PENDING", "NOT_ENTERED", None, None,
            )
            assert fence.restore_generation == generation
        finally:
            proceed.set()
        assert owner.result(timeout=5) is None
    assert calls == ["coordinator"]
    assert session._close_snapshot()[:3] == ("RETURNED", "RETURNED", "RETURNED")
    assert fence.restore_generation == generation + 1


@pytest.mark.parametrize("via_leave", [True, False], ids=["leave-to-close", "close-to-entry-status"])
def test_session_close_never_replays_across_gateway_entries(
    creation_host_inputs, tmp_path, monkeypatch, via_leave,
):
    from anchor_desktop.product_gateway import DesktopProductGateway

    package, trust = creation_host_inputs
    gateway = DesktopProductGateway(saves_root=tmp_path / "saves", trust_supplier=lambda: trust)
    # Keep this test on the Session and Gateway paths without starting a model.
    monkeypatch.setattr(gateway._warmup, "start", lambda provider: None)
    gateway_shutdown = gateway._executor.shutdown
    shutdowns = []

    def counted_shutdown(*args, **kwargs):
        shutdowns.append(kwargs)
        gateway_shutdown(*args, **kwargs)

    monkeypatch.setattr(gateway._executor, "shutdown", counted_shutdown)
    try:
        gateway.begin_world(package.world_id)
        pending = gateway._entry
        session = pending.result(timeout=5)
        assert gateway.entry_status().state == "ready"
        assert gateway._active is session
        assert dict(gateway._entry_attempt.resources)["session"] is session
        fence = session.runtime.write_fence
        generation = fence.restore_generation
        failure, calls = _fail_coordinator_shutdown(session, monkeypatch)
        first = gateway.leave_world if via_leave else gateway.close
        repeated = gateway.close if via_leave else gateway.entry_status

        with pytest.raises(RuntimeError) as caught:
            first()
        evidence = session._close_snapshot()
        assert caught.value is evidence.failure is failure
        assert gateway._active is (session if via_leave else None)
        assert gateway._entry is pending and pending.result() is session
        with pytest.raises(RuntimeError) as caught:
            repeated()
        assert caught.value is failure
        assert session._close_snapshot() == evidence
        assert evidence[:3] == ("FAILED", "RAISED_UNKNOWN", "NOT_ENTERED")
        assert calls == [session.player_tasks]
        assert fence.restore_generation == generation
        assert gateway._active is None
        assert not shutdowns
    finally:
        gateway_shutdown(wait=True, cancel_futures=True)


@pytest.mark.parametrize("restore", [False, True], ids=["new", "restore"])
def test_session_construction_failure_keeps_direct_host_cleanup(
    creation_host_inputs, request, monkeypatch, restore,
):
    from anchor_desktop import host

    package, trust = creation_host_inputs
    if restore:
        _, _, manager, saved = request.getfixturevalue("cold_creation_inputs")
        create = host.resume_saved_world
        kwargs = dict(manager=manager, save_id=saved.save_id, timeline_id=saved.timeline_id)
    else:
        create = host.start_new_world
        kwargs = {}
    attempt = CreationAttempt("gateway", ("session construction", restore))
    failure = RuntimeError("Session construction failed")
    targets = []

    def fail_init(session, *args, **kwargs):
        resources = dict(attempt.resources)
        assert resources["session"] is session
        runtime = resources["runtime"]
        targets.append((session, resources["task_coordinator"], runtime,
                        runtime.write_fence.restore_generation))
        raise failure

    monkeypatch.setattr(host.NewWorldSession, "__init__", fail_init)
    with pytest.raises(RuntimeError) as caught, attempt.execution():
        create(package, trust=trust, **kwargs)
    assert caught.value is failure
    (session, tasks, runtime, generation), = targets
    resources = dict(attempt.resources)
    assert resources["session"] is session
    assert resources["task_coordinator"] is tasks
    assert resources["runtime"] is runtime
    assert tasks._closed and tasks._executor._shutdown
    assert runtime.write_fence.restore_generation == generation + 1
    assert not runtime.running
    assert attempt.failures[0].error is failure


def test_real_new_world_partial_runtime_init_keeps_exact_object(creation_host_inputs, monkeypatch):
    from anchor_desktop import host
    package, trust = creation_host_inputs
    attempt = CreationAttempt("gateway", ("new_world", package.world_id))
    failure = RuntimeError("Runtime init")
    allocated = []

    def fail(runtime, *args, **kwargs):
        allocated.append(runtime)
        assert dict(attempt.resources)["runtime"] is runtime
        raise failure

    monkeypatch.setattr(host.SimulationRuntime, "__init__", fail)
    with pytest.raises(RuntimeError) as caught, attempt.execution():
        host.start_new_world(package, trust=trust)
    assert caught.value is failure
    assert dict(attempt.resources)["runtime"] is allocated[0]
    assert attempt.failures[0].error is failure


def test_new_world_content_installation_failure_retains_pre_runtime_graph(creation_host_inputs, monkeypatch):
    from anchor_desktop import host
    package, trust = creation_host_inputs
    attempt = CreationAttempt("gateway", ("new_world", package.world_id))
    failure = RuntimeError("content installation")

    def fail(instantiator, *args, **kwargs):
        resources = dict(attempt.resources)
        assert resources["world_state"] is kwargs["world"]
        assert resources["cognition"] is kwargs["cognition"]
        assert resources["agent_registry"] is kwargs["agents"]
        assert "fence" in resources
        assert "runtime" not in resources
        raise failure

    monkeypatch.setattr(host.ContentInstantiator, "instantiate", fail)
    with pytest.raises(RuntimeError) as caught, attempt.execution():
        host.start_new_world(package, trust=trust)
    assert caught.value is failure
    assert attempt.failures[0].error is failure
    assert attempt.resources and attempt.release_blockers


@pytest.fixture
def cold_creation_inputs(creation_host_inputs, tmp_path):
    from anchor_desktop.host import start_new_world
    from cognitive_world.runtime.save_manager import SaveManager
    from cognitive_world.content.persistence import scenario_snapshot_codec
    package, trust = creation_host_inputs
    first = start_new_world(package, trust=trust)
    manager = SaveManager(tmp_path / "saves", trust=trust, codec=scenario_snapshot_codec())
    try:
        saved = manager.create_manual_save(runtime=first.runtime, cognition=first.cognition,
                                          memory_store=first.memory_store, agent_contexts=first.agent_contexts)
    finally:
        first.close()
    return package, trust, manager, saved


@pytest.mark.parametrize("boundary", ["stage_validation", "policy", "session"])
def test_real_restore_failure_retains_stage_activation_and_partial_session(
    cold_creation_inputs, monkeypatch, boundary,
):
    from anchor_desktop import host
    from cognitive_world.runtime.cold_restore import ColdRuntimeFactory
    package, trust, manager, saved = cold_creation_inputs
    attempt = CreationAttempt("gateway", ("cold_restore", saved.save_id))
    failure = RuntimeError(boundary)
    kwargs = {}
    if boundary == "stage_validation":
        original = ColdRuntimeFactory.validate

        def validate(stage, *, activated):
            assert dict(attempt.resources)["stage"] is stage
            raise failure

        monkeypatch.setattr(ColdRuntimeFactory, "validate", validate)
    elif boundary == "policy":
        kwargs["take_policy"] = object()
    else:
        def fail(session, *args, **kwargs):
            assert dict(attempt.resources)["session"] is session
            raise failure
        monkeypatch.setattr(host.NewWorldSession, "__init__", fail)
    with pytest.raises((RuntimeError, TypeError)), attempt.execution():
        host.resume_saved_world(package, manager=manager, save_id=saved.save_id,
                                timeline_id=saved.timeline_id, trust=trust, **kwargs)
    resources = dict(attempt.resources)
    assert resources["stage"].runtime is resources["runtime"]
    assert resources["stage"].inputs.write_fence is resources["fence"]
    assert attempt.failures and attempt.release_blockers
    if boundary != "stage_validation":
        assert resources["slot"].current is resources["runtime"]
        assert resources["runtime_lease_stream"].closed is False
        assert any(fact == "published" for role, obj, evidence in attempt.resource_evidence
                   if role == "slot" for fact, detail in evidence)
    if boundary == "session":
        assert "session" in resources and "task_executor" in resources
        assert any(fact == "disposal_unknown" for role, obj, evidence in attempt.resource_evidence
                   if role == "task_coordinator" for fact, detail in evidence)


def test_new_world_complete_host_custody_does_not_claim_business_acceptance(creation_host_inputs):
    from anchor_desktop.host import start_new_world
    package, trust = creation_host_inputs
    attempt = CreationAttempt("gateway", ("new_world", package.world_id))
    with attempt.execution():
        session = start_new_world(package, trust=trust)
        attempt.returned(session)
    try:
        resources = dict(attempt.resources)
        assert resources["runtime"] is session.runtime
        assert resources["fence"] is session.runtime.write_fence
        assert resources["player_service"] is session.player_service
        assert resources["task_coordinator"] is session.player_tasks
        assert resources["task_executor"] is session.player_tasks._executor
        assert resources["service_presentation"] is session.player_service.presentation
        assert resources["output"] is session.output
        assert resources["session"] is session
        attempt.adopted(session)
        assert attempt.release_blockers
    finally:
        session.close()


def test_partial_disposal_keeps_original_error_each_cleanup_and_unexecuted_resource():
    from cognitive_world.runtime.creation_custody import creation_disposal_evidence, record_creation_failure
    attempt = CreationAttempt("gateway", ("new",))
    original, cleanup = ValueError("E"), SystemExit("C")
    with pytest.raises(SystemExit), attempt.execution():
        for role in ("runtime", "stage", "slot"):
            attempt.retain(role, object())
        try:
            raise original
        except ValueError as error:
            record_creation_failure(error)
            with creation_disposal_evidence("runtime", attempt, "existing_freeze_call"):
                pass
            with creation_disposal_evidence("stage", attempt, "existing_cleanup"):
                raise cleanup
    assert [item.error for item in attempt.failures] == [original, cleanup]
    before = attempt.resource_evidence
    assert before[0][2][-1][0] == "disposal_unknown"
    assert before[1][2][-1][0] == "disposal_failed"
    assert before[2][2] == (("acquired", None),)
    assert "resource_disposition_unproven" in attempt.release_blockers
    # Inspecting release twice cannot repeat or rewrite any destructive effect.
    assert attempt.release_blockers == attempt.release_blockers
    assert attempt.resource_evidence == before


def test_shared_warmup_retry_and_detach_keep_exact_job_history(monkeypatch):
    import json
    from anchor_desktop import model_warmup
    from cognitive_world.player.input_understanding import OllamaPlayerInputUnderstandingProvider
    monkeypatch.setattr(model_warmup, "_JOBS", {})
    failure = ConnectionError("first job")
    calls = []

    def post(*args, **kwargs):
        calls.append(1)
        if len(calls) == 1:
            raise failure
        return json.dumps({"choices": [{"message": {"content": "OK"}, "finish_reason": "stop"}]}).encode()

    monkeypatch.setattr(model_warmup, "_post_loopback_json", post)
    provider = OllamaPlayerInputUnderstandingProvider("http://127.0.0.1:11434/v1", "custody", 1)
    first, second = model_warmup.LocalModelWarmup(), model_warmup.LocalModelWarmup()
    a, b = CreationAttempt("first", ("new",)), CreationAttempt("second", ("restore",))
    first.start(provider)
    old = first._job
    assert old.result(timeout=3).state == "failed"
    _historical_warmup_subscription(first, a, old)
    second.start(provider)
    _historical_warmup_subscription(second, b, old)
    assert first.subscriptions[0].job_id == second.subscriptions[0].job_id
    assert first.subscriptions[0].subscription_id != second.subscriptions[0].subscription_id
    first.detach()
    assert not second.subscriptions[0].detached
    assert not old.cancelled()
    history = _warmup_history(second, b)
    second.start(provider, retry=True)
    new = second._job
    assert new.result(timeout=3).state == "ready"
    before_status = (second.subscriptions, b.resources, b.execution_evidence, b.resource_evidence)
    assert second.status().state == "ready"
    assert (second.subscriptions, b.resources, b.execution_evidence, b.resource_evidence) == before_status
    assert new.warmup_job_id != old.warmup_job_id
    assert old.warmup_failures[0][0] is failure
    assert old.warmup_failures[0][1] is not None
    detached = first.lifecycle_evidence()
    assert detached.current_job_id is None
    assert [(job.future_id, job.provider_termination) for job in detached.jobs] == [(id(old), "UNKNOWN")]
    assert detached.jobs[0].responsibility_release == "UNKNOWN"
    assert len(calls) == 2
    assert [item.future for item in second.subscriptions] == [old]
    assert _warmup_history(second, b) == history
    assert second.subscriptions[-1].readiness_adopted is None
    first.close()
    second.close()
    assert all(item.detached for item in second.subscriptions)
    evidence = b.resource_evidence
    second.close()
    assert b.resource_evidence == evidence


@pytest.mark.parametrize("case", [
    "warming", "ready", "failed", "exception", "cancelled", "missing_job",
    "partial_retain", "detached", "closed", "not_started", "not_required",
    "not_configured",
])
def test_warmup_status_is_pure_under_repeated_and_concurrent_observation(monkeypatch, case):
    from concurrent.futures import CancelledError, ThreadPoolExecutor
    from anchor_desktop import model_warmup

    view = model_warmup.LocalModelWarmup()
    attempt = CreationAttempt("observer-owner", ("new",))
    key = ("ollama", "http://127.0.0.1:11434/v1", "pure-observation")
    job = Future()
    job.warmup_job_id = "controlled-job"
    job.warmup_failures = []
    view._job, view._key = job, key
    monkeypatch.setattr(model_warmup, "_JOBS", {key: job})
    failure = RuntimeError("controlled worker failure")
    if case == "cancelled":
        job.cancel()
    elif case == "exception":
        try:
            raise failure
        except RuntimeError:
            job.warmup_failures.append((failure, failure.__traceback__))
            job.set_exception(failure)
    elif case != "warming":
        job.set_result(model_warmup.ModelWarmupStatus(
            "failed", "timeout") if case == "failed" else model_warmup.ModelWarmupStatus("ready"))
    if case == "partial_retain":
        # Preserve the actual one-sided shape: appended, but not retained.
        view._attempts[attempt.attempt_id] = attempt
        view._subscriptions.append(model_warmup.WarmupSubscription(attempt, job))
    else:
        _historical_warmup_subscription(view, attempt, job)
    if case == "detached":
        # Seed a historical local effect without calling the rejected entry.
        view.subscriptions[0].detach()
        view._detached_attempts.add(attempt.attempt_id)
    elif case == "closed":
        view.close()
    elif case in {"not_started", "not_required", "not_configured"}:
        view._job, view._key = None, None
        view._status = model_warmup.ModelWarmupStatus(case)
    elif case == "missing_job":
        model_warmup._JOBS.clear()

    def forbidden(*args, **kwargs):
        pytest.fail("status invoked a lifecycle or external operation")

    monkeypatch.setattr(view, "_associate_job", forbidden)
    monkeypatch.setattr(view, "associate", forbidden)
    monkeypatch.setattr(view, "start", forbidden)
    monkeypatch.setattr(attempt, "retain", forbidden)
    monkeypatch.setattr(attempt, "resource_effect", forbidden)
    monkeypatch.setattr(attempt, "note", forbidden)
    monkeypatch.setattr(model_warmup, "_post_loopback_json", forbidden)
    monkeypatch.setattr(model_warmup, "Thread", forbidden)

    def snapshot():
        return (
            dict(vars(view)), dict(view._attempts), set(view._detached_attempts),
            tuple(view._subscriptions), tuple(dict(vars(s)) for s in view._subscriptions),
            attempt.owner_id, attempt.continuing_bearer, attempt.resources,
            attempt.execution_evidence, attempt.resource_evidence,
            dict(model_warmup._JOBS), tuple(job.warmup_failures),
        )

    before = snapshot()
    binding = (view._job, view._key)
    expected = {"exception": "failed", "missing_job": "ready",
                "partial_retain": "ready", "detached": "ready"}.get(case, case)

    def observe(_):
        if case == "cancelled":
            with pytest.raises(CancelledError):
                view.status()
            return
        result = view.status()
        assert result.state == expected
        if case == "exception":
            assert result.error_code == "worker_failed"
        elif case == "failed":
            assert result.error_code == "timeout"

    for i in range(4):
        observe(i)
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(observe, range(24)))
    assert view._job is binding[0] and view._key is binding[1]
    assert snapshot() == before
    if case == "exception":
        assert job.exception() is failure
        assert job.warmup_failures[0][1] is failure.__traceback__


@pytest.mark.parametrize("entry", ["associate", "_associate_job"])
@pytest.mark.parametrize("state", [
    "empty", "history", "partial_retain", "detached", "tombstoned", "closed", "ready", "missing_job",
])
def test_direct_warmup_association_rejects_before_any_mutation(monkeypatch, entry, state):
    from anchor_desktop import model_warmup
    view = model_warmup.LocalModelWarmup()
    attempt = CreationAttempt("historical-owner", ("restore",))
    job = Future()
    job.warmup_job_id = "historical-rejection-job"
    view._job = job
    view._key = ("ollama", "local", "rejection")
    monkeypatch.setattr(model_warmup, "_JOBS", {view._key: job})
    if state not in {"empty", "missing_job"}:
        item = _historical_warmup_subscription(view, attempt, job, retained=state != "partial_retain")
        if state == "detached":
            item._detached = True
        elif state == "tombstoned":
            item._detached = True
            view._detached_attempts.add(attempt.attempt_id)
        elif state == "closed":
            view._closed = True
        elif state == "ready":
            job.set_result(model_warmup.ModelWarmupStatus("ready"))
    if state == "missing_job":
        view._job = None

    def forbidden(*args, **kwargs):
        pytest.fail("rejected association performed a lifecycle operation")

    monkeypatch.setattr(model_warmup, "WarmupSubscription", forbidden)
    monkeypatch.setattr(attempt, "retain", forbidden)
    monkeypatch.setattr(attempt, "note", forbidden)
    monkeypatch.setattr(attempt, "resource_effect", forbidden)
    before = _warmup_history(view, attempt)
    fields = dict(vars(view))
    mapping = dict(model_warmup._JOBS)
    for _ in range(2):
        with pytest.raises(PermissionError):
            if entry == "associate":
                view.associate(attempt)
            else:
                view._associate_job(attempt, view._job)
        assert _warmup_history(view, attempt) == before
        assert vars(view) == fields
        assert model_warmup._JOBS == mapping
    assert view.subscriptions == before[3]


@pytest.mark.parametrize("operation", ["new", "reuse", "retry"])
@pytest.mark.parametrize("history_state", ["complete", "partial", "detached", "tombstoned"])
def test_warmup_start_reuse_retry_preserves_historical_relations(monkeypatch, operation, history_state):
    from anchor_desktop import model_warmup
    from cognitive_world.player.input_understanding import OllamaPlayerInputUnderstandingProvider
    view = model_warmup.LocalModelWarmup()
    provider = OllamaPlayerInputUnderstandingProvider("http://127.0.0.1:11434/v1", "history-isolation", 1)
    key = ("ollama", provider.base_url, provider.model)
    old = Future()
    old.warmup_job_id = "old-job"
    error = ConnectionError("historical error")
    try:
        raise error
    except ConnectionError:
        old.warmup_failures = [(error, error.__traceback__)]
    old.set_result(model_warmup.ModelWarmupStatus("failed", "unreachable"))
    view._job, view._key = old, key
    attempt = CreationAttempt("old-owner", ("unrelated-entry",))
    item = _historical_warmup_subscription(view, attempt, old, retained=history_state != "partial")
    if history_state in {"detached", "tombstoned"}:
        item._detached = True
    if history_state == "tombstoned":
        view._detached_attempts.add(attempt.attempt_id)
    monkeypatch.setattr(model_warmup, "_JOBS", {} if operation == "new" else {key: old})
    before = _warmup_history(view, attempt)
    failures = tuple(old.warmup_failures)
    started = []

    def finish(worker):
        started.append(worker)
        worker._args[1].set_result(model_warmup.ModelWarmupStatus("ready"))

    def forbidden(*args, **kwargs):
        pytest.fail("ordinary Warmup touched an Attempt relationship")

    monkeypatch.setattr(model_warmup.Thread, "start", finish)
    monkeypatch.setattr(model_warmup, "_post_loopback_json", forbidden)
    monkeypatch.setattr(view, "_associate_job", forbidden)
    monkeypatch.setattr(attempt, "retain", forbidden)
    monkeypatch.setattr(attempt, "resource_effect", forbidden)
    monkeypatch.setattr(attempt, "note", forbidden)
    view.start(provider, retry=operation == "retry")
    assert _warmup_history(view, attempt) == before
    assert tuple(old.warmup_failures) == failures
    assert old.warmup_failures[0][0] is error
    assert old.warmup_failures[0][1] is error.__traceback__
    if operation == "reuse":
        assert view._job is old and not started
        assert view.status().state == "failed"
    else:
        assert len(started) == 1 and view._job is not old
        assert view._job.warmup_job_id != old.warmup_job_id
        assert view.status().state == "ready"
    assert model_warmup._JOBS[key] is view._job
    assert not old.cancelled()


@pytest.mark.parametrize("state", ["warming", "failed"])
def test_input_readiness_start_preserves_attempt_history(monkeypatch, state):
    from anchor_desktop import model_warmup
    from anchor_desktop.product_gateway import DesktopProductGateway
    from cognitive_world.player.input_understanding import OllamaPlayerInputUnderstandingProvider
    provider = OllamaPlayerInputUnderstandingProvider("http://127.0.0.1:11434/v1", "input-isolation", 1)
    key = ("ollama", provider.base_url, provider.model)
    job = Future()
    job.warmup_job_id = "input-history-job"
    if state == "failed":
        job.set_result(model_warmup.ModelWarmupStatus("failed", "timeout"))
    view = model_warmup.LocalModelWarmup()
    view._job, view._key = job, key
    attempt = CreationAttempt("original-owner", ("new",))
    _historical_warmup_subscription(view, attempt, job)
    before = _warmup_history(view, attempt)
    monkeypatch.setattr(model_warmup, "_JOBS", {key: job})
    gateway = object.__new__(DesktopProductGateway)
    gateway._lock = RLock()
    gateway._closed = False
    gateway._init_claims()
    gateway._closed, gateway._removal = False, None
    gateway._active = object()  # Readiness must reject before Session execution.
    gateway._warmup, gateway._input_understanding_provider = view, provider
    gateway._handles = {}
    for _ in range(3):
        with pytest.raises(model_warmup.ModelNotReady, match=state):
            gateway.submit_input("preserved draft")
    assert _warmup_history(view, attempt) == before
    assert view._job is job and not job.cancelled()
    assert gateway._handles == {}


def test_partial_historical_retain_failure_is_not_repaired(monkeypatch):
    from anchor_desktop import model_warmup
    from cognitive_world.player.input_understanding import OllamaPlayerInputUnderstandingProvider
    view = model_warmup.LocalModelWarmup()
    attempt = CreationAttempt("historical-owner", ("restore",))
    provider = OllamaPlayerInputUnderstandingProvider("http://127.0.0.1:11434/v1", "partial-retain", 1)
    key = ("ollama", provider.base_url, provider.model)
    old = Future()
    old.warmup_job_id = "partial-old"
    old.set_result(model_warmup.ModelWarmupStatus("failed", "unreachable"))
    view._job, view._key = old, key
    monkeypatch.setattr(model_warmup, "_JOBS", {key: old})
    error = RuntimeError("historical aggregate record failed")

    def fail_note(*args, **kwargs):
        raise error

    # Reconstruct a historical retain failure with the real retain implementation.
    # Neither current association entry point is used to manufacture authority.
    with monkeypatch.context() as fault:
        fault.setattr(attempt, "note", fail_note)
        with pytest.raises(RuntimeError) as caught:
            _historical_warmup_subscription(view, attempt, old)
    assert caught.value is error
    attempt.failed(error)
    item, = view.subscriptions
    assert dict(attempt.resources)[item.subscription_id] is item
    assert attempt.resource_evidence[0][2] == (("acquired", None),)
    assert "resource_acquired" not in [f for f, d in attempt.execution_evidence]
    before = _warmup_history(view, attempt)

    def complete(worker):
        worker._args[1].set_result(model_warmup.ModelWarmupStatus("ready"))

    monkeypatch.setattr(model_warmup.Thread, "start", complete)
    view.start(provider)
    view.start(provider, retry=True)
    assert view.status().state == "ready"
    with pytest.raises(PermissionError):
        view.associate(attempt)
    with pytest.raises(PermissionError):
        view._associate_job(attempt, view._job)
    assert _warmup_history(view, attempt) == before
    assert attempt.failures[0].error is error
    assert attempt.failures[0].traceback is not None
    assert "failure_reconciliation_unproven" in attempt.release_blockers


def test_concurrent_polling_and_retry_do_not_change_attempt_history(monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    from anchor_desktop import model_warmup
    from cognitive_world.player.input_understanding import OllamaPlayerInputUnderstandingProvider
    provider = OllamaPlayerInputUnderstandingProvider("http://127.0.0.1:11434/v1", "concurrent-isolation", 1)
    key = ("ollama", provider.base_url, provider.model)
    old = Future()
    old.warmup_job_id = "concurrent-old"
    old.set_result(model_warmup.ModelWarmupStatus("failed", "unreachable"))
    monkeypatch.setattr(model_warmup, "_JOBS", {key: old})
    views = [model_warmup.LocalModelWarmup() for _ in range(2)]
    attempts = [CreationAttempt("old-owner", ("new",)) for _ in views]
    for view, attempt in zip(views, attempts):
        view._job, view._key = old, key
        _historical_warmup_subscription(view, attempt, old)
    before = [_warmup_history(v, a) for v, a in zip(views, attempts)]
    observed_binding = (views[1]._job, views[1]._key)
    starts = []

    class ControlledWorker:
        def __init__(self, *, target, args, name, daemon):
            self.job = args[1]

        def start(self):
            starts.append(self.job)
            self.job.set_result(model_warmup.ModelWarmupStatus("ready"))

    def forbidden(*args, **kwargs):
        pytest.fail("polling/retry changed relationship or invoked Provider")

    monkeypatch.setattr(model_warmup, "Thread", ControlledWorker)
    monkeypatch.setattr(model_warmup, "_post_loopback_json", forbidden)
    for view, attempt in zip(views, attempts):
        monkeypatch.setattr(view, "_associate_job", forbidden)
        monkeypatch.setattr(attempt, "retain", forbidden)
        monkeypatch.setattr(attempt, "resource_effect", forbidden)
        monkeypatch.setattr(attempt, "note", forbidden)
    begin, end = Barrier(3, timeout=5), Barrier(3, timeout=5)

    def poll(view):
        begin.wait()
        for _ in range(32):
            assert view.status().state in {"failed", "ready"}
        end.wait()

    def retry():
        begin.wait()
        views[0].start(provider, retry=True)
        end.wait()

    with ThreadPoolExecutor(max_workers=3) as pool:
        work = [pool.submit(poll, v) for v in views] + [pool.submit(retry)]
        for future in work:
            future.result(timeout=8)
    assert len(starts) == 1 and starts[0] is not old
    assert views[1].status().state == "ready"
    assert views[1]._job is observed_binding[0] and views[1]._key is observed_binding[1]
    assert [_warmup_history(v, a) for v, a in zip(views, attempts)] == before
    assert all(not item.detached for v in views for item in v.subscriptions)
    assert not old.cancelled()


def test_queued_submission_keeps_custody_without_claiming_worker_start():
    from anchor_desktop.product_gateway import DesktopProductGateway
    gateway = object.__new__(DesktopProductGateway)
    gateway._lock = RLock()
    gateway._closed = False
    gateway._init_claims()
    gateway._creation_owner_id = "gateway"
    gateway._creation_attempts = {}
    gateway._warmup = SimpleNamespace(start=lambda provider: None)
    gateway._input_understanding_provider = None
    future = Future()
    gateway._executor = SimpleNamespace(submit=lambda work: future)
    attempt = gateway._submit_creation(("new",), lambda attempt: None)
    assert attempt.submitted_future is future
    assert "submission_requested" in facts(attempt)
    assert "submission_accepted" in facts(attempt)
    assert "worker_started" not in facts(attempt)
    assert gateway.creation_release_blockers()


def test_replaced_foreground_during_result_observation_cannot_adopt_old_session(p42_gateway, monkeypatch):
    gateway = p42_gateway
    session = object()
    newer = Future()

    class ReplacedFuture(Future):
        def result(self, timeout=None):
            _submit_f2_result(gateway, monkeypatch, object(), future=newer)
            return super().result(timeout)

    old = ReplacedFuture()
    operation, attempt, _ = _submit_f2_result(gateway, monkeypatch, session, future=old)
    assert gateway.entry_status().state == "starting"
    assert gateway._entry is newer
    assert gateway._active is None
    assert "result_rejected" in facts(attempt)
    assert "result_adopted" not in facts(attempt)
    assert "unadopted_result" in attempt.release_blockers
    assert operation.disposition.future is old
    assert operation.disposition.session is session


def test_running_failure_is_observed_without_ui_polling():
    from concurrent.futures import ThreadPoolExecutor
    attempt = CreationAttempt("gateway", ("restore",))
    failure = ValueError("worker")

    def execute():
        with attempt.execution():
            raise failure

    with ThreadPoolExecutor(max_workers=1) as executor:
        future = executor.submit(execute)
        attempt.submission_accepted(future)
        future.add_done_callback(attempt.worker_exited)
        with pytest.raises(ValueError) as caught:
            future.result(timeout=3)
    assert caught.value is failure
    assert "worker_started" in facts(attempt)
    assert "main_execution_finished" in facts(attempt)
    assert "worker_callable_exited" in facts(attempt)
    assert attempt.failures[0].error is failure
    assert attempt.failures[0].traceback is not None
    assert attempt.release_blockers == ("failure_reconciliation_unproven",)


def test_warmup_thread_start_failure_retains_original_job_and_attempt(monkeypatch):
    from anchor_desktop import model_warmup
    from cognitive_world.player.input_understanding import OllamaPlayerInputUnderstandingProvider
    monkeypatch.setattr(model_warmup, "_JOBS", {})
    failure = RuntimeError("thread start")

    def fail(worker):
        raise failure

    monkeypatch.setattr(model_warmup.Thread, "start", fail)
    view = model_warmup.LocalModelWarmup()
    attempt = CreationAttempt("gateway", ("new",))
    provider = OllamaPlayerInputUnderstandingProvider("http://127.0.0.1:11434/v1", "start-fail", 1)
    with pytest.raises(RuntimeError) as caught:
        view.start(provider)
    _historical_warmup_subscription(view, attempt, view._job)
    assert caught.value is failure
    subscription, = view.subscriptions
    assert subscription.future.exception() is failure
    assert subscription.future.warmup_failures[0][0] is failure
    assert not subscription.future.warmup_worker_started
    assert subscription.future.warmup_worker.ident is None
    evidence = view.lifecycle_evidence().jobs[0]
    assert evidence.thread_start == evidence.thread_termination == "UNKNOWN"
    assert evidence.worker_entry == evidence.body_exit == "UNKNOWN"
    assert evidence.future_outcome == "FAILED"
    assert evidence.failure_ids == (id(failure),)
    assert dict(attempt.resources)[subscription.subscription_id] is subscription
    assert view.status().state == "failed"
    view.close()


@pytest.mark.skipif(__import__("importlib.util").util.find_spec("pytestqt") is None,
                    reason="existing environment lacks pytest-qt; no replacement qtbot")
def test_window_keeps_gateway_and_dispatch_when_creation_release_is_blocked(qtbot):
    from PySide6.QtGui import QCloseEvent
    from PySide6.QtCore import QTimer
    from PySide6.QtCore import QCoreApplication
    from anchor_desktop.app import MainWindow, _CreationExitBoundary
    from anchor_desktop.engine import UnavailableEngineGateway

    class Gateway(UnavailableEngineGateway):
        closed = 0

        def close(self):
            self.closed += 1

        def creation_release_blockers(self):
            return (("original-attempt", ("creation_execution_not_terminated",)),)

    gateway = Gateway()
    boundary = _CreationExitBoundary(QCoreApplication.instance(), gateway)
    window = MainWindow(gateway, exit_boundary=boundary)
    qtbot.addWidget(window)
    event = QCloseEvent()
    window.closeEvent(event)
    assert not event.isAccepted()
    assert window.gateway is gateway
    dispatched = []
    QTimer.singleShot(0, lambda: dispatched.append(True))
    qtbot.waitUntil(lambda: bool(dispatched), timeout=1000)
    assert gateway.closed == 1


@pytest.mark.parametrize("ordering", ["input_first", "removal_first", "coordinator_raises"])
def test_f1_same_session_input_handoff_and_removal(p42_gateway, monkeypatch, ordering):
    from anchor_desktop.management import RemovalPreview
    from anchor_desktop.model_warmup import ModelWarmupStatus

    gateway = p42_gateway
    world_id = "rain-harbor"
    request_binding = SimpleNamespace(session_id="f1-session")
    session = SimpleNamespace(package=SimpleNamespace(world_id=world_id),
                              runtime=SimpleNamespace(context=SimpleNamespace(player_session=request_binding)))
    gateway._active = session
    preview = RemovalPreview("f1-plan", "instance", world_id, "session", "", "", "", "", True)
    selection = (preview, (), session)
    gateway._removal_plans[preview.token] = selection
    worker, removal_work = Future(), Future()
    handle = SimpleNamespace(completion=worker)
    submissions, inputs, warmups = [], [], []
    failure = OSError("Coordinator may have accepted the request")

    def coordinator(request):
        assert not gateway._lock._is_owned()
        inputs.append(request)
        if ordering == "coordinator_raises":
            raise failure
        return handle

    def warmup(provider):
        warmups.append(provider)
        if ordering == "removal_first":
            gateway.begin_removal(preview.token)

    def submit(work):
        submissions.append(work)
        return removal_work

    session.player_tasks = SimpleNamespace(submit_input=coordinator)
    gateway._warmup = SimpleNamespace(start=warmup, status=lambda: ModelWarmupStatus("ready"))
    monkeypatch.setattr(gateway._executor, "submit", submit)
    run_stage = gateway._run_stage

    def before_invoke(claim, name, effect, **kwargs):
        if claim.scope.kind != "input" or name != "submit":
            return run_stage(claim, name, effect, **kwargs)

        def body():
            assert claim.stages[name].state == "HANDOFF_ENTERED" and inputs == []
            assert not gateway._lock._is_owned()
            with pytest.raises(BlockingIOError, match="input_handoff_in_progress"):
                gateway.begin_removal(preview.token)
            assert gateway._removal_plans[preview.token] is selection
            assert gateway._removal_token is None and submissions == []
            return effect()

        return run_stage(claim, name, body, **kwargs)

    monkeypatch.setattr(gateway, "_run_stage", before_invoke)
    if ordering == "input_first":
        request_id = gateway.submit_input("draft")
        assert gateway._handles[request_id] is handle and not worker.done()
        gateway.begin_removal(preview.token)
        assert len(submissions) == 1 and len(inputs) == 1
        assert not worker.done() and preview.token not in gateway._removal_plans
    elif ordering == "removal_first":
        with pytest.raises(RuntimeError, match="management_operation_in_progress"):
            gateway.submit_input("draft")
        assert len(submissions) == 1 and inputs == []
    else:
        with pytest.raises(OSError) as caught:
            gateway.submit_input("draft")
        assert caught.value is failure and len(inputs) == 1 and submissions == []
    claim = next(op for op in gateway._operation_history if op.scope.kind == "input")
    assert len(warmups) == 1 and claim.stages["warmup"].outcome == "RETURNED"
    stage = claim.stages["submit"]
    if ordering == "removal_first":
        assert stage.state == "NOT_ENTERED" and not stage.invoked
    elif ordering == "coordinator_raises":
        assert stage.outcome == "UNKNOWN" and stage.failure is failure and stage.traceback is not None
    else:
        assert stage.outcome == "RETURNED" and stage.result is handle


@pytest.mark.parametrize("replacement", [False, True])
def test_f1_future_sample_cannot_authorize_a_later_stage(p42_gateway, replacement):
    gateway = p42_gateway
    old = Future()
    gateway._removal = old
    if replacement:
        old.cancel()
    sampled = gateway._removal_settlement("rain-harbor")
    calls = []
    if replacement:
        gateway._removal = Future()
    else:
        old.cancel()
    with pytest.raises(RuntimeError, match="management_operation_in_progress"):
        with gateway._operation("sampled_stage", (), (), ("effect",)) as claim:
            gateway._run_stage(claim, "effect", lambda: calls.append("effect"), validate=sampled)
    assert claim.stages["effect"].state == "NOT_ENTERED" and calls == []
    if replacement:
        assert gateway._removal is not old and not gateway._removal.done()
    else:
        assert gateway._removal is old and old.cancelled()


def test_f1_eligibility_cannot_override_existing_close_cutoff(p42_gateway):
    gateway = p42_gateway
    checks, effects = [], []
    with pytest.raises(RuntimeError, match="host_closed"):
        with gateway._operation("reserved_f1_stage", (), (), ("effect",)) as claim:
            gateway.close()
            gateway._run_stage(claim, "effect", lambda: effects.append("effect"),
                               validate=lambda: checks.append("eligible"))
    assert claim.stages["effect"].state == "NOT_ENTERED"
    assert checks == effects == []


def test_f1_entered_save_handoff_keeps_original_scope_on_close_collision(p42_gateway, monkeypatch):
    gateway = p42_gateway
    session = SimpleNamespace(package=SimpleNamespace(world_id="rain-harbor"))
    gateway._active = session
    saved = Future()
    submitted = []

    def submit(work):
        assert not gateway._lock._is_owned()
        save = next(op for op in gateway._claims if op.scope.kind == "save")
        assert save.scope.target == (session,) and save.scope.target[0] is session
        assert save.stages["submit"].state == "HANDOFF_ENTERED"
        with pytest.raises(BlockingIOError, match="collided") as caught:
            gateway.close()
        submitted.append((work, caught.value))
        return saved

    monkeypatch.setattr(gateway._executor, "submit", submit)
    gateway.begin_save()
    save = next(op for op in gateway._operation_history if op.scope.kind == "save")
    assert len(submitted) == 1 and save.stages["submit"].result is saved
    assert save.stages["submit"].outcome == "RETURNED" and gateway._save is saved
    close = gateway._close_snapshot()
    assert close.session is session and close.failure is submitted[0][1]
    assert all(state == "NOT_ENTERED" for _, state, *_ in close.stages)
    with pytest.raises(RuntimeError, match="host_closed"):
        gateway.begin_save()
    assert len(submitted) == 1


@pytest.fixture
def p46b_published_custody(creation_host_inputs, tmp_path, monkeypatch):
    from anchor_desktop.host import start_new_world
    from anchor_desktop.product_gateway import DesktopProductGateway

    package, trust = creation_host_inputs
    authority = object()
    gateway = DesktopProductGateway(saves_root=tmp_path, input_understanding_provider=object(),
                                    _relay_seal_authority=authority)
    work = []
    future = Future()
    monkeypatch.setattr(gateway._executor, "submit", lambda run: (work.append(run), future)[1])

    def build(attempt):
        session = start_new_world(package, trust=trust)
        attempt.returned(session)
        return session

    attempt = gateway._submit_creation(("new_world", "rain-harbor"), build)
    session = work[0]()
    future.set_result(session)
    try:
        yield gateway, session, attempt, authority
    finally:
        session.close()
        gateway._executor.shutdown(wait=True, cancel_futures=True)


@pytest.mark.parametrize("fault", ["wrong_owner", "unpublished", "partial", "substitute_attempt",
                                 "substitute_coordinator", "open", "expired", "exact"])
def test_p46b_seal_requires_exact_published_original_custody(p46b_published_custody, monkeypatch, fault):
    from threading import get_ident
    from cognitive_world.player.async_coordinator import _RelaySealRequest

    gateway, session, attempt, authority = p46b_published_custody
    coordinator = session.player_tasks
    if fault != "unpublished":
        assert gateway.entry_status().state == "ready"
    if fault == "partial":
        gateway._entry_operation.disposition.publication_exit = "RAISED"
    elif fault == "substitute_attempt":
        gateway._session_custody[id(session)].attempt = object()
    if fault != "open":
        coordinator.close()
    if fault == "substitute_coordinator":
        with monkeypatch.context() as patch:
            patch.setattr(session, "player_tasks", object())
            with pytest.raises(PermissionError):
                gateway._authorize_relay_seal(session, authority=authority)
    elif fault == "expired":
        requests = []

        def interrupt(request):
            requests.append(request)
            raise RuntimeError("seal invocation interrupted before entry")

        with monkeypatch.context() as patch:
            patch.setattr(coordinator, "_seal_relay_admission", interrupt)
            with pytest.raises(RuntimeError, match="interrupted"):
                gateway._authorize_relay_seal(session, authority=authority)
        expired, = requests
        assert not expired.live
        with pytest.raises(PermissionError):
            coordinator._seal_relay_admission(expired)
    elif fault != "exact":
        with pytest.raises(PermissionError):
            gateway._authorize_relay_seal(session, authority=object() if fault == "wrong_owner" else authority)
    else:
        gateway.leave_world()
        binding = gateway._session_custody[id(session)].relay_seal_binding
        forged = _RelaySealRequest(binding, get_ident())
        with pytest.raises(PermissionError):
            coordinator._seal_relay_admission(forged)
        gateway._authorize_relay_seal(session, authority=authority)
        seal = coordinator._relay_seal
        assert seal.binding.attempt is attempt and seal.binding.session is session
        assert seal.binding.coordinator is coordinator and not seal.live
        with pytest.raises(PermissionError):
            coordinator._seal_relay_admission(seal)
        gateway._authorize_relay_seal(session, authority=authority)
        assert coordinator._relay_seal is seal
        return
    assert coordinator.lifecycle_evidence().result_delivery_scope == "OPEN"


@pytest.mark.parametrize("standalone", [False, True], ids=["unpublished", "standalone"])
def test_p46b_rejects_caller_issued_seal_for_unpublished_or_standalone_coordinator(
    p46b_published_custody, close_session, standalone,
):
    from contextvars import ContextVar
    from threading import get_ident
    from cognitive_world.player.async_coordinator import _RelaySealBinding, _RelaySealRequest
    from cognitive_world.runtime.creation_custody import CreationAttempt

    gateway, unpublished, attempt, _ = p46b_published_custody
    session = close_session if standalone else unpublished
    try:
        coordinator = session.player_tasks
        session.close()
        claimed_invocation = ContextVar("caller_claimed_invocation", default=None)
        with pytest.raises(PermissionError, match="trusted Gateway composition"):
            CreationAttempt(
                attempt.owner_id, attempt.request, _relay_seal_issuer=(gateway, claimed_invocation.get),
            )
        request = _RelaySealRequest(_RelaySealBinding(gateway, attempt, session, coordinator), get_ident())
        token = claimed_invocation.set(request)
        try:
            with pytest.raises(PermissionError):
                coordinator._seal_relay_admission(request)
        finally:
            claimed_invocation.reset(token)
        assert coordinator.lifecycle_evidence().result_delivery_scope == "OPEN"
        assert coordinator._relay_seal is None
    finally:
        close_session.close()


def test_p46b_close_collision_keeps_unentered_stages_unresolved(p42_gateway, monkeypatch):
    gateway = p42_gateway
    worker = Future()
    failures = []
    shutdowns = []
    executor = gateway._executor

    def submit(work):
        with pytest.raises(BlockingIOError, match="collided") as caught:
            gateway.close()
        failures.append(caught.value)
        worker.set_result(work())
        return worker

    with monkeypatch.context() as patch:
        patch.setattr(executor, "submit", submit)
        patch.setattr(executor, "shutdown", lambda **kwargs: shutdowns.append(kwargs))
        patch.setattr(gateway, "_list_saves", lambda world_id: ())
        request_id = gateway.begin_save_listing("rain-harbor")
        assert gateway._listing == (request_id, worker) and worker.result() == ()
        evidence = gateway.lifecycle_evidence()
        close = next(operation for operation in evidence.operations if operation.kind == "close")
        assert close.state == "FAILED"
        assert all(stage.state == stage.outcome == "NOT_ENTERED" for stage in close.stages)
        assert evidence.closure_validity == "VALID" and evidence.producer_exclusion == "EXCLUDED"
        assert evidence.child_settlement == "UNRESOLVED" and not evidence.local_scope_closed
        assert f"close_unentered:{close.identity}:executor_shutdown" in evidence.closure_blockers
        with pytest.raises(BlockingIOError) as repeated:
            gateway.close()
        assert repeated.value is failures[0] and not shutdowns


def test_p46b_gateway_revalidates_child_with_parent_generation_unchanged(
    p46b_published_custody, monkeypatch,
):
    gateway, session, attempt, authority = p46b_published_custody
    assert gateway.entry_status().state == "ready"
    gateway.close()
    coordinator = session.player_tasks
    observe = coordinator.lifecycle_evidence
    generation = gateway._closure_generation
    assert observe().result_delivery_scope == "OPEN"

    def sample_then_seal():
        old = observe()
        gateway._authorize_relay_seal(session, authority=authority)
        return old

    with monkeypatch.context() as patch:
        patch.setattr(coordinator, "lifecycle_evidence", sample_then_seal)
        old_gateway = gateway.lifecycle_evidence()
    assert old_gateway.closure_validity == "STALE" and not old_gateway.local_scope_closed
    assert gateway._closure_generation == generation
    fresh = gateway.lifecycle_evidence()
    assert fresh.closure_validity == "VALID"
    assert fresh.local_scope_closed
    assert fresh.executor_termination == fresh.responsibility_release == "UNKNOWN"


def test_p46b_contradictory_attempt_identity_prevents_positive_closure(
    p46b_published_custody, monkeypatch,
):
    gateway, session, attempt, authority = p46b_published_custody
    assert gateway.entry_status().state == "ready"
    gateway.close()
    gateway._authorize_relay_seal(session, authority=authority)
    snapshot = attempt.local_closure_evidence()
    with attempt._lock:
        attempt._construction["session"].resource = object()
    assert attempt.local_closure_evidence() != snapshot
    evidence = gateway.lifecycle_evidence()
    assert not evidence.local_scope_closed
    assert f"attempt_coverage:{attempt.attempt_id}" in evidence.closure_blockers


def test_p46b_exit_boundary_has_no_automatic_seal(p46b_published_custody):
    from PySide6.QtCore import QCoreApplication
    from anchor_desktop.app import _CreationExitBoundary

    qapp = QCoreApplication.instance() or QCoreApplication([])
    gateway, session, _, _ = p46b_published_custody
    assert gateway.entry_status().state == "ready"
    exit_boundary = _CreationExitBoundary(qapp, gateway)
    try:
        assert exit_boundary.request() is False
        assert exit_boundary.request() is False
        assert session.player_tasks.lifecycle_evidence().result_delivery_scope == "OPEN"
        assert gateway.lifecycle_evidence().local_scope_closed is False
    finally:
        qapp.removeEventFilter(exit_boundary)


def _submit_f2_result(gateway, monkeypatch, session, *, future=None):
    future = Future() if future is None else future
    work = []
    monkeypatch.setattr(gateway._executor, "submit", lambda run: (work.append(run), future)[1])

    def build(attempt):
        attempt.returned(session)
        return session

    attempt = gateway._submit_creation(("new_world", "rain-harbor"), build)
    operation = gateway._entry_operation
    future.set_result(work[0]())
    assert operation.stages["submit"].result is attempt.submitted_future is future
    return operation, attempt, future


@pytest.mark.parametrize("decision", ["ADOPT", "REJECT"])
def test_f2_concurrent_observers_preserve_one_disposition(p42_gateway, monkeypatch, decision):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier, Event, get_ident

    gateway = p42_gateway
    sampling = Barrier(3, timeout=5)
    sample_release, entered, effect_release, observer_returned = (Event() for _ in range(4))
    session = SimpleNamespace(package=SimpleNamespace(opening="opening"))

    class ObservedFuture(Future):
        def result(self, timeout=None):
            sampling.wait()
            assert sample_release.wait(5)
            return super().result(timeout)

    operation, attempt, future = _submit_f2_result(gateway, monkeypatch, session, future=ObservedFuture())
    method = "adopted" if decision == "ADOPT" else "rejected"
    original = getattr(attempt, method)
    calls = []

    def record(result):
        calls.append((get_ident(), result))
        entered.set()
        assert effect_release.wait(5)
        return original(result)

    def observe():
        status = gateway.entry_status()
        observer_returned.set()
        return status.state

    monkeypatch.setattr(attempt, method, record)
    with ThreadPoolExecutor(max_workers=2) as pool:
        observations = [pool.submit(observe), pool.submit(observe)]
        try:
            sampling.wait()
            if decision == "REJECT":
                replacement, _, replacement_future = _submit_f2_result(gateway, monkeypatch, object())
            sample_release.set()
            assert entered.wait(5)
            assert observer_returned.wait(5)
            disposition = operation.disposition
            assert disposition.claim.stages["disposition"].outcome == "ENTERED_PENDING"
            assert disposition.future is future
            assert disposition.attempt is attempt
            assert disposition.session is session
            assert disposition.decision == decision
            assert calls == [(disposition.claim.owner, session)]
        finally:
            sample_release.set()
            effect_release.set()
        expected = ["ready", "starting"] if decision == "ADOPT" else ["starting", "starting"]
        assert sorted(item.result(timeout=5) for item in observations) == expected
    assert disposition.domain_confirmed and not disposition.unresolved
    assert disposition.claim not in gateway._claims
    assert operation in gateway._operation_history
    assert len(calls) == 1
    if decision == "REJECT":
        assert gateway._entry is replacement_future and replacement.disposition is None
        assert "result_adopted" not in facts(attempt)


@pytest.mark.parametrize("mismatch", ["future", "attempt", "resource", "operation"])
def test_f2_identity_mismatch_cannot_authorize_disposition(p42_gateway, monkeypatch, mismatch):
    gateway = p42_gateway
    session = SimpleNamespace(package=SimpleNamespace(opening="opening"))
    operation, attempt, _ = _submit_f2_result(gateway, monkeypatch, session)
    calls = []

    def counted(result):
        calls.append(result)

    monkeypatch.setattr(CreationAttempt, "adopted", lambda self, value: counted(value))
    monkeypatch.setattr(CreationAttempt, "rejected", lambda self, value: counted(value))
    if mismatch == "future":
        gateway._entry = Future()
        gateway._entry.set_result(session)
    elif mismatch == "attempt":
        gateway._entry_attempt = CreationAttempt("other", ("new_world",))
    elif mismatch == "resource":
        monkeypatch.setattr(CreationAttempt, "resources", property(lambda self: (("session", object()),)))
    else:
        gateway._entry_operation = None
    assert gateway.entry_status().state != "ready"
    assert not calls
    assert operation.disposition is None


def test_f2_domain_partial_failure_and_callback_reentry_do_not_replay(p42_gateway, monkeypatch):
    gateway = p42_gateway
    session = SimpleNamespace(package=SimpleNamespace(opening="opening"))
    operation, attempt, _ = _submit_f2_result(gateway, monkeypatch, session)
    original = attempt.adopted
    failure = RuntimeError("after adoption effect")
    callback = Future()
    observations = []
    traceback_at_raise = []

    callback.add_done_callback(lambda done: observations.append(gateway.entry_status().state))

    def partial(result):
        original(result)
        callback.set_result(None)
        try:
            raise failure
        except RuntimeError as error:
            traceback_at_raise.append(error.__traceback__)
            raise

    monkeypatch.setattr(attempt, "adopted", partial)
    with pytest.raises(RuntimeError) as caught:
        gateway.entry_status()
    disposition = operation.disposition
    domain = disposition.claim.stages["disposition"]
    assert domain.failure is caught.value is failure
    assert domain.traceback.tb_next is traceback_at_raise[0]
    assert disposition.claim.traceback is domain.traceback
    assert domain.outcome == "RAISED_UNKNOWN" and disposition.unresolved
    assert not disposition.domain_confirmed and gateway._active is None
    assert observations == ["starting"]
    assert gateway.entry_status().state == "starting"
    assert facts(attempt).count("result_adopted") == 1
    assert all(stage.state == "NOT_ENTERED" for stage in disposition.publication.values())


def test_f2_close_wins_before_disposition_authorization(p42_gateway, monkeypatch):
    gateway = p42_gateway

    class CloseWhileSampling(Future):
        def result(self, timeout=None):
            gateway.close()
            return super().result(timeout)

    calls = []
    session = SimpleNamespace(close=lambda: calls.append("close"))
    operation, attempt, _ = _submit_f2_result(gateway, monkeypatch, session, future=CloseWhileSampling())
    assert gateway.entry_status().error_code == "host_closed"
    assert operation.disposition is None
    assert not calls and "result_adopted" not in facts(attempt) and "result_rejected" not in facts(attempt)
    assert gateway._close_snapshot().session is None


@pytest.mark.parametrize("pause", ["before_invoke", "domain", "opening_prepare"])
def test_f2_close_collision_preserves_incumbent_and_never_closes_unpublished_session(
    p42_gateway, monkeypatch, pause,
):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event, get_ident

    gateway = p42_gateway
    entered, release = Event(), Event()
    calls, closes = [], []

    def pause_here():
        entered.set()
        assert release.wait(5)

    class Package:
        @property
        def opening(self):
            if pause == "opening_prepare":
                pause_here()
            return "opening"

    session = SimpleNamespace(package=Package(), close=lambda: closes.append("close"))
    operation, attempt, future = _submit_f2_result(gateway, monkeypatch, session)
    original = attempt.adopted

    def adopt(result):
        calls.append((get_ident(), result))
        if pause == "domain":
            pause_here()
        return original(result)

    monkeypatch.setattr(attempt, "adopted", adopt)
    execute = gateway._execute_disposition
    if pause == "before_invoke":
        def hold_before_invoke(*args):
            pause_here()
            return execute(*args)

        monkeypatch.setattr(gateway, "_execute_disposition", hold_before_invoke)
    with ThreadPoolExecutor(max_workers=1) as pool:
        observation = pool.submit(gateway.entry_status)
        try:
            assert entered.wait(5)
            disposition = operation.disposition
            assert disposition.domain_confirmed is (pause == "opening_prepare")
            if pause == "before_invoke":
                domain = disposition.claim.stages["disposition"]
                assert domain.outcome == "ENTERED_PENDING" and not domain.invoked
                with pytest.raises(PermissionError):
                    execute(operation, disposition)
                assert not calls
            with pytest.raises(BlockingIOError) as collision:
                gateway.close()
            assert gateway.entry_status().error_code == "host_closed"
            assert gateway._close_snapshot().collision
        finally:
            release.set()
        assert observation.result(timeout=5).error_code == "host_closed"
    assert calls == [(disposition.claim.owner, session)]
    assert disposition.future is future and disposition.session is session and disposition.attempt is attempt
    assert disposition.domain_confirmed and disposition.unresolved
    assert disposition.claim.stages["disposition"].outcome == "RETURNED"
    assert gateway._active is None and not gateway._session_custody
    assert not gateway._handles and gateway.take_opening() == ""
    assert not closes and not gateway.creation_exit_ready()
    with pytest.raises(BlockingIOError) as repeated:
        gateway.close()
    assert repeated.value is collision.value
    snapshot = gateway._close_snapshot()
    assert snapshot.session is None
    assert all(stage[1] == "NOT_ENTERED" for stage in snapshot.stages)
    assert any(item[-1] == disposition.snapshot() for item in snapshot.operations)
    evidence = gateway.lifecycle_evidence()
    assert (id(operation), id(session), "UNSELECTED") in evidence.d3
    assert evidence.executor_termination == "UNKNOWN"
    assert gateway.lifecycle_evidence() == evidence
    assert not closes


@pytest.mark.parametrize("failure_stage", ["opening_prepare", "custody", "foreground", "handles", "opening"])
def test_f2_publication_failure_preserves_adoption_and_only_confirmed_prior_stages(
    p42_gateway, monkeypatch, failure_stage,
):
    gateway = p42_gateway
    failure = RuntimeError(failure_stage)
    closes = []

    def fail():
        raise failure

    class Package:
        @property
        def opening(self):
            if failure_stage == "opening_prepare":
                fail()
            return "opening"

    session = SimpleNamespace(package=Package(), close=lambda: closes.append(session))
    operation, attempt, _ = _submit_f2_result(gateway, monkeypatch, session)
    publish = gateway._publish_entry_stage

    def inject(disposition, name, write, *args, **kwargs):
        return publish(disposition, name, fail if name == failure_stage else write, *args, **kwargs)

    monkeypatch.setattr(gateway, "_publish_entry_stage", inject)
    with pytest.raises(RuntimeError) as caught:
        gateway.entry_status()
    disposition = operation.disposition
    assert disposition.domain_confirmed and disposition.unresolved and disposition.session is session
    failed = disposition.publication[failure_stage]
    assert failed.failure is caught.value is failure and failed.traceback is not None
    assert failed.outcome in {"RAISED_UNKNOWN", "UNKNOWN"}
    stages = list(disposition.publication)
    index = stages.index(failure_stage)
    assert all(disposition.publication[name].outcome == "RETURNED" for name in stages[:index])
    assert all(disposition.publication[name].state == "NOT_ENTERED" for name in stages[index + 1:])
    assert gateway.entry_status().state != "ready"
    assert gateway.take_opening() == "" and not closes
    assert facts(attempt).count("result_adopted") == 1
    if gateway._active is None:
        gateway.close()
        snapshot = gateway._close_snapshot()
        assert snapshot.session is None
        assert next(item for item in snapshot.stages if item[0] == "session_close")[1:3] == (
            "NOT_ENTERED", "NOT_APPLICABLE",
        )
        assert not closes and not gateway.creation_exit_ready()
    else:
        assert gateway._active is session
        assert gateway._session_custody[id(session)].attempt is attempt


@pytest.mark.parametrize("damage", ["session", "custody", "handles", "opening", "cutoff"])
def test_f2_readiness_guards_both_observation_paths(p42_gateway, monkeypatch, damage):
    gateway = p42_gateway
    session = SimpleNamespace(package=SimpleNamespace(opening="opening"))
    operation, _, _ = _submit_f2_result(gateway, monkeypatch, session)
    assert gateway.entry_status().state == "ready"  # After publication.
    assert gateway.entry_status().state == "ready"  # Initial locked observation.
    assert operation.disposition.readiness_established

    def disturb():
        if damage == "session":
            gateway._active = object()
        elif damage == "custody":
            gateway._session_custody.clear()
        elif damage == "handles":
            gateway._handles = {}
        elif damage == "opening":
            gateway._opening_pending = ""
        else:
            gateway._closed = True

    disturb()
    assert gateway.entry_status().state != "ready"
    assert gateway.take_opening() == ""
    assert operation.disposition.readiness_established  # Historical fact is retained.


def test_f2_ready_after_another_observer_publishes_during_future_sample(p42_gateway, monkeypatch):
    gateway = p42_gateway
    session = SimpleNamespace(package=SimpleNamespace(opening="opening"))
    nested_observations = []

    class PublicationDuringSample(Future):
        def result(self, timeout=None):
            if not nested_observations:
                nested_observations.append(None)
                nested_observations[0] = gateway.entry_status().state
            return super().result(timeout)

    operation, attempt, _ = _submit_f2_result(gateway, monkeypatch, session, future=PublicationDuringSample())
    assert gateway.entry_status().state == "ready"  # After the Future sample.
    assert nested_observations == ["ready"]
    assert operation.disposition.readiness_established
    assert facts(attempt).count("result_adopted") == 1


def test_f2_published_session_uses_existing_p41_close_once(p42_gateway, close_session, monkeypatch):
    gateway, session = p42_gateway, close_session
    original_close = session.close
    calls = []

    def counted_close():
        calls.append(session)
        return original_close()

    monkeypatch.setattr(session, "close", counted_close)
    operation, attempt, _ = _submit_f2_result(gateway, monkeypatch, session)
    assert gateway.entry_status().state == "ready"
    assert gateway.close() is None
    assert gateway.close() is None
    snapshot = gateway._close_snapshot()
    assert snapshot.session is operation.disposition.session is session
    assert snapshot.attempt is attempt
    assert snapshot.session_close == ("RETURNED", "RETURNED", "RETURNED", None, None)
    assert calls == [session]
    assert gateway.entry_status().error_code == "host_closed"
    assert not gateway.creation_exit_ready()


def _count_d3_effects(session, monkeypatch):
    calls = []
    for owner, name in ((session, "close"), (session.player_tasks, "close"),
                        (session.runtime, "freeze_writes")):
        original = getattr(owner, name)

        def counted(owner=owner, name=name, original=original):
            calls.append((id(owner), name))
            return original()

        monkeypatch.setattr(owner, name, counted)
    return calls


def _d3_cutoff(gateway):
    with pytest.raises(BlockingIOError, match="collided") as caught:
        gateway.close()
    return caught.value


@pytest.mark.parametrize("pause", ["before_adopt", "adopt", "opening"])
def test_d3_original_invocation_closes_exact_session_once(
    p42_gateway, close_session, monkeypatch, pause,
):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event, get_ident

    gateway, session = p42_gateway, close_session
    calls = _count_d3_effects(session, monkeypatch)
    operation, attempt, future = _submit_f2_result(gateway, monkeypatch, session)
    entered, release = Event(), Event()
    adopters = []

    def hold():
        entered.set()
        assert release.wait(5)

    adopt = attempt.adopted

    def adopted(target):
        adopters.append((get_ident(), target))
        if pause == "adopt":
            hold()
        return adopt(target)

    monkeypatch.setattr(attempt, "adopted", adopted)
    if pause == "before_adopt":
        execute = gateway._execute_disposition

        def paused_execute(*args):
            hold()
            return execute(*args)

        monkeypatch.setattr(gateway, "_execute_disposition", paused_execute)
    if pause == "opening":
        class Package:
            @property
            def opening(self):
                hold()
                return "unpublished opening"

        monkeypatch.setattr(session, "package", Package())

    with ThreadPoolExecutor(max_workers=1) as pool:
        original = pool.submit(gateway.entry_status)
        try:
            assert entered.wait(5)
            collision = _d3_cutoff(gateway)
            disposition = operation.disposition
            grant = disposition.d3
            assert grant.operation is operation and grant.claim is disposition.claim
            assert grant.future is future and grant.attempt is attempt and grant.session is session
            assert grant.cutoff is gateway._close_operation
            assert not disposition.publication_terminal and not calls
            assert disposition.domain_confirmed is (pause == "opening")
            with gateway._lock:
                assert gateway._enter_d3_locked(operation, disposition, object()) is None
            assert gateway.entry_status().error_code == "host_closed"
            assert gateway._close_snapshot().d3_closes[0][5] == "CONDITIONAL"
            assert not calls
        finally:
            release.set()
        assert original.result(timeout=5).error_code == "host_closed"

    assert len(adopters) == 1 and adopters[0][0] == disposition.claim.owner
    assert adopters[0][1] is session
    assert disposition.publication_terminal and disposition.publication_exit == "RETURNED"
    assert disposition.publication["foreground"].state == "NOT_ENTERED"
    assert disposition.publication["opening_prepare"].outcome == (
        "RETURNED" if pause == "opening" else "NOT_ENTERED"
    )
    assert grant.close.outcome == "RETURNED" and disposition.invocation is None
    assert grant.close.result == ("RETURNED", "RETURNED", "RETURNED", None, None)
    assert calls == [(id(session), "close"), (id(session.player_tasks), "close"),
                     (id(session.runtime), "freeze_writes")]
    assert gateway._active is None and gateway.take_opening() == ""
    assert gateway.creation_attempts()[0] is attempt and not gateway.creation_exit_ready()
    assert all(stage[1] == "NOT_ENTERED" for stage in gateway._close_snapshot().stages)
    for _ in range(2):
        assert gateway.entry_status().error_code == "host_closed"
        assert gateway.lifecycle_evidence().responsibility_release == "UNKNOWN"
        with pytest.raises(BlockingIOError) as repeated:
            gateway.close()
        assert repeated.value is collision
    assert len(calls) == 3


@pytest.mark.parametrize("failure", ["grant", "adopt", "terminal", "abandoned", "identity", "session",
                                    "foreground", "normal"])
def test_d3_unqualified_operation_does_not_close(
    p42_gateway, close_session, monkeypatch, failure,
):
    gateway, session = p42_gateway, close_session
    calls = _count_d3_effects(session, monkeypatch)
    operation, attempt, _ = _submit_f2_result(gateway, monkeypatch, session)
    original_error = RuntimeError(failure)
    adopt = attempt.adopted
    replacement_calls = []
    replacement = SimpleNamespace(close=lambda: replacement_calls.append("close"))

    def fail(*args):
        raise original_error

    def after_cutoff(target):
        if failure == "grant":
            with pytest.raises(RuntimeError) as caught:
                gateway.close()
            assert caught.value is original_error
        else:
            _d3_cutoff(gateway)
        adopt(target)
        if failure == "adopt":
            fail()
        if failure == "identity":
            operation.stages["attempt"].result = object()
        if failure == "session":
            operation.disposition.session = replacement

    if failure == "grant":
        monkeypatch.setattr(gateway, "_prepare_d3_grant_locked", fail)
    elif failure == "terminal":
        monkeypatch.setattr(gateway, "_mark_publication_terminal_locked", fail)
    elif failure == "abandoned":
        monkeypatch.setattr(gateway, "_settle_disposition", lambda *args: None)
    elif failure == "foreground":
        publish = gateway._publish_entry_stage

        def uncertain_foreground(disposition, name, write, *args, **kwargs):
            if name == "foreground":
                write = fail
            return publish(disposition, name, write, *args, **kwargs)

        monkeypatch.setattr(gateway, "_publish_entry_stage", uncertain_foreground)

    if failure not in {"normal", "foreground"}:
        monkeypatch.setattr(attempt, "adopted", after_cutoff)
    if failure in {"adopt", "terminal", "foreground"}:
        with pytest.raises(RuntimeError) as caught:
            gateway.entry_status()
        assert caught.value is original_error
    else:
        expected = "ready" if failure == "normal" else "failed"
        assert gateway.entry_status().state == expected

    disposition = operation.disposition
    if failure in {"normal", "foreground"}:
        gateway.close()
        assert gateway._close_snapshot().session is (session if failure == "normal" else None)
        assert disposition.d3 is None
    else:
        assert gateway._close_snapshot().collision and gateway._closed
        if failure == "grant":
            assert disposition.d3 is None and gateway._close_snapshot().failure is original_error
            traceback = gateway._close_snapshot().traceback
            assert traceback.tb_frame.f_code.co_name == "close"
            assert traceback.tb_next.tb_frame.f_code.co_name == "fail"
        else:
            assert disposition.d3.close.state == "NOT_ENTERED"
            assert gateway._close_snapshot().d3_closes[0][5] == "EXPIRED"
            assert disposition.invocation is None
    assert len(calls) == (3 if failure == "normal" else 0)
    assert not replacement_calls
    assert gateway.creation_attempts()[0] is attempt
    if failure == "adopt":
        assert not disposition.domain_confirmed
        assert disposition.claim.stages["disposition"].failure is original_error
    if failure == "foreground":
        assert disposition.publication_terminal
        assert disposition.publication["foreground"].outcome == "UNKNOWN"
    if failure in {"terminal", "abandoned"}:
        assert not disposition.publication_terminal


@pytest.mark.parametrize("failure", ["coordinator", "freeze", "evidence", "failed_evidence",
                                    "both", "prior_close", "in_progress"])
def test_d3_close_failure_evidence_and_reentrant_observation(
    p42_gateway, close_session, monkeypatch, failure,
):
    gateway, session = p42_gateway, close_session
    operation, attempt, _ = _submit_f2_result(gateway, monkeypatch, session)
    error, publication_error = RuntimeError(failure), RuntimeError("opening preparation failed")
    calls, observations = [], []
    original_close, adopt = session.close, attempt.adopted
    coordinator_close = session.player_tasks.close
    freeze_writes = session.runtime.freeze_writes
    cutoff_error = []
    original_token = []

    def cutoff():
        cutoff_error.append(_d3_cutoff(gateway))

    def adopting(target):
        if failure != "both":
            cutoff()
        original_token.append(operation.disposition.invocation)
        adopt(target)

    monkeypatch.setattr(attempt, "adopted", adopting)
    if failure == "both":
        class Package:
            @property
            def opening(self):
                cutoff()
                raise publication_error

        monkeypatch.setattr(session, "package", Package())

    def close():
        calls.append("session")
        assert not gateway._lock._is_owned()
        disposition = operation.disposition
        observations.append(gateway._close_snapshot().d3_closes[0][5:8])
        with gateway._lock:
            assert gateway._enter_d3_locked(operation, disposition, object()) is None
            assert gateway._enter_d3_locked(operation, disposition, original_token[0]) is None
        assert gateway.entry_status().error_code == "host_closed"
        assert gateway.lifecycle_evidence().responsibility_release == "UNKNOWN"
        original_close()

    def coordinator():
        calls.append("coordinator")
        if failure == "in_progress":
            assert gateway.entry_status().error_code == "host_closed"
        if failure in {"coordinator", "failed_evidence"}:
            raise error
        coordinator_close()

    def freeze():
        calls.append("freeze")
        if failure in {"freeze", "both"}:
            raise error
        freeze_writes()

    monkeypatch.setattr(session, "close", close)
    monkeypatch.setattr(session.player_tasks, "close", coordinator)
    monkeypatch.setattr(session.runtime, "freeze_writes", freeze)
    if failure in {"evidence", "failed_evidence"}:
        evidence_error = RuntimeError("Close evidence could not be recorded")

        def lose_evidence(*args):
            raise evidence_error

        monkeypatch.setattr(gateway, "_publish_d3_close", lose_evidence)
    if failure == "prior_close":
        original_close()
        calls.clear()
        assert gateway.entry_status().error_code == "host_closed"
    elif failure == "in_progress":
        original_close()
    else:
        with pytest.raises(RuntimeError) as caught:
            gateway.entry_status()
        expected_error = publication_error if failure == "both" else error
        assert caught.value is (evidence_error if failure == "evidence" else expected_error)

    disposition = operation.disposition
    stage = disposition.d3.close
    assert observations == ([] if failure in {"prior_close", "in_progress"} else
                            [("CONSUMED", "EFFECT_ENTERED", "ENTERED_PENDING")])
    expected_calls = {
        "coordinator": ["session", "coordinator"],
        "failed_evidence": ["session", "coordinator"],
        "prior_close": [],
        "in_progress": ["coordinator", "freeze"],
    }.get(failure, ["session", "coordinator", "freeze"])
    assert calls == expected_calls
    snapshot = session._close_snapshot()
    if failure in {"evidence", "prior_close", "in_progress"}:
        assert snapshot.state == "RETURNED" and snapshot.failure is None
        if failure == "evidence":
            assert stage.outcome == "UNKNOWN" and stage.publication_failure[0] is evidence_error
        else:
            assert stage.outcome == "UNKNOWN" and not stage.invoked
            assert stage.result.state == ("IN_PROGRESS" if failure == "in_progress" else "RETURNED")
    else:
        if failure == "failed_evidence":
            assert stage.outcome == "UNKNOWN" and stage.publication_failure[0] is evidence_error
        else:
            assert stage.outcome == "FAILED" and stage.result is not None
        assert stage.failure is snapshot.failure is error
        assert stage.traceback is snapshot.traceback and stage.traceback is not None
        if failure in {"coordinator", "failed_evidence"}:
            assert snapshot.runtime_freeze == "NOT_ENTERED"
        else:
            assert snapshot.coordinator_close == "RETURNED"
        if failure == "both":
            prepare = disposition.publication["opening_prepare"]
            assert prepare.failure is disposition.claim.failure is publication_error
            assert prepare.traceback is disposition.claim.traceback and prepare.traceback is not None
    with pytest.raises(BlockingIOError) as repeated:
        gateway.close()
    assert repeated.value is cutoff_error[0]
    gateway.lifecycle_evidence()
    assert calls == expected_calls and gateway.creation_attempts()[0] is attempt
    assert not gateway.creation_exit_ready()


def test_d3_exit_observation_cannot_close_or_release(qapp, p42_gateway, close_session, monkeypatch):
    from anchor_desktop.app import _CreationExitBoundary

    gateway, session = p42_gateway, close_session
    calls = _count_d3_effects(session, monkeypatch)
    operation, attempt, _ = _submit_f2_result(gateway, monkeypatch, session)
    adopt = attempt.adopted
    boundary = _CreationExitBoundary(qapp, gateway)

    def adopt_after_exit_veto(target):
        assert boundary.request() is False
        assert gateway._close_snapshot().collision and not calls
        assert not operation.disposition.publication_terminal
        adopt(target)

    monkeypatch.setattr(attempt, "adopted", adopt_after_exit_veto)
    try:
        assert gateway.entry_status().error_code == "host_closed"
        assert len(calls) == 3
        assert operation.disposition.d3.close.outcome == "RETURNED"
        assert len(boundary.failures) == 1
        for _ in range(2):
            assert boundary.request() is False
        assert not boundary.observation_failures
        assert len(calls) == 3 and gateway.creation_attempts()[0] is attempt
        assert not gateway.creation_exit_ready()
    finally:
        qapp.removeEventFilter(boundary)


@pytest.mark.parametrize("boundary", ["before_cutoff", "after_cutoff", "installation", "cleanup"])
def test_d3_handoff_unwind_retires_original_claim(p42_gateway, close_session, monkeypatch, boundary):
    from concurrent.futures import ThreadPoolExecutor

    gateway, session = p42_gateway, close_session
    calls = _count_d3_effects(session, monkeypatch)
    operation, attempt, future = _submit_f2_result(gateway, monkeypatch, session)
    error = KeyboardInterrupt("disposition interrupted")
    recording_error = RuntimeError("cleanup evidence interrupted")
    tokens = []

    def interrupt(original, disposition, token):
        assert original is operation and disposition is operation.disposition
        assert disposition.claim in gateway._claims
        assert disposition.invocation is token
        tokens.append(token)
        if boundary in {"after_cutoff", "cleanup"}:
            _d3_cutoff(gateway)
            assert disposition.d3.close.state == "NOT_ENTERED"
        raise error

    if boundary == "installation":
        enter = gateway._enter_stage_locked

        def interrupt_install(claim, name, **kwargs):
            if name == "disposition":
                interrupt(operation, operation.disposition, operation.disposition.invocation)
            return enter(claim, name, **kwargs)

        monkeypatch.setattr(gateway, "_enter_stage_locked", interrupt_install)
    else:
        monkeypatch.setattr(gateway, "_execute_disposition", interrupt)
    if boundary == "cleanup":
        finish = gateway._finish_claim

        def interrupt_cleanup(claim, failure=None):
            if claim is operation.disposition.claim:
                raise recording_error
            return finish(claim, failure)

        monkeypatch.setattr(gateway, "_finish_claim", interrupt_cleanup)

    with pytest.raises(KeyboardInterrupt) as caught:
        gateway.entry_status()
    disposition = operation.disposition
    assert caught.value is disposition.claim.failure is error
    assert disposition.claim.traceback is not None
    assert disposition.invocation is None and disposition.claim not in gateway._claims
    assert not disposition.publication_terminal and not disposition.domain_confirmed
    assert disposition.future is future and disposition.attempt is attempt and disposition.session is session
    assert operation in gateway._operation_history and gateway.creation_attempts()[0] is attempt
    if boundary in {"before_cutoff", "installation"}:
        gateway.close()
        assert disposition.d3 is None and not gateway._close_snapshot().collision
    else:
        assert gateway._close_snapshot().d3_closes[0][5] == "EXPIRED"
        with gateway._lock:
            assert gateway._enter_d3_locked(operation, disposition, tokens[0]) is None
        if boundary == "cleanup":
            assert disposition.cleanup_failure[0] is recording_error
    with ThreadPoolExecutor(max_workers=1) as pool:
        assert pool.submit(gateway.entry_status).result(timeout=5).error_code == "host_closed"
    assert not calls and not gateway.creation_exit_ready()


def test_d3_wrong_token_and_idempotent_outer_cleanup(p42_gateway, close_session, monkeypatch):
    gateway, session = p42_gateway, close_session
    calls = _count_d3_effects(session, monkeypatch)
    operation, attempt, _ = _submit_f2_result(gateway, monkeypatch, session)
    adopt, enter = attempt.adopted, gateway._enter_d3_locked
    finalize, finish = gateway._finish_disposition, gateway._finish_claim
    finalized = []

    def adopted(target):
        _d3_cutoff(gateway)
        return adopt(target)

    def probe(original, disposition, token):
        stage = disposition.d3.close
        assert disposition.publication_terminal and disposition.domain_confirmed
        assert stage.state == "NOT_ENTERED"
        assert enter(original, disposition, object()) is None and stage.state == "NOT_ENTERED"
        grant = enter(original, disposition, token)
        assert grant is disposition.d3 and stage.outcome == "ENTERED_PENDING"
        return grant

    def count_finish(claim, error=None):
        if claim is operation.disposition.claim:
            finalized.append(claim)
        return finish(claim, error)

    def repeat_finalize(original, disposition, claim, token, failure):
        finalize(original, disposition, claim, token, failure)
        settled = gateway._close_snapshot().d3_closes
        finalize(original, disposition, claim, token, failure)
        assert gateway._close_snapshot().d3_closes == settled

    monkeypatch.setattr(attempt, "adopted", adopted)
    monkeypatch.setattr(gateway, "_enter_d3_locked", probe)
    monkeypatch.setattr(gateway, "_finish_claim", count_finish)
    monkeypatch.setattr(gateway, "_finish_disposition", repeat_finalize)
    assert gateway.entry_status().error_code == "host_closed"
    disposition = operation.disposition
    assert disposition.domain_confirmed and disposition.publication_terminal
    assert disposition.d3.close.outcome == "RETURNED"
    assert finalized == [disposition.claim] and disposition.claim not in gateway._claims
    assert disposition.invocation is None
    assert calls == [(id(session), "close"), (id(session.player_tasks), "close"),
                     (id(session.runtime), "freeze_writes")]


@pytest.mark.parametrize("boundary", ["opening_prepare", "foreground", "d3"])
def test_d3_entry_recording_failure_precedes_effect(p42_gateway, close_session, monkeypatch, boundary):
    from anchor_desktop.product_gateway import _Stage

    gateway, session = p42_gateway, close_session
    calls = _count_d3_effects(session, monkeypatch)
    operation, attempt, _ = _submit_f2_result(gateway, monkeypatch, session)
    error = RuntimeError("entry evidence failed")
    effects = []
    assign = _Stage.__setattr__
    adopt = attempt.adopted

    class Package:
        @property
        def opening(self):
            effects.append("opening")
            return "opening"

    def adopted(target):
        if boundary == "d3":
            _d3_cutoff(gateway)
        return adopt(target)

    def fail_record(stage, name, value):
        disposition = operation.disposition
        if disposition is not None and name == "outcome" and value == "ENTERED_PENDING":
            target = disposition.d3.close if boundary == "d3" and disposition.d3 else (
                disposition.publication.get(boundary)
            )
            if stage is target:
                raise error
        assign(stage, name, value)

    monkeypatch.setattr(session, "package", Package())
    monkeypatch.setattr(attempt, "adopted", adopted)
    monkeypatch.setattr(_Stage, "__setattr__", fail_record)
    with pytest.raises(RuntimeError) as caught:
        gateway.entry_status()
    disposition = operation.disposition
    stage = disposition.d3.close if boundary == "d3" else disposition.publication[boundary]
    assert caught.value is disposition.claim.failure is error
    assert disposition.claim.traceback is not None
    assert stage.outcome not in {"ENTERED_PENDING", "RETURNED"} and not stage.invoked
    assert gateway._active is None and not calls
    assert effects == (["opening"] if boundary == "foreground" else [])
    gateway.entry_status()
    assert not calls and gateway._active is None
    assert disposition.invocation is None and disposition.claim not in gateway._claims


def test_d3_real_session_reject_racing_cutoff_cannot_get_grant(p42_gateway, close_session, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event

    gateway, session = p42_gateway, close_session
    calls = _count_d3_effects(session, monkeypatch)
    sampled, resume, rejecting, finish = (Event() for _ in range(4))

    class PausedFuture(Future):
        def result(self, timeout=None):
            sampled.set()
            assert resume.wait(5)
            return super().result(timeout)

    operation, attempt, _ = _submit_f2_result(gateway, monkeypatch, session, future=PausedFuture())
    reject = attempt.rejected

    def rejected(target):
        assert target is session
        rejecting.set()
        assert finish.wait(5)
        return reject(target)

    monkeypatch.setattr(attempt, "rejected", rejected)
    with ThreadPoolExecutor(max_workers=1) as pool:
        incumbent = pool.submit(gateway.entry_status)
        try:
            assert sampled.wait(5)
            replacement, _, replacement_future = _submit_f2_result(gateway, monkeypatch, object())
            resume.set()
            assert rejecting.wait(5)
            collision = _d3_cutoff(gateway)
            assert operation.disposition.decision == "REJECT"
            assert operation.disposition.d3 is None and not calls
        finally:
            resume.set()
            finish.set()
        assert incumbent.result(timeout=5).error_code == "host_closed"
    with pytest.raises(BlockingIOError) as repeated:
        gateway.close()
    assert repeated.value is collision and not calls
    assert operation.disposition.domain_confirmed and operation.disposition.d3 is None
    assert replacement.disposition is None and gateway._entry is replacement_future
    assert "result_rejected" in facts(attempt) and "result_adopted" not in facts(attempt)


@pytest.fixture
def p47_warmup(monkeypatch):
    from anchor_desktop import model_warmup
    from cognitive_world.player.input_understanding import OllamaPlayerInputUnderstandingProvider

    class ControlledThread:
        def __init__(self, *, target, args, name, daemon):
            self.target, self.args = target, args
            self.alive = False

        def start(self):
            self.alive = True

        def run(self):
            try:
                self.target(*self.args)
            finally:
                self.alive = False

        def is_alive(self):
            return self.alive

    monkeypatch.setattr(model_warmup, "_JOBS", {})
    monkeypatch.setattr(model_warmup, "Thread", ControlledThread)
    provider = OllamaPlayerInputUnderstandingProvider("http://127.0.0.1:11434/v1", "p47", 1)
    return model_warmup, provider


def test_p47_same_view_retry_keeps_old_job_while_callback_is_unsettled(p47_warmup, monkeypatch):
    from threading import Event, Thread

    module, provider = p47_warmup
    entered, release = Event(), Event()
    view = module.LocalModelWarmup()
    failure = ConnectionError("first Warmup")
    monkeypatch.setattr(module, "_post_loopback_json", lambda *a, **k: (_ for _ in ()).throw(failure))
    view.start(provider)
    old = view._job

    def callback(_):
        entered.set()
        assert release.wait(5)

    old.add_done_callback(callback)
    driver = Thread(target=old.warmup_worker.run)
    driver.start()
    try:
        assert entered.wait(5)
        view.start(provider, retry=True)
        new = view._job
        observed = view.lifecycle_evidence()
        assert not observed.detaches and [job.future_id for job in observed.jobs] == [id(new)]
        first, second = observed.history.admissions
        assert first.future_id == id(old) and second.future_id == id(new)
        assert first.admission_id != second.admission_id and first.key == second.key
        assert first.initiating_view == second.initiating_view == view.view_id
        assert first.job.future_outcome == "failed" and first.job.body_exit == "PENDING"
        assert first.settlements == (("result", "ENTERED", None),)
        assert first.callback_registration == "NO_WARMUP_REGISTRATION"
        assert first.callback_settlement == first.job.thread_termination == "UNKNOWN"
        assert first.provider_id == id(provider) and first.provider_ownership == "UNKNOWN"
        assert second.future_id == id(module._JOBS[first.key])
    finally:
        release.set()
        driver.join(5)
    assert not driver.is_alive()
    first = view.lifecycle_evidence().history.admissions[0]
    assert first.settlements == (("result", "RETURNED", None),)
    assert first.job.body_exit == first.job.thread_termination == "SUCCEEDED"
    assert first.callback_settlement == first.provider_termination == first.responsibility_release == "UNKNOWN"


def test_p47_concurrent_same_key_retry_admits_one_replacement(p47_warmup, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    module, provider = p47_warmup
    original = module.LocalModelWarmup()
    left, right = module.LocalModelWarmup(), module.LocalModelWarmup()
    original.start(provider)
    old = original._job
    old.set_result(module.ModelWarmupStatus("failed"))
    racing = Barrier(2)
    read = old.done

    def sample_old():
        assert not module._LOCK.owned()
        racing.wait(timeout=5)
        return read()

    with monkeypatch.context() as patch:
        patch.setattr(old, "done", sample_old)
        with ThreadPoolExecutor(max_workers=2) as pool:
            retries = [pool.submit(view.start, provider, retry=True) for view in (left, right)]
            for retry in retries:
                retry.result(timeout=6)
    assert left._job is right._job and left._job is not old
    assert original._job is old and original.status().state == "warming"
    right.start(provider)
    history = right.lifecycle_evidence().history
    assert [entry.future_id for entry in history.admissions] == [id(old), id(left._job)]
    assert history.admissions[1].initiating_view in {left.view_id, right.view_id}


@pytest.mark.parametrize("site", ["reservation", "allocation", "before_publication", "after_publication",
                                 "thread_construction", "thread_start", "view_binding"])
def test_p47_admission_failure_retains_only_observed_identities(p47_warmup, monkeypatch, site):
    module, provider = p47_warmup
    view = module.LocalModelWarmup()
    error = RuntimeError(site)

    def fail(*args, **kwargs):
        raise error

    if site == "reservation":
        monkeypatch.setattr(module, "_reserve_admission", fail)
        monkeypatch.setattr(module, "Future", lambda: pytest.fail("allocation entered after failed reservation"))
    elif site == "allocation":
        monkeypatch.setattr(module, "Future", fail)
    elif site in {"before_publication", "after_publication"}:
        class FaultySlots(dict):
            def __setitem__(self, key, job):
                if site == "after_publication":
                    super().__setitem__(key, job)
                raise error

        monkeypatch.setattr(module, "_JOBS", FaultySlots())
    elif site == "thread_construction":
        monkeypatch.setattr(module, "Thread", fail)
    elif site == "thread_start":
        monkeypatch.setattr(module.Thread, "start", fail)
    else:
        monkeypatch.setattr(view, "_publish_binding", fail)

    with pytest.raises(RuntimeError) as caught:
        view.start(provider)
    assert caught.value is error
    history = view.lifecycle_evidence().history
    if site == "reservation":
        assert not history.admissions and not module._JOBS and view._job is None
        return
    item, = history.admissions
    record, = module._ADMISSIONS
    assert record.primary[1] is error and record.primary[2] is not None
    assert item.primary[1:] == (id(error), id(record.primary[2]))
    assert item.future_id == (id(record.future) if record.future is not None else None)
    assert item.thread_id == (id(record.thread) if record.thread is not None else None)
    if site == "allocation":
        assert item.allocation == "RAISED_UNKNOWN" and item.future_id is item.thread_id is None
    elif site.endswith("publication"):
        assert item.slot_publication == "RAISED_UNKNOWN" and item.thread_construction == "NOT_ENTERED"
        assert item.thread_id is None
    elif site == "thread_construction":
        assert item.thread_construction == "RAISED_UNKNOWN" and item.thread_start == "NOT_ENTERED"
        assert item.thread_id is None
    elif site == "thread_start":
        assert item.thread_start == item.job.worker_entry == item.job.body_exit == "UNKNOWN"
    else:
        assert item.view_binding == "RAISED_UNKNOWN" and item.thread_start == "SUCCEEDED"
    if site in {"after_publication", "thread_construction", "thread_start", "view_binding"}:
        assert module._JOBS[item.key] is record.future


def test_p47_retains_start_failure_through_recording_and_settlement_failures(p47_warmup, monkeypatch):
    module, provider = p47_warmup
    view = module.LocalModelWarmup()
    primary = RuntimeError("ambiguous start")
    secondary = RuntimeError("failure recording")
    monkeypatch.setattr(module, "_post_loopback_json", lambda *a, **k:
                        b'{"choices":[{"message":{"content":"OK"},"finish_reason":"stop"}]}')

    def start(worker):
        worker.run()
        raise primary

    def fail_recording(*args):
        raise secondary

    monkeypatch.setattr(module.Thread, "start", start)
    monkeypatch.setattr(module, "_record_job_failure", fail_recording)
    with pytest.raises(RuntimeError) as caught:
        view.start(provider)
    assert caught.value is primary
    record, = module._ADMISSIONS
    assert record.primary[1] is primary and record.primary[2] is not None
    assert record.secondary[0][1] is secondary and record.secondary[0][2] is not None
    item, = view.lifecycle_evidence().history.admissions
    assert item.thread_start == "UNKNOWN" and item.job.worker_entry == "ENTERED"
    assert item.job.body_exit == "SUCCEEDED" and item.job.future_outcome == "ready"
    assert [call[:2] for call in item.settlements] == [
        ("result", "RETURNED"), ("startup_exception", "RAISED_UNKNOWN")
    ]
    assert [boundary for boundary, *_ in item.secondary] == ["job_failure_recording", "future_settlement"]


def test_p47_start_failure_callback_observes_without_live_sampling(p47_warmup, monkeypatch):
    module, provider = p47_warmup
    view = module.LocalModelWarmup()
    seen = []
    error = RuntimeError("start failed")

    class CallbackSlots(dict):
        def __setitem__(self, key, job):
            super().__setitem__(key, job)
            job.add_done_callback(lambda _: seen.append(view.lifecycle_evidence()))

    def start(worker):
        raise error

    monkeypatch.setattr(module, "_JOBS", CallbackSlots())
    monkeypatch.setattr(module.Thread, "start", start)
    with monkeypatch.context() as patch:
        patch.setattr(module, "_sample_job", lambda *a: pytest.fail("sampled under the Warmup owner lock"))
        with pytest.raises(RuntimeError) as caught:
            view.start(provider)
    assert caught.value is error
    observed, = seen
    item, = observed.history.admissions
    assert observed.view_validity == observed.history.coverage == item.validity == "UNKNOWN"
    assert item.job.future_state == item.job.thread_termination == "UNKNOWN"
    assert item.settlements == (("startup_exception", "ENTERED", None),)
    assert view.lifecycle_evidence().history.admissions[0].settlements == (
        ("startup_exception", "RETURNED", None),
    )


@pytest.mark.parametrize("partial_write", [False, True], ids=["pre-write", "partial-write"])
def test_p47_startup_remediation_retains_failed_settlement_entry(p47_warmup, monkeypatch, partial_write):
    module, provider = p47_warmup
    view = module.LocalModelWarmup()
    primary = RuntimeError("start failed")
    secondary = RuntimeError("settlement entry recording failed")
    publications, start_tracebacks, recording_tracebacks, settlements = [], [], [], []
    publish = module._publish_settlement_entry

    def start(_worker):
        try:
            raise primary
        except RuntimeError as error:
            start_tracebacks.append(error.__traceback__)
            raise

    def fail_publication(admission, call):
        publications.append((admission, call, admission.primary[2]))
        if partial_write:
            publish(admission, call)
        try:
            raise secondary
        except RuntimeError as error:
            recording_tracebacks.append(error.__traceback__)
            raise

    def settlement(*args):
        settlements.append(args)
        pytest.fail("Future settlement entered after failed entry publication")

    monkeypatch.setattr(module.Thread, "start", start)
    monkeypatch.setattr(module, "_publish_settlement_entry", fail_publication)
    monkeypatch.setattr(module.Future, "set_result", settlement)
    monkeypatch.setattr(module.Future, "set_exception", settlement)

    with pytest.raises(RuntimeError) as caught:
        view.start(provider)
    assert caught.value is primary
    record, = module._ADMISSIONS
    admission, call, first_primary = publications[0]
    assert len(publications) == 1 and admission is record
    assert record.future is module._JOBS[record.key] and view._job is None
    assert record.primary[1] is primary and record.primary[2] is first_primary
    assert first_primary.tb_next is start_tracebacks[0]
    boundary, error, traceback = record.secondary[0]
    assert len(record.secondary) == 1 and boundary == "settlement_entry_recording"
    assert error is secondary and traceback is call.publication_failure[1]
    assert traceback.tb_next is recording_tracebacks[0]
    assert record.failed_settlement_publications == [call]
    assert record.settlements == ([call] if partial_write else [])
    assert not settlements and not record.future.done()

    item, = view.lifecycle_evidence().history.admissions
    assert item.future_id == id(record.future)
    assert item.settlements == (("startup_exception", "NOT_ENTERED", None),)
    assert item.settlement_publications == (
        ("startup_exception", "RAISED_UNKNOWN", partial_write, id(secondary), id(traceback)),
    )
    assert item.job.future_state == "PENDING" and item.view_binding == "NOT_ENTERED"


def test_p47_startup_remediation_reports_unknown_until_worker_marker(p47_warmup, monkeypatch):
    from threading import Event, Thread

    module, provider = p47_warmup
    view = module.LocalModelWarmup()
    launch_failure = RuntimeError("start raised after launch")
    publish_worker = Event()
    workers, observations, body_calls = [], [], []

    class StartThenRaise(Thread):
        def __init__(self, *, target, args, name, daemon):
            def run():
                if publish_worker.wait(5):
                    target(*args)

            super().__init__(target=run, name=name, daemon=daemon)
            workers.append(self)

        def start(self):
            super().start()
            raise launch_failure

    def settlement_callback(_future):
        observations.append(view.lifecycle_evidence())
        publish_worker.set()

    class CallbackSlots(dict):
        def __setitem__(self, key, job):
            super().__setitem__(key, job)
            job.add_done_callback(settlement_callback)

    monkeypatch.setattr(module, "_JOBS", CallbackSlots())
    monkeypatch.setattr(module, "Thread", StartThenRaise)
    monkeypatch.setattr(module, "_infer", lambda factory, future: body_calls.append(future))
    try:
        with monkeypatch.context() as patch:
            patch.setattr(module, "_sample_job", lambda *a: pytest.fail("sampled under the Warmup owner lock"))
            with pytest.raises(RuntimeError) as caught:
                view.start(provider)
        assert caught.value is launch_failure
        observed, = observations
        item, = observed.history.admissions
        worker, = workers
        record, = module._ADMISSIONS
        assert worker.ident is not None and item.thread_id == id(worker)
        assert item.future_id == id(record.future) and record.thread is worker
        assert item.thread_start == item.job.worker_entry == item.job.body_exit == "UNKNOWN"
        assert observed.history.coverage == item.job.future_state == item.job.thread_termination == "UNKNOWN"
        assert item.settlements == (("startup_exception", "ENTERED", None),)
    finally:
        publish_worker.set()
        for worker in workers:
            if worker.ident is not None:
                worker.join(timeout=5)

    assert not worker.is_alive()
    assert body_calls == [record.future]
    later, = view.lifecycle_evidence().history.admissions
    assert later.future_id == item.future_id and later.thread_id == item.thread_id
    assert later.thread_start == "UNKNOWN" and later.job.worker_entry == "ENTERED"
    assert later.job.body_exit == later.job.thread_termination == "SUCCEEDED"
    assert later.job.future_outcome == "FAILED" and record.future.exception() is launch_failure
    assert later.settlements == (("startup_exception", "RETURNED", None),)


@pytest.mark.parametrize("change", ["membership", "worker"])
def test_p47_history_revalidates_after_unlocked_sampling(p47_warmup, monkeypatch, change):
    module, provider = p47_warmup
    origin, observer = module.LocalModelWarmup(), module.LocalModelWarmup()
    origin.start(provider)
    job = origin._job
    sample = module._sample_job
    intervened = False
    monkeypatch.setattr(module, "_post_loopback_json", lambda *a, **k:
                        b'{"choices":[{"message":{"content":"OK"},"finish_reason":"stop"}]}')

    def interleave(*args):
        nonlocal intervened
        assert not module._LOCK.owned()
        if not intervened:
            intervened = True
            if change == "membership":
                second = type(provider)(provider.base_url, "p47-second", provider.timeout_seconds)
                module.LocalModelWarmup().start(second)
            else:
                job.warmup_worker.run()
        return sample(*args)

    monkeypatch.setattr(module, "_sample_job", interleave)
    stale = observer.lifecycle_evidence().history
    assert stale.coverage == "STALE"
    if change == "worker":
        item, = stale.admissions
        assert item.validity == "STALE" and item.job.future_state == "UNKNOWN"
    fresh = observer.lifecycle_evidence().history
    assert fresh.coverage == "VALID"
    assert len(fresh.admissions) == (2 if change == "membership" else 1)


def test_p47_unregistered_slot_or_view_reports_unknown_coverage(p47_warmup):
    module, provider = p47_warmup
    view, observer = module.LocalModelWarmup(), module.LocalModelWarmup()
    key = ("ollama", provider.base_url, provider.model)
    legacy = Future()
    module._JOBS[key] = legacy
    view.start(provider)
    for surface in (view, observer):
        snapshot = surface.lifecycle_evidence().history
        assert snapshot.coverage == "UNKNOWN" and snapshot.unregistered_future_ids == (id(legacy),)
        assert not snapshot.admissions
    module._JOBS.pop(key)
    snapshot = view.lifecycle_evidence().history
    assert snapshot.coverage == "UNKNOWN" and snapshot.unregistered_future_ids == (id(legacy),)
    assert observer.lifecycle_evidence().history.coverage == "VALID"


def test_p43_warmup_future_completion_precedes_body_exit(monkeypatch):
    from threading import Event
    from anchor_desktop import model_warmup
    from cognitive_world.player.input_understanding import OllamaPlayerInputUnderstandingProvider

    enter, finish, callback_enter, callback_leave, body_exit = (Event() for _ in range(5))
    monkeypatch.setattr(model_warmup, "_JOBS", {})
    run = model_warmup._run_job

    def post(*args, **kwargs):
        enter.set()
        assert finish.wait(5)
        return b'{"choices":[{"message":{"content":"OK"},"finish_reason":"stop"}]}'

    def body(*args):
        try:
            run(*args)
        finally:
            body_exit.set()

    def completed(_):
        callback_enter.set()
        callback_leave.wait(5)

    monkeypatch.setattr(model_warmup, "_post_loopback_json", post)
    monkeypatch.setattr(model_warmup, "_run_job", body)
    view = model_warmup.LocalModelWarmup()
    provider = OllamaPlayerInputUnderstandingProvider("http://127.0.0.1:11434/v1", "p43", 1)
    try:
        view.start(provider)
        assert enter.wait(5)
        job = view._job
        job.add_done_callback(completed)
        view.detach()
        finish.set()
        assert callback_enter.wait(5)
        before = view.lifecycle_evidence()
        pending, = before.jobs
        assert pending.future_id == id(job) and pending.future_state == "SUCCEEDED"
        assert pending.body_exit == "PENDING" and pending.thread_termination == "UNKNOWN"
        assert view.lifecycle_evidence() == before and not job.cancelled()
        callback_leave.set()
        assert body_exit.wait(5)
        after, = view.lifecycle_evidence().jobs
        assert after.body_exit == "SUCCEEDED"
        assert after.provider_termination == after.responsibility_release == "UNKNOWN"
    finally:
        finish.set()
        callback_leave.set()


def test_p43_exact_thread_termination_does_not_settle_provider(monkeypatch):
    from anchor_desktop import model_warmup
    from cognitive_world.player.input_understanding import OllamaPlayerInputUnderstandingProvider

    class ControlledThread:
        def __init__(self, *, target, args, name, daemon):
            self.target, self.args = target, args
            self.alive = False

        def start(self):
            self.alive = True

        def is_alive(self):
            return self.alive

    failure = ConnectionError("controlled worker failure")

    def post(*args, **kwargs):
        raise failure

    monkeypatch.setattr(model_warmup, "_JOBS", {})
    monkeypatch.setattr(model_warmup, "Thread", ControlledThread)
    monkeypatch.setattr(model_warmup, "_post_loopback_json", post)
    provider = OllamaPlayerInputUnderstandingProvider("http://127.0.0.1:11434/v1", "termination", 1)
    view = model_warmup.LocalModelWarmup()
    view.start(provider)
    job = view._job
    worker = job.warmup_worker
    view.detach()
    worker.target(*worker.args)
    before, = view.lifecycle_evidence().jobs
    assert before.body_exit == "SUCCEEDED" and before.thread_termination == "UNKNOWN"
    assert before.failure_ids == (id(failure),)
    worker.alive = False
    after, = view.lifecycle_evidence().jobs
    assert after.future_id == id(job) and after.thread_termination == "SUCCEEDED"
    assert after.provider_termination == after.responsibility_release == "UNKNOWN"
    assert not job.cancelled() and view.lifecycle_evidence().jobs == (after,)


@pytest.mark.parametrize("closing", [False, True])
def test_p46a_partial_claim_installation_retires_without_effect(p42_gateway, closing):
    gateway = p42_gateway
    failure = RuntimeError("active index publication")

    class InterruptedIndex(list):
        def append(self, claim):
            super().append(claim)
            raise failure

    gateway._claims = InterruptedIndex()
    invoked = []
    with pytest.raises(RuntimeError) as caught:
        if closing:
            gateway.close()
        else:
            with gateway._operation("test", (), (), ("effect",)) as claim:
                gateway._run_stage(claim, "effect", lambda: invoked.append(True))
    assert caught.value is failure
    claim, = gateway._operation_history
    assert claim.failure is failure and claim.traceback is not None
    assert not claim.installed and not gateway._claims and not invoked
    assert all(not stage.invoked for stage in claim.stages.values())
    if closing:
        assert gateway._closed
        with pytest.raises(RuntimeError) as repeated:
            gateway.close()
        assert repeated.value is failure


def test_p46a_discovers_coordinator_without_session_and_missing_resource(p42_gateway):
    from cognitive_world.runtime.creation_custody import creation_construction

    gateway = p42_gateway
    attempt = CreationAttempt("gateway", ("new",))
    gateway._creation_attempts[attempt.attempt_id] = attempt
    snapshot = object()

    class Coordinator:
        def lifecycle_evidence(self):
            assert not gateway._lock._is_owned()
            return snapshot

    tasks = Coordinator()
    failure = RuntimeError("session allocation failed")
    with pytest.raises(RuntimeError) as caught, attempt.execution():
        with creation_construction("task_coordinator"):
            attempt.retain("task_coordinator", tasks)
            attempt.resource_effect("task_coordinator", "initialized")
        with creation_construction("session"):
            raise failure
    assert caught.value is failure
    evidence = gateway.lifecycle_evidence()
    assert not evidence.sessions
    records = {item[1]: item for item in evidence.retained_resources}
    assert records["task_coordinator"] == (
        attempt.attempt_id, "task_coordinator", id(tasks), "RETURNED",
        None, ("acquired", "initialized"), snapshot,
    )
    assert records["session"] == (
        attempt.attempt_id, "session", None, "RAISED_UNKNOWN", id(failure), (), None,
    )


def test_p46a_construction_retains_identity_when_effect_publication_is_missing(p42_gateway):
    gateway = p42_gateway
    attempt = CreationAttempt("gateway", ("new",))
    partially_initialized = object()
    attempt._resources["session"] = partially_initialized
    gateway._creation_attempts[attempt.attempt_id] = attempt

    record, = gateway.lifecycle_evidence().retained_resources
    assert record == (
        attempt.attempt_id, "session", id(partially_initialized), "UNKNOWN", None, (), None,
    )


def test_p46a_host_cleanup_failure_keeps_original_construction_error(creation_host_inputs, monkeypatch):
    from anchor_desktop import host

    package, trust = creation_host_inputs
    attempt = CreationAttempt("gateway", ("new_world", package.world_id))
    primary = RuntimeError("session initialization")
    secondary = RuntimeError("coordinator shutdown")
    captured = []

    def fail_session(session, *args, **kwargs):
        captured.append(dict(attempt.resources)["task_coordinator"])
        raise primary

    def fail_shutdown(tasks):
        raise secondary

    monkeypatch.setattr(host.NewWorldSession, "__init__", fail_session)
    with monkeypatch.context() as cleanup:
        cleanup.setattr(host.PlayerInputTaskCoordinator, "close", fail_shutdown)
        with pytest.raises(RuntimeError) as caught, attempt.execution():
            host.start_new_world(package, trust=trust)
    try:
        assert caught.value is primary
        assert [entry.error for entry in attempt.failures] == [primary, secondary]
        assert all(entry.traceback is not None for entry in attempt.failures)
        states = {role: state for role, _, state, _ in attempt.construction_evidence}
        assert states["session"] == "RAISED_UNKNOWN"
        assert states["task_coordinator"] == "RETURNED"
        runtime_effects = dict((role, effects) for role, _, effects in attempt.resource_evidence)["runtime"]
        assert not any(fact == "disposal_attempted" for fact, _ in runtime_effects)
    finally:
        for tasks in captured:
            tasks.close()


@pytest.mark.parametrize("allocate", [False, True], ids=["factory-return", "allocated"])
def test_p46a_resource_identity_survives_role_publication_failure(
    p42_gateway, monkeypatch, allocate,
):
    from cognitive_world.runtime.creation_custody import (
        acquire_creation_resource, construct_creation_resource,
    )

    attempt = CreationAttempt("gateway", ("new",))
    p42_gateway._creation_attempts[attempt.attempt_id] = attempt
    failure = RuntimeError("role publication failed before the role write")
    obtained = []
    initialized = []

    class Resource:
        def __init__(self):
            initialized.append(self)

    def factory():
        return Resource()

    def fail_publication(role, resource):
        obtained.append(resource)
        assert role == "session" and not attempt.resources
        pending, = attempt.construction_evidence
        assert pending == ("session", resource, "ENTERED_PENDING", None)
        raise failure

    monkeypatch.setattr(attempt, "retain", fail_publication)
    with pytest.raises(RuntimeError) as caught, attempt.execution():
        if allocate:
            construct_creation_resource("session", Resource)
        else:
            acquire_creation_resource("session", factory)
    exact, = obtained
    assert caught.value is failure
    assert initialized == ([] if allocate else [exact])
    assert not attempt.resources and not attempt.resource_evidence
    evidence, = attempt.construction_evidence
    assert evidence[:3] == ("session", exact, "RAISED_UNKNOWN")
    assert evidence[3].error is failure and evidence[3].traceback is not None
    snapshot = p42_gateway.lifecycle_evidence()
    observed, = snapshot.retained_resources
    assert observed == (
        attempt.attempt_id, "session", id(exact), "RAISED_UNKNOWN", id(failure), (), None,
    )
    assert snapshot.construction_stages == ((
        attempt.attempt_id, "session", id(exact),
        "RETURNED" if allocate else "UNKNOWN",
        "NOT_ENTERED" if allocate else "RETURNED",
        "NOT_ENTERED" if allocate else "UNKNOWN",
        "RAISED_UNKNOWN",
    ),)


@pytest.mark.parametrize("closing", [False, True], ids=["ordinary", "close"])
def test_p46a_claim_preserves_primary_when_retirement_also_fails(p42_gateway, closing):
    gateway = p42_gateway
    primary = RuntimeError("installation append failed")
    secondary = RuntimeError("retirement remove failed")
    primary_tracebacks = []
    effects = []

    class InterruptedIndex(list):
        def append(self, claim):
            super().append(claim)
            if len(self) == 1:
                raise primary

        def remove(self, claim):
            if claim.failure is primary:
                primary_tracebacks.append(primary.__traceback__)
                raise secondary
            super().remove(claim)

    gateway._claims = InterruptedIndex()
    with pytest.raises(RuntimeError) as caught:
        if closing:
            gateway.close()
        else:
            with gateway._operation("test", (), ("lifecycle",), ("effect",)) as claim:
                gateway._run_stage(claim, "effect", lambda: effects.append(True))
    claim, = gateway._operation_history
    assert caught.value is primary is claim.failure
    assert claim.traceback is primary_tracebacks[0]
    assert claim.installation_cleanup_failure[0] is secondary
    assert claim.installation_cleanup_failure[1] is not None
    assert claim in gateway._claims
    assert not claim.installed and claim.state == "FAILED"
    assert all(stage.state == "NOT_ENTERED" for stage in claim.stages.values())
    assert not effects
    observed, = gateway.lifecycle_evidence().operations
    assert observed.installation_cleanup_failure_id == id(secondary)
    if closing:
        assert gateway._closed
        with pytest.raises(RuntimeError) as repeated:
            gateway.close()
        assert repeated.value is primary
    else:
        with gateway._operation("next", (), ("lifecycle",), ("effect",)) as next_claim:
            gateway._run_stage(next_claim, "effect", lambda: effects.append(True))
        assert effects == [True]


@pytest.mark.parametrize("site", ["none", "initializer", "after-return"])
def test_p46a_construction_stages_preserve_initializer_outcome(p42_gateway, monkeypatch, site):
    from cognitive_world.runtime.creation_custody import construct_creation_resource

    attempt = CreationAttempt("gateway", ("new",))
    p42_gateway._creation_attempts[attempt.attempt_id] = attempt
    error = RuntimeError(site)

    class Resource:
        def __init__(self):
            assert attempt.construction_stages == (
                ("session", self, "RETURNED", "NOT_ENTERED", "ENTERED_PENDING", "RETURNED"),
            )
            if site == "initializer":
                raise error

    if site == "after-return":
        def record_failure(*args):
            raise error
        monkeypatch.setattr(attempt, "resource_effect", record_failure)
    if site == "none":
        with attempt.execution():
            assert construct_creation_resource("session", Resource) is dict(attempt.resources)["session"]
    else:
        with pytest.raises(RuntimeError) as caught, attempt.execution():
            construct_creation_resource("session", Resource)
        assert caught.value is error
        assert attempt.failures[0].error is error
        assert attempt.failures[0].traceback is not None

    exact = dict(attempt.resources)["session"]
    state = "RAISED_UNKNOWN" if site == "initializer" else "RETURNED"
    assert p42_gateway.lifecycle_evidence().construction_stages == ((
        attempt.attempt_id, "session", id(exact), "RETURNED", "NOT_ENTERED", state, "RETURNED",
    ),)


def test_p46a_initializer_error_survives_stage_recording_failure(p42_gateway, monkeypatch):
    from cognitive_world.runtime import creation_custody as custody

    attempt = CreationAttempt("gateway", ("new",))
    p42_gateway._creation_attempts[attempt.attempt_id] = attempt
    primary = RuntimeError("initializer")
    secondary = RuntimeError("stage recording")
    calls = []
    first_tracebacks = []

    class Resource:
        def __init__(self):
            calls.append(self)
            raise primary

    original = custody._record_construction_stage

    def record_stage(role, stage, state, resource=None):
        if stage == "initialization" and state == "RAISED_UNKNOWN":
            evidence, = attempt.construction_evidence
            assert evidence[3].error is primary
            first_tracebacks.append(primary.__traceback__)
            assert evidence[3].traceback is first_tracebacks[0]
            raise secondary
        return original(role, stage, state, resource)

    monkeypatch.setattr(custody, "_record_construction_stage", record_stage)
    with pytest.raises(RuntimeError) as caught, attempt.execution():
        custody.construct_creation_resource("session", Resource)
    exact, = calls
    assert caught.value is primary
    assert dict(attempt.resources)["session"] is exact
    evidence, = attempt.construction_evidence
    assert evidence[:3] == ("session", exact, "RAISED_UNKNOWN")
    assert evidence[3].traceback is first_tracebacks[0]
    assert attempt.construction_stages == (
        ("session", exact, "RETURNED", "NOT_ENTERED", "RAISED_UNKNOWN", "RETURNED"),
    )
    failure, = attempt.construction_publication_failures
    assert failure[:3] == ("session", exact, None)
    recorded, = failure[3]
    assert recorded.error is secondary and recorded.traceback is not None
    assert all(fact != "initialized" for _, _, events in attempt.resource_evidence for fact, _ in events)
    for _ in range(2):
        snapshot = p42_gateway.lifecycle_evidence()
        assert snapshot.construction_publication_failures == (
            (attempt.attempt_id, "session", id(exact), None, (id(secondary),)),
        )
        assert snapshot.retained_resources[0][-1] is None
    assert calls == [exact]


@pytest.mark.parametrize("role", ["task_coordinator", "session"])
def test_p46a_discovers_real_initialized_child_without_initialized_event(
    p42_gateway, close_session, monkeypatch, role,
):
    from anchor_desktop.host import NewWorldSession
    from cognitive_world.player.async_coordinator import PlayerInputTaskCoordinator
    from cognitive_world.runtime.creation_custody import construct_creation_resource

    gateway = p42_gateway
    attempt = CreationAttempt("gateway", ("new",))
    gateway._creation_attempts[attempt.attempt_id] = attempt
    publication = RuntimeError("legacy initialized event publication")
    calls = []
    original = attempt.resource_effect

    def fail_event(resource_role, fact, detail=None):
        if resource_role == role and fact == "initialized":
            calls.append(resource_role)
            raise publication
        return original(resource_role, fact, detail)

    cls = PlayerInputTaskCoordinator if role == "task_coordinator" else NewWorldSession
    args = (close_session.player_service,) if role == "task_coordinator" else (
        close_session.package, close_session.runtime, close_session.cognition,
        close_session.memory_store, close_session.agent_contexts, close_session.player_service,
        close_session.player_tasks, close_session.output,
    )

    monkeypatch.setattr(attempt, "resource_effect", fail_event)
    try:
        with pytest.raises(RuntimeError) as caught, attempt.execution():
            construct_creation_resource(role, cls, *args)
        assert caught.value is publication
        exact = dict(attempt.resources)[role]
        point = "lifecycle_evidence" if role == "task_coordinator" else "_close_snapshot"
        read = getattr(exact, point)
        sampled = []

        def observe():
            assert not gateway._lock._is_owned() and not attempt._lock._is_owned()
            sampled.append(exact)
            return read()

        def deny_effect():
            pytest.fail("discovery invoked a lifecycle effect")

        with monkeypatch.context() as observer:
            observer.setattr(exact, point, observe)
            observer.setattr(exact, "close", deny_effect)
            for _ in range(2):
                snapshot = gateway.lifecycle_evidence()
                child = next(item for item in snapshot.retained_resources if item[1] == role)
                assert child[:6] == (
                    attempt.attempt_id, role, id(exact), "RAISED_UNKNOWN", id(publication), ("acquired",),
                )
                if role == "task_coordinator":
                    assert child[-1].identity == id(exact)
                    assert child[-1].result_delivery_scope == "OPEN"
                else:
                    assert child[-1] == ("NOT_STARTED", "NOT_ENTERED", "NOT_ENTERED", None)
                assert snapshot.construction_publication_failures == (
                    (attempt.attempt_id, role, id(exact), id(publication), ()),
                )
        assert sampled == [exact, exact] and calls == [role]
        failure, = attempt.construction_publication_failures
        assert failure[2].error is publication and failure[2].traceback is not None
    finally:
        if role == "task_coordinator":
            tasks = dict(attempt.resources).get(role)
            if tasks is not None:
                tasks.close()
        close_session.close()


@pytest.mark.parametrize("restore", [False, True], ids=["new", "restore"])
@pytest.mark.parametrize("cleanup_fault", [None, "entry", "effect", "return"])
def test_p46a_host_propagates_primary_through_persistent_recording_failure(
    creation_host_inputs, request, monkeypatch, restore, cleanup_fault,
):
    from anchor_desktop import host
    from cognitive_world.runtime import creation_custody as custody

    package, trust = creation_host_inputs
    if restore:
        _, _, manager, saved = request.getfixturevalue("cold_creation_inputs")
        build = host.resume_saved_world
        kwargs = dict(manager=manager, save_id=saved.save_id, timeline_id=saved.timeline_id)
    else:
        build = host.start_new_world
        kwargs = {}

    attempt = CreationAttempt("gateway", ("session construction", restore))
    primary = RuntimeError("original session initialization failure")
    cleanup_error = RuntimeError("coordinator cleanup effect")
    cleanup_evidence_error = RuntimeError("coordinator cleanup evidence")
    execution_note_error = RuntimeError("attempt completion note publication")
    recorder_errors = []
    caught_at_recording = []
    effects = []
    initialized = []
    first_traceback = []
    original_effect = attempt.resource_effect
    original_note = attempt.note

    def publish_note(fact, detail=None):
        original_note(fact, detail)
        if fact == "main_execution_finished":
            raise execution_note_error

    def broken_recorder(error):
        caught_at_recording.append(error)
        if not first_traceback:
            first_traceback.append(error.__traceback__)
            row = next(row for row in attempt.construction_evidence if row[0] == "session")
            assert row[3].error is primary and row[3].traceback is first_traceback[0]
        failure = RuntimeError("persistent failure recorder")
        recorder_errors.append(failure)
        raise failure

    def publish(role, fact, detail=None):
        blocked_fact = {"entry": "disposal_attempted", "effect": "disposal_failed",
                        "return": "disposal_unknown"}.get(cleanup_fault)
        if role == "task_coordinator" and fact == blocked_fact:
            raise cleanup_evidence_error
        return original_effect(role, fact, detail)

    with monkeypatch.context() as faults:
        def fail_init(session, *args, **kwargs):
            resources = dict(attempt.resources)
            tasks = resources["task_coordinator"]
            runtime = resources["runtime"]
            initialized.append((session, tasks, runtime, runtime.write_fence.restore_generation))
            assert resources["session"] is session
            close = tasks.close
            freeze = runtime.freeze_writes

            def close_once():
                effects.append("close")
                if cleanup_fault == "effect":
                    raise cleanup_error
                return close()

            def freeze_once():
                effects.append("freeze")
                return freeze()

            faults.setattr(tasks, "close", close_once)
            faults.setattr(runtime, "freeze_writes", freeze_once)
            raise primary

        faults.setattr(host.NewWorldSession, "__init__", fail_init)
        faults.setattr(custody, "record_creation_failure", broken_recorder)
        faults.setattr(host, "record_creation_failure", broken_recorder)
        faults.setattr(attempt, "resource_effect", publish)
        faults.setattr(attempt, "note", publish_note)
        with pytest.raises(RuntimeError) as caught, attempt.execution():
            build(package, trust=trust, **kwargs)

    session, tasks, runtime, generation = initialized[0]
    try:
        assert len(initialized) == 1 and caught.value is primary
        resources = dict(attempt.resources)
        assert resources["session"] is session and resources["task_coordinator"] is tasks
        assert resources["runtime"] is runtime
        assert attempt.owner_id == attempt.continuing_bearer == "gateway"
        row = next(row for row in attempt.construction_evidence if row[0] == "session")
        assert row[:3] == ("session", session, "RAISED_UNKNOWN")
        assert row[3].error is primary and row[3].traceback is first_traceback[0]
        assert attempt.failures[0].error is primary
        secondary = next(row[3] for row in attempt.construction_publication_failures if row[0] == "session")
        assert [(item.boundary, item.error) for item in secondary[:2]] == [
            ("construction.failure", recorder_errors[0]), ("host.failure", recorder_errors[1]),
        ]
        assert caught_at_recording[:2] == [primary, primary]
        assert all(item.traceback is not None for item in secondary)
        assert (secondary[-1].boundary, secondary[-1].error, secondary[-1].kind) == (
            "attempt.execution.finish", execution_note_error, "recording",
        )
        if cleanup_fault is None:
            assert effects == ["close", "freeze"] and len(secondary) == 3
            assert runtime.write_fence.restore_generation == generation + 1
        else:
            assert effects == ([] if cleanup_fault == "entry" else ["close"])
            assert runtime.write_fence.restore_generation == generation
            expected = {
                "entry": [("entry", cleanup_evidence_error, "recording")],
                "effect": [("effect", cleanup_error, "cleanup"),
                           ("record_failure", recorder_errors[-1], "recording"),
                           ("publish_failure", cleanup_evidence_error, "recording")],
                "return": [("publish_return", cleanup_evidence_error, "recording")],
            }[cleanup_fault]
            assert [(item.boundary, item.error, item.kind) for item in secondary[2:-1]] == [
                ("host.task_coordinator.close." + phase, error, kind)
                for phase, error, kind in expected
            ]
        assert [name for name, _ in attempt.execution_evidence].count("main_execution_finished") == 1
    finally:
        tasks.close()
        runtime.stop()


@pytest.mark.parametrize("failure_site", ["identity", "before", "after", "secondary"])
def test_p410_gateway_initializer_failure_isolated(p42_gateway, monkeypatch, failure_site):
    from threading import current_thread
    from cognitive_world.player import async_coordinator as module

    gateway = p42_gateway
    history = gateway._worker_history
    primary, secondary = RuntimeError("publish"), RuntimeError("record")
    calls = []

    def publish(record):
        if failure_site == "after":
            history._registrations.append(record)
        raise primary

    def fail_recording(record):
        raise secondary

    if failure_site == "identity":
        monkeypatch.setattr(module, "current_thread", lambda: None)
    if failure_site == "secondary":
        monkeypatch.setattr(history, "_record_failure", fail_recording)
    monkeypatch.setattr(history, "_publish", publish)
    monkeypatch.setattr(gateway, "_list_saves", lambda world: calls.append(current_thread()) or ())
    gateway.begin_save_listing("rain-harbor")
    assert gateway._listing[1].result(timeout=5) == ()
    thread, = calls
    record, = history._records()
    evidence = gateway.lifecycle_evidence()
    worker, = evidence.worker_snapshot.workers
    assert evidence.executor_termination == evidence.worker_snapshot.coverage == "UNKNOWN"
    assert worker.registration == worker.state == "UNKNOWN"
    assert record.failure[1] is not None and worker.failure_id == id(record.failure[0])
    if failure_site == "identity":
        assert record.thread is None and worker.thread_id is None
    else:
        assert record.thread is thread and worker.thread_id == id(thread)
        assert record.failure[0] is primary
    if failure_site == "secondary":
        assert record.recording_failure[0] is secondary and record.recording_failure[1] is not None
        assert worker.recording_failure_id == id(secondary)


def test_p410_gateway_worker_outlives_future_and_close(tmp_path, monkeypatch):
    from threading import Event, current_thread
    from time import monotonic
    from anchor_desktop.product_gateway import DesktopProductGateway

    gateway = DesktopProductGateway(saves_root=tmp_path, input_understanding_provider=object())
    entered, finish, callback_enter, callback_leave = (Event() for _ in range(4))
    calls, shutdowns = [], []
    shutdown = gateway._executor.shutdown

    def listing(world):
        calls.append(current_thread())
        entered.set()
        assert finish.wait(5)
        return ()

    def callback(done):
        callback_enter.set()
        assert callback_leave.wait(5)

    def counted_shutdown(**kwargs):
        shutdowns.append(kwargs)
        return shutdown(**kwargs)

    monkeypatch.setattr(gateway, "_list_saves", listing)
    monkeypatch.setattr(gateway._executor, "shutdown", counted_shutdown)
    try:
        gateway.begin_save_listing("rain-harbor")
        assert entered.wait(5)
        future = gateway._listing[1]
        future.add_done_callback(callback)
        queued = gateway._executor.submit(lambda: calls.append("unexpected"))
        finish.set()
        assert callback_enter.wait(5) and future.done()
        gateway.close()
        assert queued.cancelled() and shutdowns == [{"wait": False, "cancel_futures": True}]
        thread, = calls
        evidence = gateway.lifecycle_evidence()
        worker, = evidence.worker_snapshot.workers
        assert worker.thread_id == id(thread) and worker.state == "ALIVE"
        assert evidence.executor_termination == evidence.worker_snapshot.coverage == "UNKNOWN"
        callback_leave.set()
        deadline = monotonic() + 5
        while thread.is_alive() and monotonic() < deadline:
            pass
        assert not thread.is_alive()
        after = gateway.lifecycle_evidence()
        assert after.worker_snapshot.workers[0].state == "TERMINATED"
        assert after.executor_termination == after.worker_snapshot.coverage == "UNKNOWN"
        assert gateway.lifecycle_evidence() == after and len(shutdowns) == 1
    finally:
        finish.set()
        callback_leave.set()
        if not gateway._closed:
            gateway.close()


def test_p410_gateway_reentry_and_binding_drift(p42_gateway, monkeypatch):
    gateway = p42_gateway
    monkeypatch.setattr(gateway, "_list_saves", lambda world: ())
    gateway.begin_save_listing("rain-harbor")
    gateway._listing[1].result(timeout=5)
    record, = gateway._worker_history._records()
    pool = gateway._executor
    sampled = []
    alive = record.thread.is_alive

    def sample():
        sampled.append(gateway._lock.held_by_current_thread())
        return alive()

    monkeypatch.setattr(record.thread, "is_alive", sample)
    with gateway._lock:
        with gateway._lock:
            nested = gateway.lifecycle_evidence()
            assert nested.worker_snapshot.validity == "UNKNOWN"
            assert nested.worker_snapshot.workers[0].state == "UNKNOWN"
            assert nested.operations[0].stages[0].future[1] == "UNKNOWN"
    assert not sampled
    fresh = gateway.lifecycle_evidence().worker_snapshot
    assert fresh.executor_id == id(pool) and fresh.workers[0].state == "ALIVE"
    assert sampled == [False]
    with monkeypatch.context() as patch:
        patch.setattr(gateway, "_executor", object())
        mismatch = gateway.lifecycle_evidence().worker_snapshot
        assert mismatch.executor_id == id(pool) and mismatch.validity == "UNKNOWN"
        assert mismatch.workers[0].state == "UNKNOWN" and sampled == [False]

    def changed():
        gateway._executor = object()
        return False

    monkeypatch.setattr(record.thread, "is_alive", changed)
    try:
        stale = gateway.lifecycle_evidence().worker_snapshot
        assert stale.validity == "STALE" and stale.workers[0].state == "UNKNOWN"
        assert not record.terminated
    finally:
        gateway._executor = pool


def test_p410_gateway_empty_or_uncertain_submit_has_no_worker_proof(p42_gateway, monkeypatch):
    gateway = p42_gateway
    empty = gateway.lifecycle_evidence().worker_snapshot
    assert not empty.workers and empty.coverage == "UNKNOWN"
    failure = RuntimeError("uncertain start")

    def submit(work):
        raise failure

    monkeypatch.setattr(gateway._executor, "submit", submit)
    with pytest.raises(RuntimeError) as caught:
        gateway.begin_save_listing("rain-harbor")
    assert caught.value is failure
    evidence = gateway.lifecycle_evidence()
    assert evidence.operations[0].stages[0].outcome == "UNKNOWN"
    assert evidence.worker_snapshot == empty and evidence.executor_termination == "UNKNOWN"


def test_p410_gateway_registered_before_task_and_creation_callback(tmp_path, monkeypatch):
    from threading import Event
    from anchor_desktop.product_gateway import DesktopProductGateway
    from cognitive_world.player import async_coordinator as module

    registered, proceed = Event(), Event()
    register = module._WorkerHistory.register
    calls = []

    def pause_after_registration(history):
        register(history)
        registered.set()
        assert proceed.wait(5)

    monkeypatch.setattr(module._WorkerHistory, "register", pause_after_registration)
    gateway = DesktopProductGateway(saves_root=tmp_path, input_understanding_provider=object())
    monkeypatch.setattr(gateway, "_list_saves", lambda world: calls.append(world) or ())
    try:
        gateway.begin_save_listing("rain-harbor")
        assert registered.wait(5)
        evidence = gateway.lifecycle_evidence()
        worker, = evidence.worker_snapshot.workers
        assert worker.registration == "CONFIRMED" and worker.state == "ALIVE"
        assert evidence.operations[0].stages[0].callable_state == "NOT_ENTERED"
        assert not calls
        proceed.set()
        assert gateway._listing[1].result(timeout=5) == ()
        assert calls == ["rain-harbor"]

        done = Future()
        done.set_result(None)
        observations = []
        original = CreationAttempt.worker_exited

        def observe(attempt, future):
            observations.append(gateway.lifecycle_evidence())
            return original(attempt, future)

        monkeypatch.setattr(CreationAttempt, "worker_exited", observe)
        monkeypatch.setattr(gateway._executor, "submit", lambda work: done)
        gateway.begin_world("rain-harbor")
        observed, = observations
        assert observed.worker_snapshot.workers == (worker,)
        assert observed.executor_termination == observed.worker_snapshot.coverage == "UNKNOWN"
    finally:
        proceed.set()
        gateway.close()



def test_p412_warmup_detach_keeps_original_http_evidence(p47_warmup, monkeypatch):
    from threading import Event, Thread
    from cognitive_world.dialogue import ollama

    module, provider = p47_warmup
    entered, finish, exited = Event(), Event(), Event()
    effects = []

    class Connection:
        def __init__(self, *args, **kwargs):
            self.status = 200
            effects.append(("connection", self))

        def request(self, *args, **kwargs):
            effects.append(("request", self))

        def getresponse(self):
            return self

        def read(self, limit):
            entered.set()
            assert finish.wait(5)
            return b'{"choices":[{"message":{"content":"OK"},"finish_reason":"stop"}]}'

        def close(self):
            effects.append(("close", self))

    monkeypatch.setattr(ollama.http.client, "HTTPConnection", Connection)
    original, other = module.LocalModelWarmup(), module.LocalModelWarmup()
    original.start(provider)
    other.start(provider)
    job = original._job
    assert other._job is job

    def work():
        try:
            job.warmup_worker.run()
        finally:
            exited.set()

    Thread(target=work, daemon=True).start()
    try:
        assert entered.wait(5)
        before, = original.lifecycle_evidence().history.admissions
        assert dict(before.local_call.stages)["read"] == "ENTERED"
        original.detach()
        assert other._job is job
        finish.set()
        assert exited.wait(5)
        assert job.result().state == "ready"
        after, = other.lifecycle_evidence().history.admissions
        call = after.local_call
        assert call.late and call.origin == (after.admission_id, original.view_id, id(job))
        assert call.provider_id == id(provider)
        assert call.connection_id == call.response_id == id(effects[0][1])
        assert [name for name, _ in effects] == ["connection", "request", "close", "close"]
        assert dict(call.stages)["response_close"] == dict(call.stages)["connection_close"] == "RETURNED"
        assert call.provider_ownership == call.server_execution == call.provider_termination == "UNKNOWN"
        assert other.lifecycle_evidence().history.admissions == (after,)
    finally:
        finish.set()


def test_p412_warmup_retry_preserves_failed_attempt_and_first_traceback(p47_warmup, monkeypatch):
    from cognitive_world.dialogue import ollama

    module, provider = p47_warmup
    primary, secondary = TimeoutError("read"), OSError("response close")
    effects = []

    class Response:
        status = 200

        def read(self, limit):
            if len(effects) == 1:
                raise primary
            return b'{"choices":[{"message":{"content":"OK"},"finish_reason":"stop"}]}'

        def close(self):
            effects.append("response")
            if len(effects) == 2:
                raise secondary

    class Connection:
        def __init__(self, *args, **kwargs):
            effects.append("connection")

        def request(self, *args, **kwargs):
            pass

        def getresponse(self):
            return Response()

        def close(self):
            effects.append("connection_close")

    monkeypatch.setattr(ollama.http.client, "HTTPConnection", Connection)
    view = module.LocalModelWarmup()
    view.start(provider)
    first = view._job
    first.warmup_worker.run()
    assert first.result().error_code == "timeout"
    original = first.warmup_admission.local_call
    assert [error for _, error, _ in original.failures] == [primary, secondary]
    assert all(tb is not None for _, _, tb in original.failures)
    view.start(provider, retry=True)
    second = view._job
    assert second is not first
    second.warmup_worker.run()
    assert second.result().state == "ready"
    old, new = view.lifecycle_evidence().history.admissions
    assert old.local_call == original.snapshot()
    assert old.local_call.attempt_id != new.local_call.attempt_id
    assert old.local_call.origin[-1] == id(first) and new.local_call.origin[-1] == id(second)
    assert effects == ["connection", "response", "connection_close"] * 2



@pytest.mark.parametrize("read_failure", [False, True])
def test_p412_warmup_same_error_at_both_close_stages(p47_warmup, monkeypatch, read_failure):
    from traceback import walk_tb
    from cognitive_world.dialogue import ollama

    module, provider = p47_warmup
    read_error, shared = TimeoutError("read"), OSError("shared close error")
    effects = []

    class Response:
        status = 200

        def read(self, limit):
            effects.append("read")
            if read_failure:
                raise read_error
            return b'{"choices":[{"message":{"content":"OK"},"finish_reason":"stop"}]}'

        def close(self):
            effects.append("response_close")
            raise shared

    class Connection:
        def __init__(self, *args, **kwargs):
            pass

        def request(self, *args, **kwargs):
            effects.append("request")

        def getresponse(self):
            return Response()

        def close(self):
            effects.append("connection_close")
            raise shared

    monkeypatch.setattr(ollama.http.client, "HTTPConnection", Connection)
    view = module.LocalModelWarmup()
    view.start(provider)
    job = view._job
    job.warmup_worker.run()
    assert job.result().error_code == ("timeout" if read_failure else "unreachable")
    assert effects == ["request", "read", "response_close", "connection_close"]
    call = job.warmup_admission.local_call
    expected = [("read", read_error)] if read_failure else []
    expected.extend([("response_close", shared), ("connection_close", shared)])
    assert [(stage, error) for stage, error, _ in call.failures] == expected
    response_tb, connection_tb = (entry[2] for entry in call.failures[-2:])
    assert response_tb is not None and connection_tb is not None and response_tb is not connection_tb
    # Re-raising the same exception extends its traceback. Check the first
    # close frame at each capture, not the exception's final traceback.
    def first_close_receiver(tb):
        return next(frame.f_locals["self"] for frame, _ in walk_tb(tb) if frame.f_code.co_name == "close")

    assert first_close_receiver(response_tb) is call.response
    assert first_close_receiver(connection_tb) is call.connection
    if read_failure:
        read_tb = call.failures[0][2]
        assert read_tb is not None
        assert not any(frame.f_code.co_name == "close" for frame, _ in walk_tb(read_tb))
    assert job.warmup_admission.primary[1] is expected[0][1]
    admission, = view.lifecycle_evidence().history.admissions
    assert admission.local_call.failures == tuple(
        (stage, id(error), id(tb)) for stage, error, tb in call.failures
    )


def _p415_window(qtbot, gateway):
    from anchor_desktop.app import MainWindow

    window = MainWindow(gateway)
    qtbot.addWidget(window)
    return window


def _p415_rows(window, domain):
    snapshot = window._responsibility_diagnostics()
    assert not [r for r in snapshot.rows if r.domain == "application"]
    return [r for r in snapshot.rows if r.domain == domain]


def test_p415_a01_incumbent(qtbot, p42_gateway):
    gateway = p42_gateway
    window = _p415_window(qtbot, gateway)
    with gateway._operation("test", (), (), ("first",)) as claim:
        def incumbent():
            with pytest.raises(BlockingIOError):
                gateway.close()
            row, = _p415_rows(window, "gateway")
            assert row.facts[0] == "SUCCEEDED" and row.producer_exclusion == "UNKNOWN"
            assert f"claim:{id(claim)}" in row.blockers
        gateway._run_stage(claim, "first", incumbent)


def test_p415_a02_unentered(qtbot, p42_gateway, monkeypatch):
    gateway = p42_gateway
    window = _p415_window(qtbot, gateway)
    with gateway._operation("test", (), (), ("effect",)) as claim:
        def collide():
            with pytest.raises(BlockingIOError):
                gateway.close()
        gateway._run_stage(claim, "effect", collide)
    with monkeypatch.context() as patch:
        patch.setattr(gateway._executor, "shutdown", lambda **kw: pytest.fail("replayed"))
        row, = _p415_rows(window, "gateway")
    assert row.child_settlement == "UNRESOLVED"
    assert any(b.startswith("close_unentered:") and b.endswith(":executor_shutdown") for b in row.blockers)


def test_p415_a03_residual(qtbot, p42_gateway):
    class Broken(list):
        def append(self, item):
            super().append(item)
            raise RuntimeError("install")

        def remove(self, item):
            raise ValueError("cleanup")

    window = _p415_window(qtbot, p42_gateway)
    p42_gateway._claims = Broken()
    with pytest.raises(RuntimeError, match="install"):
        with p42_gateway._operation("test", (), (), ("stage",)):
            pytest.fail("invalid entry")
    row, = _p415_rows(window, "operation")
    assert row.facts[1:3] == ("FAILED", False) and row.facts[-2] is not None
    assert not any(b.startswith("claim:") for b in _p415_rows(window, "gateway")[0].blockers)


def test_p415_a04_unknown_submission(qtbot, p42_gateway, monkeypatch):
    window = _p415_window(qtbot, p42_gateway)
    calls = []

    def submit(work):
        calls.append(work)
        raise RuntimeError("uncertain")

    monkeypatch.setattr(p42_gateway._executor, "submit", submit)
    with pytest.raises(RuntimeError, match="uncertain"):
        p42_gateway._submit_creation(("new_world", "x"), lambda a: pytest.fail("executed"))
    row, = _p415_rows(window, "attempt")
    assert row.identity[0] == id(next(iter(p42_gateway._creation_attempts.values())))
    assert row.producer_exclusion == "UNKNOWN" and len(calls) == 1


def test_p415_a05_resource(qtbot, p42_gateway, monkeypatch):
    from cognitive_world.runtime.creation_custody import acquire_creation_resource
    window = _p415_window(qtbot, p42_gateway)
    attempt = CreationAttempt(p42_gateway._creation_owner_id, ("new",))
    p42_gateway._creation_attempts[attempt.attempt_id] = attempt
    resource = object()

    def fail(*args):
        raise RuntimeError("publication")

    monkeypatch.setattr(attempt, "retain", fail)
    with pytest.raises(RuntimeError), attempt.execution():
        acquire_creation_resource("runtime", lambda: resource)
    row, = _p415_rows(window, "resource")
    assert row.owner == id(resource) and row.identity == (attempt.attempt_id, "runtime")


def test_p415_a06_callback(qtbot, p42_gateway, monkeypatch):
    window = _p415_window(qtbot, p42_gateway)
    future, work = Future(), []
    monkeypatch.setattr(p42_gateway._executor, "submit", lambda f: (work.append(f), future)[1])
    attempt = p42_gateway._submit_creation(("new_world", "x"), lambda a: None)
    work[0]()
    row, = _p415_rows(window, "attempt")
    assert row.identity[0] == id(attempt) and row.producer_exclusion == "UNKNOWN"
    future.set_result(None)
    assert _p415_rows(window, "attempt")[0].producer_exclusion == "EXCLUDED"


def test_p415_a07_unpublished(qtbot, p46b_published_custody):
    gateway, session, attempt, _ = p46b_published_custody
    window = _p415_window(qtbot, gateway)
    row, = _p415_rows(window, "coordinator")
    assert row.owner == id(session.player_tasks) and row.parent == (attempt.attempt_id,)
    assert not gateway._session_custody and session._close_snapshot().state == "NOT_STARTED"


def test_p415_a08_session(qtbot, p46b_published_custody):
    gateway, session, _, _ = p46b_published_custody
    gateway.entry_status()
    window = _p415_window(qtbot, gateway)
    gateway.close()
    assert _p415_rows(window, "session")[0].facts[1] == ("RETURNED",)*3
    child, = _p415_rows(window, "coordinator")
    assert child.facts[2] == "OPEN" and child.producer_exclusion == "UNKNOWN"
    assert _p415_rows(window, "gateway")[0].child_settlement == "UNRESOLVED"


def test_p415_b01_child_drift(qtbot, p46b_published_custody, monkeypatch):
    gateway, session, _, _ = p46b_published_custody
    gateway.entry_status()
    window = _p415_window(qtbot, gateway)
    start = gateway._closure_generation
    original = window.delivery_evidence

    def drift():
        with session.player_tasks._lock:
            session.player_tasks._closure_generation += 1
        return original()

    monkeypatch.setattr(window, "delivery_evidence", drift)
    row, = _p415_rows(window, "coordinator")
    assert gateway._closure_generation == start and row.validity == "STALE"


def test_p415_b06_root_drift(qtbot, p42_gateway, monkeypatch):
    window = _p415_window(qtbot, p42_gateway)
    original = window.delivery_evidence

    def drift():
        with p42_gateway._operation("test", (), (), ("check",)):
            pass
        return original()

    monkeypatch.setattr(window, "delivery_evidence", drift)
    assert "root_changed" in _p415_rows(window, "gateway")[0].stale


@pytest.mark.parametrize("case", ["b07", "c03", "c04", "c05", "c06"])
def test_p415_history(case, qtbot, p46b_published_custody, monkeypatch):
    from dataclasses import replace
    gateway, session, attempt, _ = p46b_published_custody
    gateway.entry_status()
    window = _p415_window(qtbot, gateway)
    from _trusted_event_support import make_system_event
    from cognitive_world.runtime.scheduler import ScheduledEvent
    scheduler = session.runtime.context.event_scheduler
    scheduler.schedule(ScheduledEvent(1, make_system_event(event_id="p415-history")))
    batch = scheduler._extract(1)
    gateway.close()
    history = session.scheduler_history()
    assert attempt.scheduler_history() is history
    receipt = history.before_close.event
    if case == "c04":
        before = attempt.local_closure_evidence()
        original = window.delivery_evidence

        def change():
            attempt._retain_scheduler_history(session, session.runtime, replace(history))
            return original()

        monkeypatch.setattr(window, "delivery_evidence", change)
    elif case == "c05":
        batch.update(0, disposition="HANDOFF", handoff="STANDALONE")
        latest = receipt.observe()
        monkeypatch.setattr(receipt._source, "_try_history_lock", lambda: False)
    elif case == "c06":
        wrong = replace(receipt, captured=replace(receipt.captured))
        session._retain_scheduler_history(replace(history, before_close=replace(history.before_close, event=wrong)))
    rows = _p415_rows(window, "scheduler")
    row, = [r for r in rows if r.identity[-2:] == ("before", "event")]
    if case == "b07":
        again = _p415_rows(window, "scheduler")
        assert all(r.coverage == "UNKNOWN" for r in rows + again)
    elif case == "c03":
        assert len(rows) == 4 and row.facts[0] == id(receipt)
        assert row.parent == (id(attempt), id(session), id(session.runtime))
    elif case == "c04":
        assert before == attempt.local_closure_evidence() and row.validity == "STALE"
    elif case == "c05":
        assert row.validity == "STALE" and row.facts[1] == latest.observed_at_ns
        prior, = [r for r in _p415_rows(window, "batch") if r.parent == row.identity]
        assert prior.validity == "STALE" and prior.facts[4][0][4] == "STANDALONE"
    else:
        assert row.validity == "CONFLICT" and receipt.captured is not None


@pytest.fixture
def p416_cold(qtbot, p42_gateway, cold_creation_inputs):
    from anchor_desktop.host import resume_saved_world

    package, trust, manager, saved = cold_creation_inputs
    gateway = p42_gateway
    window = _p415_window(qtbot, gateway)
    sessions = []

    def restore():
        attempt = gateway._submit_creation(
            ("cold_restore", package.world_id, saved.save_id),
            lambda _: resume_saved_world(package, manager=manager, save_id=saved.save_id,
                                         timeline_id=saved.timeline_id, trust=trust),
        )
        session = attempt.submitted_future.result(timeout=5)
        sessions.append(session)
        return attempt, dict(attempt.resources)["slot"], session

    try:
        yield window, restore
    finally:
        for session in sessions:
            session.close()


def test_p416_a01_cold_slot(p416_cold):
    window, restore = p416_cold
    attempt, slot, session = restore()
    row, = _p415_rows(window, "slot")
    assert row.identity == (id(attempt), id(slot))
    assert row.parent == (id(window.gateway), attempt.attempt_id, attempt.owner_id)
    assert slot.current is session.runtime
    assert row.validity == "VALID" and row.coverage == "UNKNOWN"
    assert row.facts == (0, "ACTIVE", ())
    assert not _p415_rows(window, "retirement")


@pytest.mark.parametrize("case", ["a02", "a03", "a04"])
def test_p416_incomplete_publication(qtbot, p42_gateway, case, monkeypatch):
    from cognitive_world.runtime.recovery import ActiveRuntimeSlot
    from cognitive_world.runtime.runtime import SimulationRuntime
    from cognitive_world.runtime.context import RuntimeContext
    from cognitive_world.runtime.clock import SimulationClock
    from cognitive_world.core.world_state import WorldState
    from cognitive_world.event.history import EventHistory

    window = _p415_window(qtbot, p42_gateway)
    attempt = CreationAttempt(p42_gateway._creation_owner_id, ("cold_restore", "partial"))
    p42_gateway._creation_attempts[attempt.attempt_id] = attempt
    with attempt.execution():
        slot = ActiveRuntimeSlot.__new__(ActiveRuntimeSlot)
        if case == "a03":
            with pytest.raises(TypeError) as error:
                slot.__init__(None)
            assert slot._initialization_failures[0][0] is error.value
        if case == "a04":
            slot.__init__(SimulationRuntime(RuntimeContext(SimulationClock(0), WorldState(), EventHistory())))
    if case != "a04":
        assert slot._try_scheduler_history_evidence() is None
    monkeypatch.setattr(slot, "_try_scheduler_history_evidence", lambda: pytest.fail("unbound read"))
    row, = _p415_rows(window, "slot")
    assert row.identity == (id(attempt), id(slot)) and row.validity == "UNKNOWN"
    assert not _p415_rows(window, "retirement")


def test_p416_a05_same_save_distinct_attempts(p416_cold):
    window, restore = p416_cold
    a, first, _ = restore()
    b, second, _ = restore()
    assert a.request == b.request and a is not b and first is not second
    rows = _p415_rows(window, "slot")
    assert {r.identity for r in rows if r.validity == "VALID"} == {
        (id(a), id(first)), (id(b), id(second)),
    }


def test_p416_a06_wrong_publisher(p416_cold, monkeypatch):
    window, restore = p416_cold
    attempt, slot, _ = restore()
    monkeypatch.setitem(attempt._resources, "publisher", object())
    monkeypatch.setattr(slot, "_try_scheduler_history_evidence", lambda: pytest.fail("wrong origin"))
    row, = _p415_rows(window, "slot")
    assert row.owner == id(slot) and row.validity == "CONFLICT"


@pytest.fixture
def p416_history(p416_cold):
    # Inject a post-retirement failed swap at the existing custody boundary.
    # Successful and failed real swaps are exercised in test_runtime_reconstruction.
    from cognitive_world.runtime.recovery import _RuntimeRetirementHistory, RestoreState
    from cognitive_world.runtime.scheduler import _capture_runtime_scheduler_history, _Invocation
    from _trusted_event_support import make_system_event
    from cognitive_world.runtime.scheduler import ScheduledEvent

    window, restore = p416_cold
    attempt, slot, session = restore()
    runtime = session.runtime
    scheduler = runtime.context.event_scheduler
    event = ScheduledEvent(1, make_system_event(event_id="p416"))
    scheduler.schedule(event)
    invocation = _Invocation(runtime.write_fence.session_id, runtime.write_fence.restore_generation)
    batch = scheduler._extract(1, invocation)
    before = _capture_runtime_scheduler_history(runtime)
    frozen = _capture_runtime_scheduler_history(runtime)
    record = _RuntimeRetirementHistory(0, invocation.session_id, before, frozen)
    with slot._lock:
        slot._state = RestoreState.RECOVERY_REQUIRED
        slot._retain_scheduler_history_locked(record)
    return window, attempt, slot, record, batch


@pytest.mark.parametrize("case", ["c01", "c02", "c03", "c04", "c05", "c06"])
def test_p416_retained_cuts(case, p416_history, monkeypatch):
    from dataclasses import replace
    from cognitive_world.runtime.scheduler import ScheduledEvent
    from _trusted_event_support import make_system_event

    window, attempt, slot, record, batch = p416_history
    receipt = record.frozen.event
    if case == "c02":
        slot._scheduler_history[0] = replace(record, before_freeze=None)
    elif case == "c03":
        batch.update(0, disposition="HANDOFF", handoff="STANDALONE")
    elif case == "c04":
        scheduler = slot.current.context.event_scheduler
        scheduler.schedule(ScheduledEvent(2, make_system_event(event_id="p416-next")))
        assert scheduler._extract(2) is not batch
    elif case == "c05":
        wrong = replace(receipt, captured=replace(receipt.captured))
        slot._scheduler_history[0] = replace(record, frozen=replace(record.frozen, event=wrong))
    elif case == "c06":
        slot._scheduler_history[0] = replace(record, before_freeze=record.frozen)

    original = type(receipt).observe
    calls = []

    def checked_read(self):
        calls.append(id(self))
        assert not slot._lock._is_owned() and not attempt._lock._is_owned()
        assert not window.gateway._lock._is_owned()
        return original(self)
    monkeypatch.setattr(type(receipt), "observe", checked_read)
    rows = window._responsibility_diagnostics().rows
    root, = [r for r in rows if r.domain == "retirement"]
    assert root.parent == (id(attempt), id(slot)) and root.identity[2:4] == (0, record.session_id)
    cuts = [r for r in rows if r.domain == "scheduler" and r.parent == root.identity]
    assert len(cuts) == 4 and all(r.coverage == "UNKNOWN" for r in cuts)
    by_path = {r.identity[-2:]: r for r in cuts}
    frozen = by_path["frozen", "event"]
    items = [r for r in rows if r.domain == "batch" and r.parent == frozen.identity]
    item, = items
    captured, = receipt.captured.batches
    assert item.identity == (id(receipt.captured.owner_identity), captured.number, id(captured.invocation.identity))
    assert item.facts[4][0][0] == id(captured.items[0].admission)
    if case == "c01":
        for phase in ("before_freeze", "frozen"):
            for channel in ("event", "agent"):
                cut = by_path[phase, channel]
                assert cut.validity == "VALID"
                assert cut.facts[0] == id(getattr(getattr(record, phase), channel))
    elif case == "c02":
        assert by_path["before_freeze", "event"].validity == "UNKNOWN"
        assert frozen.validity == "VALID"
    elif case == "c03":
        assert item.facts[4][0][4] == "STANDALONE" and captured.items[0].handoff != "STANDALONE"
    elif case == "c04":
        assert len(receipt._source.batches) == 2 and len(frozen.facts[3]) == 1
    elif case == "c05":
        assert item.validity == frozen.validity == "CONFLICT"
        assert by_path["before_freeze", "event"].validity == "VALID"
    else:
        assert by_path["before_freeze", "event"].facts[0] == frozen.facts[0] == id(receipt)
        assert len({r.identity for r in rows if r.domain == "batch"}) == 1
        assert len(receipt._source.batches) == 1
        assert calls.count(id(receipt)) == 2  # One sample, one revalidation.


def test_p416_d03_contended_late_evidence(p416_history, monkeypatch):
    window, _, _, record, batch = p416_history
    receipt = record.frozen.event
    batch.update(0, handoff="STANDALONE")
    known = receipt.observe()
    monkeypatch.setattr(receipt._source, "_try_history_lock", lambda: False)
    rows = window._responsibility_diagnostics().rows
    cut, = [r for r in rows if r.domain == "scheduler" and r.identity[-2:] == ("frozen", "event")]
    item, = [r for r in rows if r.domain == "batch" and r.parent == cut.identity]
    assert item.validity == cut.validity == "STALE"
    assert cut.facts[1] == known.observed_at_ns and item.facts[4][0][4] == "STANDALONE"


@pytest.mark.parametrize("case", ["d04", "d05"])
def test_p416_slot_recheck(case, p416_history, monkeypatch):
    from dataclasses import replace
    window, attempt, slot, record, _ = p416_history
    first = attempt.local_closure_evidence()
    original = window.delivery_evidence
    if case == "d05":
        slot._scheduler_history_gaps[0] = replace(record, custody="UNKNOWN")

    def change():
        if slot._scheduler_history[0] is record:
            slot._scheduler_history[0] = (replace(record) if case == "d04"
                                          else replace(record, session_id="wrong"))
        return original()

    monkeypatch.setattr(window, "delivery_evidence", change)
    rows = window._responsibility_diagnostics().rows
    row, = [r for r in rows if r.domain == "retirement"]
    assert attempt.local_closure_evidence() == first
    assert row.identity[-1] == id(record) and "slot_history" in row.stale
    assert row.validity == ("STALE" if case == "d04" else "CONFLICT")
    if case == "d05":
        assert "slot_source" in row.conflicts and len(row.facts) == 2
    assert not any(r.stale for r in rows if r.domain == "warmup_history")
    if case == "d04":
        read = slot._try_scheduler_history_evidence
        samples = []

        def unavailable_on_recheck():
            samples.append(None)
            return read() if len(samples) == 1 else None

        monkeypatch.setattr(slot, "_try_scheduler_history_evidence", unavailable_on_recheck)
        retained, = _p415_rows(window, "retirement")
        assert len(samples) == 2 and retained.validity == "STALE"
        assert retained.identity[-1] == id(slot._scheduler_history[0])


def test_p416_d06_observation_only(p416_history, monkeypatch):
    import sys
    window, attempt, slot, record, _ = p416_history
    session = dict(attempt.resources)["session"]
    runtime = session.runtime
    before = slot.scheduler_history()
    with monkeypatch.context() as patch:
        for obj, name in ((window.gateway, "close"), (session, "close"), (runtime, "freeze_writes"),
                          (slot, "_publish"), (slot, "_retain_scheduler_history_locked"),
                          (runtime.context.event_scheduler, "retain_responsibility_history"),
                          (window.gateway, "_authorize_relay_seal")):
            patch.setattr(obj, name, lambda *a, **k: pytest.fail("lifecycle effect"))
        count = sys.getrefcount(runtime)
        for _ in range(2):
            result = window._responsibility_diagnostics()
            assert any(r.domain == "retirement" for r in result.rows)
            assert all(v == "UNKNOWN" for k, v in vars(result).items() if k != "rows")
        assert sys.getrefcount(runtime) == count

        def unavailable():
            raise RuntimeError("diagnostic failure")

        patch.setattr(slot, "_try_scheduler_history_evidence", unavailable)
        assert _p415_rows(window, "slot")[0].validity == "UNKNOWN"
    assert slot.scheduler_history() == before and before[0] is record
    assert session._close_snapshot().state == "NOT_STARTED"


def _p417_one(gateway):
    review = gateway._creation_conclusion_diagnostics()
    row, = review.rows
    assert row.formal_conclusion == "NOT_ESTABLISHED" and row.completeness == "UNKNOWN"
    return row


@pytest.mark.parametrize("case", ["a01", "a02", "a03", "a04", "a05", "a06"])
def test_p417_original_binding(case, p42_gateway, monkeypatch):
    gateway = p42_gateway
    futures = []

    def submit(work):
        futures.append(Future())
        return futures[-1]

    monkeypatch.setattr(gateway._executor, "submit", submit)
    gateway.begin_world("rain-harbor")
    attempt, = gateway.creation_attempts()
    op = gateway._operation_history[0]
    if case == "a01":
        row = _p417_one(gateway)
        assert row.link.gateway == id(gateway) and row.link.owner == attempt.owner_id
        assert row.link.operation == id(op) and row.link.attempt == id(attempt)
        assert row.link.sources == ("registry", "operation", "handoff")
        assert row.link.submission.target_ids[:2] == (id(gateway._executor), id(attempt))
        assert row.facts.closure.future_id == id(futures[0])
        assert row.validity == "VALID" and row.gc2a == "NOT_APPLICABLE"
    elif case in ("a02", "a03", "a05"):
        gateway.begin_world("rain-harbor")
        _, second = gateway.creation_attempts()
        assert attempt.request == second.request and attempt is not second
        if case == "a03":
            assert attempt.cancel()
            assert gateway._entry is futures[1]
        if case == "a05":
            monkeypatch.setattr(second, "_attempt_id", attempt.attempt_id)
        first, last = gateway._creation_conclusion_diagnostics().rows
        assert first.link.attempt == id(attempt) and last.link.attempt == id(second)
        assert [r.facts.closure.future_id for r in (first, last)] == list(map(id, futures))
        if case == "a05":
            assert all(r.validity == "CONFLICT" and "duplicate_attempt_id" in r.conflicts
                       for r in (first, last))
        else:
            assert first.p01 == ("CANDIDATE" if case == "a03" else "UNKNOWN")
            assert last.p01 == "UNKNOWN" and not last.conflicts
    elif case == "a04":
        monkeypatch.setattr(attempt, "_owner_id", "different")
        assert "gateway_owner" in _p417_one(gateway).conflicts
    else:
        replacement = Future()
        monkeypatch.setattr(op.stages["submit"], "result", replacement)
        row = _p417_one(gateway)
        assert row.validity == "CONFLICT" and "submission_future" in row.conflicts
        assert row.facts.closure.future_id == id(futures[0])
        assert row.link.submission.result_id == id(replacement)
        other = CreationAttempt(attempt.owner_id, attempt.request)
        monkeypatch.setattr(op.stages["attempt"], "result", other)
        rows = gateway._creation_conclusion_diagnostics().rows
        assert len(rows) == 2 and all("handoff_attempt" in r.conflicts for r in rows)
    assert len(futures) == (2 if case in ("a02", "a03", "a05") else 1)


@pytest.mark.parametrize("case", ["b01", "b02", "b03"])
def test_p417_real_executor_cancel(case, p42_gateway):
    from threading import Event

    gateway = p42_gateway
    entered, finish = Event(), Event()
    calls = []

    def block():
        entered.set()
        assert finish.wait(10)

    def build(a):
        calls.append(a)
        block()

    try:
        if case != "b03":
            busy = gateway._executor.submit(block)
            assert entered.wait(5)
        a = gateway._submit_creation(("new_world", case), build)
        if case == "b02":
            gateway.close()
        else:
            assert entered.wait(5)
            assert a.cancel() is (case != "b03")
        row = _p417_one(gateway)
        events = [name for name, _ in row.facts.events]
        assert row.link.submission.result_id == id(a.submitted_future)
        if case == "b03":
            assert row.p01 == row.gc2a == "NOT_APPLICABLE"
            assert calls == [a] and "cancellation_not_accepted" in events
        else:
            assert row.future_state == "CANCELLED" and row.p01 == "CANDIDATE"
            assert "queue_residual_custody" in row.p01_gaps
            assert not busy.done() and not calls
            assert ("cancellation_requested" in events) == (case == "b01")
            assert "worker_confirmed_not_started" in events
            if case == "b02":
                assert row.link.shutdown == "RETURNED"
    finally:
        finish.set()


@pytest.mark.parametrize("case", ["b04", "b05", "b06", "b07", "b08", "b09", "b10"])
def test_p417_observer_order(case, p42_gateway, monkeypatch):
    gateway = p42_gateway
    error = RuntimeError("injected evidence failure")
    snapshots, calls = [], []

    class Probe(Future):
        def add_done_callback(self, fn):
            super().add_done_callback(fn)
            if case == "b09":
                raise error
            if case == "b06":
                snapshots.append(_p417_one(gateway))

        def cancel(self):
            result = super().cancel()
            if case == "b07":
                snapshots.append(_p417_one(gateway))
            return result

        def exception(self, timeout=None):
            if case == "b08":
                raise error
            return super().exception(timeout)

    future = Probe()

    def submit(work):
        calls.append(work)
        if case == "b04":
            raise error
        if case == "b06":
            future.cancel()
        return future

    monkeypatch.setattr(gateway._executor, "submit", submit)
    if case == "b05":
        def reject(self, result):
            assert result is future
            raise error
        monkeypatch.setattr(CreationAttempt, "submission_accepted", reject)
    if case in ("b04", "b05", "b09"):
        with pytest.raises(RuntimeError) as raised:
            gateway.begin_world("rain-harbor")
        assert raised.value is error
    else:
        gateway.begin_world("rain-harbor")
    attempt, = gateway.creation_attempts()
    stage = gateway._operation_history[0].stages["submit"]
    if case == "b07":
        assert attempt.cancel()
    if case == "b08":
        future.set_exception(ValueError("worker"))
    if case == "b10":
        assert attempt.cancel()
        monkeypatch.setattr(stage, "callable_state", "ENTERED")
    row = _p417_one(gateway)
    assert len(calls) == 1
    if case == "b04":
        assert row.gc2a == row.p01 == "UNKNOWN"
        assert "submission_uncertain" in row.coverage_gaps
        assert ("submit", id(error), id(stage.traceback)) in row.link.failures
    elif case == "b05":
        assert row.gc2a == "NOT_APPLICABLE" and row.p01 == "UNKNOWN"
        assert stage.result is future and attempt.submitted_future is None
        assert "future_association" in row.coverage_gaps
    elif case == "b06":
        mid, = snapshots
        assert mid.facts.callback_finished and "observer_registration" in mid.p01_gaps
        assert row.link.submission.callback_registration == "RETURNED"
        assert "observer_registration" not in row.p01_gaps
    elif case == "b07":
        mid, = snapshots
        assert mid.facts.callback_finished and "cancel_result_outstanding" in mid.p01_gaps
        assert "cancel_result_outstanding" not in row.p01_gaps
        assert row.facts.events[-1][0] == "cancellation_accepted"
    elif case == "b08":
        assert row.facts.callback_finished and "observer_failure" in row.p01_gaps
        assert attempt.failures[0].error is error
        assert (None, id(error), id(attempt.failures[0].traceback)) in row.facts.failures
    elif case == "b09":
        exc, tb = stage.callback_registration_failure
        assert exc is error and tb is not None
        assert ("submit.registration", id(error), id(tb)) in row.link.failures
        assert row.link.submission.callback_registration == "RAISED_UNKNOWN"
        assert "observer_registration" in row.p01_gaps
        # A recording failure in the final marker bypasses the body handler.
        # The Future actually retained the observer before registration raised.
        marker = RuntimeError("final marker")
        note = attempt.note

        def fail_marker(name, detail=None):
            if name == "callback_finished":
                raise marker
            note(name, detail)

        monkeypatch.setattr(attempt, "note", fail_marker)
        assert future.cancel()
        updated = _p417_one(gateway)
        failure, = attempt._observer_failures
        assert failure.error is marker and failure.traceback is not None
        assert updated.facts.observer_failures == ((failure.boundary, id(marker), id(failure.traceback)),)
        assert {"observer_failure", "observer_unfinished"} <= set(updated.p01_gaps)
        assert updated.link.failures == row.link.failures
    else:
        assert "cancelled_execution" in row.conflicts and row.validity == "CONFLICT"


@pytest.mark.parametrize("case", ["F01-A", "F01-B", "F01-C", "F01-D"])
def test_p417_f01_cancellation_origin(case, p42_gateway, monkeypatch):
    """A successful cancel call does not identify the first cancellation."""
    from threading import Event, Thread, current_thread

    gateway = p42_gateway
    busy, finish = Event(), Event()
    requested, resume = Event(), Event()
    executions, callbacks, results = [], [], []
    contender = None

    def occupy_worker():
        busy.set()
        assert finish.wait(10)

    occupied = gateway._executor.submit(occupy_worker)
    try:
        assert busy.wait(5)
        attempt = gateway._submit_creation(("new_world", case), lambda a: executions.append(a))
        future = attempt.submitted_future
        future.add_done_callback(lambda done: callbacks.append((done, _p417_one(gateway))))

        if case == "F01-C":
            # Let shutdown win after the Attempt request but before its Future call.
            cancel = future.cancel

            def controlled_cancel():
                if current_thread() is contender:
                    requested.set()
                    assert resume.wait(5)
                return cancel()

            monkeypatch.setattr(future, "cancel", controlled_cancel)
            contender = Thread(target=lambda: results.append(attempt.cancel()))
            contender.start()
            assert requested.wait(5)

        if case in ("F01-A", "F01-C"):
            gateway.close()
        elif case == "F01-B":
            assert future.cancel()
        else:
            results.append(attempt.cancel())

        (observed, mid), = callbacks
        assert observed is future and mid.facts.callback_finished
        assert mid.future_state == "CANCELLED" and "cancellation_origin" in mid.p01_gaps
        assert ("cancel_result_outstanding" in mid.p01_gaps) == (case in ("F01-C", "F01-D"))
        assert "cancellation_accepted" not in [name for name, _ in mid.facts.events]
        if contender is not None:
            resume.set()
            contender.join(5)
            assert not contender.is_alive()
        elif case != "F01-D":
            assert not any(name == "cancellation_requested" for name, _ in mid.facts.events)
            results.append(attempt.cancel())

        row = _p417_one(gateway)
        names = [name for name, _ in row.facts.events]
        assert results == [True] and names.count("cancellation_accepted") == 1
        assert names.count("callback_started") == names.count("callback_finished") == 1
        assert (names.index("cancellation_requested") < names.index("callback_started")) == (
            case in ("F01-C", "F01-D"))
        assert names.index("callback_finished") < names.index("cancellation_accepted")
        assert "cancel_result_outstanding" not in row.p01_gaps
        assert row.p01 == "CANDIDATE" and row.gc2a == "NOT_APPLICABLE"
        assert row.link.submission.result_id == row.facts.closure.future_id == id(future)
        assert row.link.shutdown == ("RETURNED" if case in ("F01-A", "F01-C") else "NOT_ENTERED")
        assert "cancellation_origin" in row.p01_gaps
        assert "queue_residual_custody" in row.p01_gaps
        assert _p417_one(gateway) == row
        assert not gateway.creation_exit_ready()
        assert not executions and not occupied.done() and len(callbacks) == 1
    finally:
        resume.set()
        if contender is not None:
            contender.join(5)
        finish.set()
        occupied.result(timeout=5)


@pytest.mark.parametrize("case", ["A01", "A02", "A03", "A04", "A05"])
def test_p418_original_executor(qtbot, p42_gateway, close_session, monkeypatch, case):
    g = p42_gateway
    window = _p415_window(qtbot, g)
    op, attempt, future = _submit_f2_result(g, monkeypatch, close_session)
    primary, secondary = RuntimeError("abandon"), RuntimeError("cleanup")
    calls = []

    def abandon(operation, disposition, token):
        assert disposition.invocation is token and operation is op
        calls.append(token)
        raise primary

    if case == "A01":
        g.entry_status()
    else:
        monkeypatch.setattr(g, "_execute_disposition", abandon)
        if case == "A03":
            monkeypatch.setattr(g, "_finish_claim", lambda *args: (_ for _ in ()).throw(secondary))
        if case == "A05":
            monkeypatch.setattr(g, "_enter_stage_locked", lambda *args: (_ for _ in ()).throw(primary))
        with pytest.raises(RuntimeError) as caught:
            g.entry_status()
        assert caught.value is primary
    d = op.disposition
    assert d.invocation is None and not d.claim.installed
    if case == "A04":
        with g._operation("other", (), (), ("stage",)) as other:
            assert other.owner == d.claim.owner
            with pytest.raises(PermissionError):
                type(g)._execute_disposition(g, op, d, calls[0])
    row, = [r for r in _p415_rows(window, "gateway_path") if r.identity[0] == "S1"]
    assert row.executor_identity == (id(d), id(d.claim), None)
    assert row.original_owner == row.continuing_bearer == ("gateway", id(g))
    assert row.facts[1][:3] == (id(attempt), id(future), id(close_session))
    if case == "A01":
        assert row.path_blocked == "NOT_APPLICABLE" and not calls
    elif case == "A05":
        assert not calls and row.eligibility == row.path_blocked == "UNKNOWN"
    else:
        assert len(calls) == 1 and row.path_blocked == "BLOCKED"
        assert row.obligation_blocked == "UNKNOWN" and d.claim.failure is primary
        if case == "A03":
            assert d.cleanup_failure[0] is secondary and d.claim.traceback is not None
    close_session.close()


@pytest.mark.parametrize("case", ["B01", "B02", "B03", "B04", "B05"])
def test_p418_close_paths(qtbot, p42_gateway, monkeypatch, case):
    g = p42_gateway
    window = _p415_window(qtbot, g)
    calls = []
    def rows():
        return {r.identity[-1]: r for r in _p415_rows(window, "gateway_path")}

    with monkeypatch.context() as patch:
        patch.setattr(g._executor, "shutdown", lambda **kw: calls.append(kw))
        if case == "B04":
            g.close()
            assert rows()["session_close"].path_blocked == "NOT_APPLICABLE"
            assert len(calls) == 1
            return
        if case == "B03":
            error = RuntimeError("view")
            patch.setattr(g._warmup, "close", lambda: (_ for _ in ()).throw(error))
            with pytest.raises(RuntimeError) as caught:
                g.close()
            assert caught.value is error
        else:
            with g._operation("incumbent", (), (), ("stage",)) as incumbent:
                g._run_stage(incumbent, "stage", lambda: None)
                error = _d3_cutoff(g)
                before = rows()["executor_shutdown"]
                assert before.facts[1][3][0][0] == (id(incumbent),)
                assert before.path_blocked == "BLOCKED"
            if case == "B02":
                assert incumbent.state == "RETURNED" and rows()["executor_shutdown"] == before
            if case == "B05":
                assert rows()["session_close"].path_blocked == "UNKNOWN"
        stage = rows()["executor_shutdown"]
        assert stage.facts[0] == ("NOT_ENTERED", "NOT_ENTERED", False)
        assert stage.path_blocked == "BLOCKED" and not calls
        assert g._close_operation.failure is error


@pytest.mark.parametrize("case", ["C01", "C02", "C03", "C04", "C05"])
def test_p418_publication(qtbot, p42_gateway, close_session, monkeypatch, case):
    from dataclasses import replace
    g, session = p42_gateway, close_session
    window = _p415_window(qtbot, g)
    op, attempt, _ = _submit_f2_result(g, monkeypatch, session)
    error, calls, during = RuntimeError("failed"), [], []
    original, close = attempt.adopted, session.close

    def adopting(target):
        _d3_cutoff(g)
        during.extend(g._continuation_paths())
        if case in ("C02", "C05"):
            raise error
        original(target)

    def counted():
        calls.append(session)
        if case == "C03":
            raise error
        close()

    if case == "C01":
        class Package:
            @property
            def opening(self):
                raise error
        monkeypatch.setattr(session, "package", Package())
    else:
        monkeypatch.setattr(attempt, "adopted", adopting)
    monkeypatch.setattr(session, "close", counted)
    if case == "C04":
        g.entry_status()
        assert next(p for p in during if p.stage == "d3_close").eligibility == "CONDITIONAL"
    else:
        with pytest.raises(RuntimeError) as caught:
            g.entry_status()
        assert caught.value is error
    d = op.disposition
    if case == "C05":
        monkeypatch.setattr(d, "d3", replace(d.d3, session=object()))
    paths = {r.identity[-1]: r for r in _p415_rows(window, "gateway_path") if r.identity[0] == "S3"}
    if case == "C01":
        assert paths["opening_prepare"].facts[0][1:] == ("RAISED_UNKNOWN", True)
        assert paths["opening_prepare"].residual == "UNKNOWN"
    else:
        row = paths["d3_close"]
        if case == "C05":
            assert row.validity == "CONFLICT"
        elif case == "C02":
            assert row.eligibility == "EXPIRED" and not row.facts[0][2]
        else:
            assert row.eligibility == "CONSUMED"
            assert row.residual == ("UNKNOWN" if case == "C03" else "NONE")
    assert len(calls) == int(case in ("C03", "C04"))
    close()



@pytest.mark.parametrize("case", ["F01-A", "F01-B", "F01-C", "F01-D", "F01-E", "F01-F"])
def test_p418_f01_session_residual(qtbot, p42_gateway, close_session, monkeypatch, case,
                                    creation_host_inputs):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event
    from anchor_desktop.host import start_new_world

    g, session = p42_gateway, close_session
    window = _p415_window(qtbot, g)
    _submit_f2_result(g, monkeypatch, session)
    assert g.entry_status().state == "ready" and g._active is session
    calls = []

    def observe():
        rows = {r.identity[-1]: r for r in _p415_rows(window, "gateway_path")
                if r.identity[0] == "S2"}
        row = rows["session_close"]
        assert g._close_operation.scope.target[0] is session
        assert row.facts[0] == ("NOT_ENTERED", "NOT_ENTERED", False)
        assert row.obligation_blocked == "UNKNOWN"
        assert rows["executor_shutdown"].obligation_blocked == "BLOCKED"
        return row

    close = session.close
    if case in ("F01-A", "F01-B", "F01-F"):
        entered, release = Event(), Event()

        def paused():
            calls.append(session)
            if case == "F01-F":
                close()
            entered.set()
            assert release.wait(5)
            if case != "F01-F":
                close()

        monkeypatch.setattr(session, "close", paused)
        with ThreadPoolExecutor(1) as pool:
            job = pool.submit(g.leave_world)
            try:
                assert entered.wait(5)
                _d3_cutoff(g)
                if case == "F01-B":
                    original = g._continuation_paths

                    def settle_between_reads():
                        sample = original()
                        release.set()
                        job.result(5)
                        return sample

                    with monkeypatch.context() as patch:
                        patch.setattr(g, "_continuation_paths", settle_between_reads)
                        changed = [r for r in _p415_rows(window, "gateway_path")
                                   if r.identity[-1] == "session_close"]
                        assert len(changed) == 1 and changed[0].validity == "STALE"
                        assert changed[0].path_blocked == "UNKNOWN"
                during = observe()
                if case != "F01-A":
                    assert during.residual == "NONE"
                else:
                    assert during.residual == during.path_blocked == "UNKNOWN"
                    assert during.facts[1][-1][0]
            finally:
                release.set()
            job.result(5)
        assert g._active is None and calls == [session]
        assert observe().residual == "NONE"
        assert observe().path_blocked == "NOT_APPLICABLE"
        return

    def fail():
        raise RuntimeError(case)

    if case == "F01-C":
        close()
    elif case == "F01-D":
        package, trust = creation_host_inputs
        other = start_new_world(package, trust=trust)
        other.close()
        assert other is not session and other._close_snapshot().state == "RETURNED"
    else:
        monkeypatch.setattr(session.runtime, "freeze_writes", fail)
        with pytest.raises(RuntimeError, match=case) as caught:
            close()
    monkeypatch.setattr(g._warmup, "close", fail)
    with pytest.raises(RuntimeError, match=case):
        g.close()
    row = observe()
    if case == "F01-C":
        assert row.residual == "NONE" and row.path_blocked == "NOT_APPLICABLE"
    elif case == "F01-D":
        assert row.path_blocked == "BLOCKED"
        close()
        assert observe().residual == "NONE"
    else:
        assert row.residual == row.path_blocked == "UNKNOWN"
        assert row.facts[1][-1][-1] == id(caught.value)
        assert session._close_snapshot().failure is caught.value
