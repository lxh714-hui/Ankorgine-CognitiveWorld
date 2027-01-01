"""Production entry checks; absent disposal authority must remain blocking."""

import importlib.util
import os
from pathlib import Path
import subprocess
import sys
from threading import Event

import pytest

from cognitive_world.runtime.creation_custody import CreationAttempt
from test_creation_custody import (
    creation_host_inputs, cold_creation_inputs, _historical_warmup_subscription,
)


@pytest.mark.parametrize("entry", ["quit", "window"])
@pytest.mark.parametrize("blocked", [False, True])
@pytest.mark.skipif(importlib.util.find_spec("PySide6") is None, reason="existing interpreter has no Qt")
def test_entry_quit_and_last_window_use_real_gateway_gate(tmp_path, entry, blocked):
    code = r'''
import sys
from pathlib import Path
from PySide6.QtCore import QTimer, QCoreApplication
from PySide6.QtWidgets import QApplication
from anchor_desktop.app import MainWindow, _CreationExitBoundary
from anchor_desktop.product_gateway import DesktopProductGateway

app = QApplication([])
blocked, entry = sys.argv[2] == 'True', sys.argv[3]
failure = ValueError('creation trust unavailable')
def trust():
    raise failure
gateway = DesktopProductGateway(saves_root=Path(sys.argv[1]), trust_supplier=trust,
                                input_understanding_provider=object())
if blocked:
    gateway.begin_world('rain-harbor')
    try:
        gateway._entry.result(timeout=2)
    except ValueError as error:
        assert error is failure
boundary = _CreationExitBoundary(app, gateway)
app._creation_exit_boundary = boundary
window = MainWindow(gateway, exit_boundary=boundary)
window.show()
def probe():
    assert gateway._closed
    assert boundary.gateway is gateway
    if blocked:
        assert gateway.creation_release_blockers()
        attempt, = gateway.creation_attempts()
        assert attempt.continuing_bearer == attempt.owner_id
    else:
        assert gateway.creation_release_blockers() == ()
        assert gateway.creation_exit_ready()
    print('DISPATCH_AND_ORIGINAL_BEARER_PRESERVED', flush=True)
    # Test-only escape. Direct static exit() cannot be vetoed by a Quit filter;
    # it is deliberately not used by any production exit entry point.
    QCoreApplication.exit(23)
def request():
    if entry == 'quit':
        app.quit()
    else:
        window.close()
    QTimer.singleShot(0, probe)
QTimer.singleShot(0, request)
result = app.exec()
assert result == 23, result
assert gateway._closed
assert not boundary.failures
if not blocked:
    assert not gateway.creation_release_blockers()
print('CONTROLLED_EXIT_CHECK_COMPLETE', flush=True)
'''
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen",
               PYTHONPATH=os.pathsep.join((str(Path(__file__).parents[1] / "src"),
                                          os.environ.get("PYTHONPATH", ""))))
    result = subprocess.run(
        [sys.executable, "-B", "-c", code, str(tmp_path), str(blocked), entry],
        cwd=Path(__file__).parents[1], env=env, capture_output=True, text=True, timeout=8,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "CONTROLLED_EXIT_CHECK_COMPLETE" in result.stdout
    if blocked:
        assert "DISPATCH_AND_ORIGINAL_BEARER_PRESERVED" in result.stdout


def test_failed_published_restore_retains_real_lease_and_original_custody(cold_creation_inputs, monkeypatch):
    from anchor_desktop import host
    from anchor_desktop.product_gateway import DesktopProductGateway

    package, trust, manager, saved = cold_creation_inputs
    error = ValueError("Session constructor failed after Slot publication")

    def fail(session, *args, **kwargs):
        raise error

    monkeypatch.setattr(host.NewWorldSession, "__init__", fail)
    gateway = DesktopProductGateway(saves_root=manager.root.parent, trust_supplier=lambda: trust,
                                    input_understanding_provider=object())
    monkeypatch.setattr(gateway, "_save_manager", lambda world, actual_trust: manager)
    try:
        gateway.begin_restore(package.world_id, saved.save_id)
        with pytest.raises(ValueError) as caught:
            gateway._entry.result(timeout=3)
        assert caught.value is error
        attempt, = gateway.creation_attempts()
        resources = dict(attempt.resources)
        assert resources["stage"].runtime is resources["slot"].current is resources["runtime"]
        assert not resources["runtime_lease_stream"].closed
        assert attempt.failures[0].error is error
        assert attempt.continuing_bearer == attempt.owner_id
        manager.delete_manual_save(saved.save_id)
        assert manager.collect_garbage() == ()
        assert all(manager._blob_path(item).exists() for item in saved.resource_ids)
        gateway.close()
        assert gateway.creation_release_blockers()
        # Repeating close cannot invent Slot withdrawal or discard the lease.
        gateway.close()
        assert dict(attempt.resources)["runtime"] is resources["runtime"]
        assert not resources["runtime_lease_stream"].closed
    finally:
        gateway.close()


@pytest.fixture
def exit_gate_gateway(tmp_path):
    """Real Gateway, no Runtime construction or model job."""
    from anchor_desktop.product_gateway import DesktopProductGateway
    gateway = DesktopProductGateway(
        saves_root=tmp_path, input_understanding_provider=object(),
        trust_supplier=lambda: pytest.fail("Host construction is outside this test"),
    )
    yield gateway
    if gateway._close_snapshot().state == "NOT_STARTED":
        gateway.close()
    gateway._executor.shutdown(wait=True)


@pytest.mark.skipif(importlib.util.find_spec("pytestqt") is None, reason="requires Qt and pytest-qt")
@pytest.mark.parametrize("first", ["window", "quit"])
def test_p42_window_and_quit_share_terminal_collision(qtbot, exit_gate_gateway, monkeypatch, first):
    from concurrent.futures import ThreadPoolExecutor
    from PySide6.QtCore import QCoreApplication, QEvent
    from PySide6.QtGui import QCloseEvent
    from anchor_desktop.app import MainWindow, _CreationExitBoundary

    gateway = exit_gate_gateway
    app = QCoreApplication.instance()
    boundary = _CreationExitBoundary(app, gateway)
    window = MainWindow(gateway, exit_boundary=boundary)
    qtbot.addWidget(window)
    entered, settle = Event(), Event()
    calls = []
    close = gateway.close
    observe = gateway._close_snapshot

    def counted_close():
        calls.append("close")
        close()

    def counted_observation():
        calls.append("observe")
        return observe()

    def incumbent():
        with gateway._operation("test", (), (), ("effect",)) as claim:
            def wait_for_cutoff():
                entered.set()
                assert settle.wait(5)
            gateway._run_stage(claim, "effect", wait_for_cutoff)

    def request(which):
        if which == "window":
            event = QCloseEvent()
            window.closeEvent(event)
        else:
            event = QEvent(QEvent.Type.Quit)
            assert boundary.eventFilter(app, event)
        assert not event.isAccepted()

    monkeypatch.setattr(gateway, "close", counted_close)
    monkeypatch.setattr(gateway, "_close_snapshot", counted_observation)
    try:
        with ThreadPoolExecutor(max_workers=1) as pool:
            owner = pool.submit(incumbent)
            try:
                assert entered.wait(5)
                request(first)
                before = observe()
                assert before.collision and before.incumbent_count == 1
                assert boundary._assessment == "PENDING"
                assert boundary.exit_assessment.state == "BLOCKED"
            finally:
                settle.set()
            assert owner.result(timeout=5) is None
        request("quit" if first == "window" else "window")
        after = observe()
        assert after.collision == before.collision and after.stages == before.stages
        assert after.failure is before.failure and after.traceback is before.traceback
        assert all(state == "NOT_ENTERED" for _, state, *_ in after.stages)
        assert boundary._assessment == "UNRESOLVED"
        assert calls == ["close", "observe", "observe"]
        assert boundary.exit_assessment.state == "UNKNOWN"
        assert boundary.exit_assessment.failure_ids == (id(before.failure),)
    finally:
        app.removeEventFilter(boundary)


@pytest.mark.skipif(importlib.util.find_spec("pytestqt") is None, reason="requires Qt and pytest-qt")
def test_p42_failed_observation_does_not_hide_later_evidence(qtbot, exit_gate_gateway, monkeypatch):
    from PySide6.QtCore import QCoreApplication
    from PySide6.QtGui import QCloseEvent
    from anchor_desktop.app import MainWindow, _CreationExitBoundary

    gateway = exit_gate_gateway
    app = QCoreApplication.instance()
    boundary = _CreationExitBoundary(app, gateway)
    no_boundary = MainWindow(gateway)
    qtbot.addWidget(no_boundary)
    event = QCloseEvent()
    no_boundary.closeEvent(event)
    assert not event.isAccepted()
    assert not gateway._closed

    observer = gateway._close_snapshot
    failure = ValueError("observation failed")
    calls = []

    def observe():
        calls.append("observe")
        if len(calls) == 1:
            raise failure
        return observer()

    monkeypatch.setattr(gateway, "_close_snapshot", observe)
    try:
        assert boundary.request() is False
        assert boundary.request() is False
        assert calls == ["observe", "observe"]
        assert boundary.observation_failures[0][0] is failure
        assert boundary.observation_failures[0][1] is not None
        assert not boundary.failures
        assert gateway.creation_release_blockers() == ()
        assert gateway.creation_exit_ready()
        assert boundary._assessment == "UNRESOLVED"
    finally:
        app.removeEventFilter(boundary)


def test_p42_shutdown_callback_can_observe_but_cannot_reenter_effects(exit_gate_gateway):
    from threading import get_ident

    gateway = exit_gate_gateway
    occupied, finish = Event(), Event()
    calls = []

    def worker():
        occupied.set()
        assert finish.wait(5)
        return "original work"

    running = gateway._executor.submit(worker)
    try:
        assert occupied.wait(5)
        queued = gateway._executor.submit(lambda: calls.append("unexpected queued invocation"))
        shutdown_thread = get_ident()

        def callback(done):
            assert not gateway._lock._is_owned()
            assert get_ident() == shutdown_thread
            snapshot = gateway._close_snapshot()
            assert snapshot.admission_sealed and snapshot.state == "ENTERED"
            with pytest.raises(BlockingIOError):
                gateway.close()
            with pytest.raises(RuntimeError, match="host_closed"):
                gateway.begin_save_listing("rain-harbor")
            calls.append(("cancelled", done.cancelled()))

        queued.add_done_callback(callback)
        gateway.close()
        assert calls == [("cancelled", True)]
        assert queued.cancelled() and not running.done()
        assert gateway._close_snapshot().stages[-1][:3] == (
            "executor_shutdown", "OUTCOME_PUBLISHED", "RETURNED",
        )
    finally:
        finish.set()
    assert running.result(timeout=5) == "original work"
    gateway.close()
    assert calls == [("cancelled", True)]


def test_exit_gate_cancelled_queue_keeps_attempt_and_residual_work(exit_gate_gateway):
    gateway = exit_gate_gateway
    occupied, finish = Event(), Event()
    calls = []

    def facility_work():
        occupied.set()
        assert finish.wait(5)

    residual = gateway._executor.submit(facility_work)
    try:
        assert occupied.wait(3)
        attempt = gateway._submit_creation(("new_world", "queued"), lambda item: calls.append(item))
        future = attempt.submitted_future
        assert gateway._warmup._job is None
        assert attempt.resources == ()
        gateway.close()
        assert future.cancelled() and not calls
        assert "worker_started" not in [fact for fact, detail in attempt.execution_evidence]
        assert "worker_confirmed_not_started" in [fact for fact, detail in attempt.execution_evidence]
        assert not residual.done()
        assert gateway.creation_release_blockers() == ()  # Reproduce the old false permission.
        assert not gateway.creation_exit_ready()
        assert gateway.creation_attempts() == (attempt,)
        assert attempt.continuing_bearer == attempt.owner_id == gateway._creation_owner_id
        finish.set()
        residual.result(timeout=3)
        gateway._executor.shutdown(wait=True)
        # Even actual worker termination cannot invent the missing Attempt conclusion.
        assert not gateway.creation_exit_ready()
    finally:
        finish.set()


def test_exit_gate_without_acquired_creation_responsibility(exit_gate_gateway):
    gateway = exit_gate_gateway
    assert gateway.creation_attempts() == ()
    assert not gateway.creation_exit_ready()  # Admission remains open.
    gateway.close()
    assert gateway._closed
    assert gateway.creation_release_blockers() == ()
    assert gateway.creation_exit_ready()
    gateway.close()
    assert gateway.creation_exit_ready()


def test_exit_gate_started_callable_is_not_released_on_completion(exit_gate_gateway):
    gateway = exit_gate_gateway
    started, finish = Event(), Event()

    def work(attempt):
        started.set()
        assert finish.wait(5)

    try:
        attempt = gateway._submit_creation(("new_world", "running"), work)
        assert started.wait(3)
        assert not attempt.submitted_future.cancel()
        gateway.close()
        assert not attempt.submitted_future.done()
        assert "creation_execution_not_terminated" in attempt.release_blockers
        assert not gateway.creation_exit_ready()
        finish.set()
        attempt.submitted_future.result(timeout=3)
        gateway._executor.shutdown(wait=True)
        assert "worker_callable_exited" in [fact for fact, detail in attempt.execution_evidence]
        assert attempt.release_blockers == ()
        assert not gateway.creation_exit_ready()
    finally:
        finish.set()


def test_exit_gate_attempts_cannot_share_completion_evidence(exit_gate_gateway):
    gateway = exit_gate_gateway
    started, finish = Event(), Event()

    def work(attempt):
        started.set()
        assert finish.wait(5)

    try:
        first = gateway._submit_creation(("new_world", "first"), work)
        assert started.wait(3)
        second = gateway._submit_creation(("cold_restore", "second"), lambda item: None)
        gateway.close()
        assert second.submitted_future.cancelled()
        assert first.attempt_id != second.attempt_id
        assert first.submitted_future is not second.submitted_future
        before = first.execution_evidence
        with pytest.raises(PermissionError):
            first.worker_exited(second.submitted_future)
        assert first.execution_evidence == before
        assert second.release_blockers == ()
        assert "creation_execution_not_terminated" in first.release_blockers
        assert not gateway.creation_exit_ready()
        finish.set()
        first.submitted_future.result(timeout=3)
        gateway._executor.shutdown(wait=True)
        assert gateway.creation_release_blockers() == ()
        assert gateway.creation_attempts() == (first, second)
        assert not gateway.creation_exit_ready()
    finally:
        finish.set()


def test_exit_gate_queries_preserve_original_failure_and_do_not_cleanup(exit_gate_gateway):
    gateway = exit_gate_gateway
    failure = ValueError("original creation failure")
    calls = []

    def work(attempt):
        calls.append(attempt.attempt_id)
        raise failure

    attempt = gateway._submit_creation(("new_world", "failure"), work)
    with pytest.raises(ValueError) as caught:
        attempt.submitted_future.result(timeout=3)
    assert caught.value is failure
    gateway.close()
    gateway._executor.shutdown(wait=True)
    before = (attempt.execution_evidence, attempt.resource_evidence, attempt.failures)
    for _ in range(3):
        assert not gateway.creation_exit_ready()
    assert before == (attempt.execution_evidence, attempt.resource_evidence, attempt.failures)
    assert attempt.failures[0].error is failure
    assert attempt.failures[0].traceback is not None
    assert calls == [attempt.attempt_id]
    assert gateway.creation_attempts() == (attempt,)


def test_exit_gate_unknown_observer_and_empty_diagnostics_are_not_permission(exit_gate_gateway, monkeypatch):
    from concurrent.futures import Future
    gateway = exit_gate_gateway
    attempt = CreationAttempt(gateway._creation_owner_id, ("new_world", "unknown"))
    future = Future()
    attempt.submission_accepted(future)
    future.set_result(None)  # No execution body evidence: remains UNKNOWN.
    attempt.worker_exited(future)
    gateway._creation_attempts[attempt.attempt_id] = attempt
    gateway.close()
    assert "worker_exit_unknown" in [fact for fact, detail in attempt.execution_evidence]
    assert "result_unknown" in [fact for fact, detail in attempt.execution_evidence]
    before = attempt.execution_evidence
    monkeypatch.setattr(gateway, "creation_release_blockers", lambda: ())
    assert not gateway.creation_exit_ready()
    assert attempt.execution_evidence == before
    assert "creation_execution_not_terminated" in attempt.release_blockers


@pytest.mark.skipif(importlib.util.find_spec("PySide6") is None, reason="existing interpreter has no Qt")
@pytest.mark.parametrize("has_attempt", [False, True])
def test_exit_gate_entry_uses_positive_creation_evidence(exit_gate_gateway, has_attempt, monkeypatch):
    from PySide6.QtCore import QCoreApplication
    from anchor_desktop.app import _CreationExitBoundary
    gateway = exit_gate_gateway
    app = QCoreApplication.instance() or QCoreApplication([])
    occupied, finish = Event(), Event()

    def facility_work():
        occupied.set()
        assert finish.wait(5)

    if has_attempt:
        residual = gateway._executor.submit(facility_work)
        assert occupied.wait(3)
        attempt = gateway._submit_creation(("new_world", "queued"), lambda item: None)
    closes = []
    original = gateway.close

    def close():
        closes.append(True)
        original()

    monkeypatch.setattr(gateway, "close", close)
    boundary = _CreationExitBoundary(app, gateway)
    try:
        assert boundary.request() is False
        if has_attempt:
            assert attempt.submitted_future.cancelled() and not residual.done()
            assert gateway._warmup._job is None and attempt.resources == ()
            assert attempt.release_blockers == ()
            assert "worker_started" not in [fact for fact, detail in attempt.execution_evidence]
            assert gateway.creation_attempts() == (attempt,)
        before = tuple(item.execution_evidence for item in gateway.creation_attempts())
        assert boundary.request() is False
        assert closes == [True]
        assert tuple(item.execution_evidence for item in gateway.creation_attempts()) == before
        assert boundary.gateway is gateway and not boundary.failures
    finally:
        finish.set()
        app.removeEventFilter(boundary)


def test_p47_exit_observes_historical_jobs_and_deduplicates_exact_view_jobs(
    qapp, exit_gate_gateway, monkeypatch,
):
    from anchor_desktop import model_warmup
    from anchor_desktop.app import _CreationExitBoundary
    from cognitive_world.player.input_understanding import OllamaPlayerInputUnderstandingProvider

    class PendingThread:
        def __init__(self, **kwargs):
            pass

        def start(self):
            pass

        def is_alive(self):
            return True

    monkeypatch.setattr(model_warmup, "_JOBS", {})
    monkeypatch.setattr(model_warmup, "_ADMISSIONS", [])
    monkeypatch.setattr(model_warmup, "Thread", PendingThread)
    gateway = exit_gate_gateway
    view = gateway._warmup
    boundary = _CreationExitBoundary(qapp, gateway)
    provider = OllamaPlayerInputUnderstandingProvider("http://127.0.0.1:11434/v1", "p47-exit", 1)
    try:
        view.start(provider)
        old = view._job
        model_warmup._settle_job(old, "result", model_warmup.ModelWarmupStatus("failed"))
        view.start(provider, retry=True)
        replacement = view._job
        assert boundary.request() is False
        assessment = boundary.exit_assessment
        warmup = assessment.gateway.warmup
        assert [job.future_id for job in warmup.jobs] == [id(replacement)]
        assert [entry.future_id for entry in warmup.history.admissions] == [id(old), id(replacement)]
        reasons = [(reason.identity, reason.reason) for reason in assessment.missing if reason.owner == "warmup"]
        assert reasons.count((id(old), "provider_and_release_unproved")) == 1
        assert reasons.count((id(replacement), "provider_and_release_unproved")) == 1
        assert assessment.state == "BLOCKED" and not old.cancelled() and not replacement.cancelled()
    finally:
        qapp.removeEventFilter(boundary)


def test_p47_exit_reports_missing_stale_and_conflicting_warmup_evidence():
    from dataclasses import replace
    from types import SimpleNamespace
    from anchor_desktop.app import _CreationExitBoundary
    from anchor_desktop.model_warmup import _WarmupJobEvidence

    local = _WarmupJobEvidence("exact", 11, "SUCCEEDED", "SUCCEEDED", "ENTERED", "PENDING",
                              "SUCCEEDED", "failed", "UNKNOWN", (), thread_id=21)
    conflict = replace(local, future_outcome="ready", thread_id=22)
    different_future = replace(local, future_id=12)
    history = SimpleNamespace(coverage="STALE", unregistered_future_ids=(13,), admissions=(
        SimpleNamespace(admission_id="a", job=conflict, validity="VALID", future_id=11, thread_id=22),
        SimpleNamespace(admission_id="b", job=different_future, validity="VALID", future_id=12, thread_id=21),
        SimpleNamespace(admission_id="unallocated", job=None, validity="STALE", future_id=None, thread_id=None),
    ))
    warmup = SimpleNamespace(closed=True, start_reserved=False, view_id="view",
                             view_validity="VALID", jobs=(local,), history=history)
    blockers, missing = [], []
    _CreationExitBoundary._collect_warmup_evidence(warmup, blockers, missing)
    evidence = [(record.identity, record.reason) for record in missing]
    assert (11, "job_evidence_conflict") in evidence
    assert ("exact", "job_identity_conflict") in evidence
    assert ("view", "history_coverage_unproved") in evidence
    assert (13, "job_admission_unproved") in evidence
    assert ("unallocated", "job_identity_unproved") in evidence
    assert ("unallocated", "thread_identity_unproved") in evidence
    assert evidence.count((11, "provider_and_release_unproved")) == 1
    assert len(blockers) == 2
    warmup.history = None
    _CreationExitBoundary._collect_warmup_evidence(warmup, [], missing := [])
    assert any(reason.reason == "history_coverage_unproved" for reason in missing)


def test_exact_attempt_detach_rejection_does_not_end_shared_work_or_resubscribe(monkeypatch):
    import json
    from anchor_desktop import model_warmup
    from cognitive_world.player.input_understanding import OllamaPlayerInputUnderstandingProvider

    monkeypatch.setattr(model_warmup, "_JOBS", {})
    entered, finish = Event(), Event()

    def post(*args, **kwargs):
        entered.set()
        assert finish.wait(3)
        return json.dumps({"choices": [{"message": {"content": "OK"}, "finish_reason": "stop"}]}).encode()

    monkeypatch.setattr(model_warmup, "_post_loopback_json", post)
    provider = OllamaPlayerInputUnderstandingProvider("http://127.0.0.1:11434/v1", "per-attempt", 1)
    view = model_warmup.LocalModelWarmup()
    first, second = CreationAttempt("gateway", ("new",)), CreationAttempt("gateway", ("restore",))
    try:
        view.start(provider)
        _historical_warmup_subscription(view, first, view._job)
        _historical_warmup_subscription(view, second, view._job)
        assert entered.wait(2)
        job = view._job
        evidence = first.resource_evidence
        events = first.execution_evidence
        for _ in range(2):
            with pytest.raises(PermissionError):
                view.detach_attempt(first)
        assert first.resource_evidence == evidence
        assert first.execution_evidence == events
        assert not view.subscriptions[0].detached
        assert not view.subscriptions[1].detached
        assert not job.done() and not job.cancelled()
        with pytest.raises(PermissionError):
            view.detach_attempt(CreationAttempt("other", ("new",)))
        finish.set()
        assert job.result(timeout=3).state == "ready"
        subscriptions = view.subscriptions
        fields = tuple(dict(vars(item)) for item in subscriptions)
        before_status = tuple((a.resources, a.execution_evidence, a.resource_evidence)
                              for a in (first, second))
        assert view.status().state == "ready"
        assert view.subscriptions == subscriptions
        assert tuple(dict(vars(item)) for item in subscriptions) == fields
        assert tuple((a.resources, a.execution_evidence, a.resource_evidence)
                     for a in (first, second)) == before_status
        assert view._job is job and not job.cancelled()
        assert len(view.subscriptions) == 2
        assert view.subscriptions[0].readiness_adopted is None
        assert view.subscriptions[1].readiness_adopted is None
        assert dict(second.resources)[view.subscriptions[1].subscription_id] is view.subscriptions[1]
        assert view.detach() is None
        assert all(item.detached for item in view.subscriptions)
        assert view._attempts[first.attempt_id] is first
        assert view._attempts[second.attempt_id] is second
        assert job.result().state == "ready"
    finally:
        finish.set()
        view.close()


def test_restore_missing_save_preserves_manager_before_host_entry(tmp_path, creation_host_inputs):
    from anchor_desktop.product_gateway import DesktopProductGateway
    package, trust = creation_host_inputs
    gateway = DesktopProductGateway(saves_root=tmp_path, trust_supplier=lambda: trust,
                                    input_understanding_provider=object())
    try:
        gateway.begin_restore(package.world_id, "absent-save")
        with pytest.raises(KeyError):
            gateway._entry.result(timeout=3)
        attempt, = gateway.creation_attempts()
        resources = dict(attempt.resources)
        manager = resources["save_manager"]
        assert manager.catalog_path.is_file()
        assert manager.list_saves() == ()
        assert "runtime" not in resources and "stage" not in resources
        assert gateway.creation_release_blockers()
    finally:
        gateway.close()


def test_real_new_and_restore_attempts_overlap_and_keep_independent_failures(cold_creation_inputs, monkeypatch):
    from anchor_desktop import host
    from anchor_desktop.product_gateway import DesktopProductGateway

    package, trust, manager, saved = cold_creation_inputs
    entered, finish = Event(), Event()
    calls = []
    new_failure, restore_failure = ValueError("new Session"), ValueError("restore Session")

    def supplier():
        calls.append(True)
        if len(calls) == 1:
            entered.set()
            assert finish.wait(3)
        return trust

    def fail(session, actual_package, runtime, *args):
        if runtime.context.event_history.timeline_id == saved.timeline_id:
            raise restore_failure
        raise new_failure

    monkeypatch.setattr(host.NewWorldSession, "__init__", fail)
    gateway = DesktopProductGateway(saves_root=manager.root.parent, trust_supplier=supplier,
                                    input_understanding_provider=object())
    monkeypatch.setattr(gateway, "_save_manager", lambda world, actual_trust: manager)
    try:
        gateway.begin_world(package.world_id)
        assert entered.wait(2)
        gateway.begin_restore(package.world_id, saved.save_id)
        first, second = gateway.creation_attempts()
        assert not first.submitted_future.done()
        assert not second.submitted_future.done()
        assert first.request[0] == "new_world" and second.request[0] == "cold_restore"
        assert first.attempt_id != second.attempt_id
        finish.set()
        for attempt, error in ((first, new_failure), (second, restore_failure)):
            with pytest.raises(ValueError) as caught:
                attempt.submitted_future.result(timeout=3)
            assert caught.value is error
            assert attempt.failures[0].error is error
            assert attempt.continuing_bearer == attempt.owner_id
        new, restored = dict(first.resources), dict(second.resources)
        assert new["runtime"] is not restored["runtime"]
        assert new["fence"] is not restored["fence"]
        assert "slot" not in new
        assert restored["slot"].current is restored["stage"].runtime is restored["runtime"]
        gateway.close()
        assert gateway.creation_attempts() == (first, second)
        assert len(gateway.creation_release_blockers()) == 2
    finally:
        finish.set()
        gateway.close()


@pytest.fixture
def p415_view(qtbot, exit_gate_gateway):
    from anchor_desktop.app import MainWindow
    window = MainWindow(exit_gate_gateway)
    qtbot.addWidget(window)
    return window


@pytest.mark.parametrize("case", ["c01", "c02", "c08"])
def test_p415_job_history(p415_view, monkeypatch, case):
    from anchor_desktop import model_warmup as warm
    from cognitive_world.player.input_understanding import OllamaPlayerInputUnderstandingProvider

    class Controlled:
        def __init__(self, *, target, args, **kw):
            self.run = lambda: target(*args)
            self.alive = False

        def start(self):
            self.alive = True

        def is_alive(self):
            assert not warm._LOCK.owned()
            return self.alive

    monkeypatch.setattr(warm, "_ADMISSIONS", [])
    monkeypatch.setattr(warm, "_JOBS", {})
    monkeypatch.setattr(warm, "Thread", Controlled)
    provider = OllamaPlayerInputUnderstandingProvider("http://127.0.0.1:11434/v1", "p415", 1)
    view = p415_view.gateway._warmup
    view.start(provider)
    old = view._job
    if case == "c08":
        response = b'{"choices":[{"message":{"content":"OK"},"finish_reason":"stop"}]}'
        from cognitive_world.dialogue import ollama
        from types import SimpleNamespace

        effects = []
        reply = SimpleNamespace(status=200, read=lambda limit: response,
                                close=lambda: effects.append("response_close"))
        connection = SimpleNamespace(request=lambda *a, **kw: effects.append("request"),
                                     getresponse=lambda: reply,
                                     close=lambda: effects.append("connection_close"))
        monkeypatch.setattr(ollama.http.client, "HTTPConnection", lambda *a, **kw: connection)
        old.warmup_worker.run()
    else:
        warm._settle_job(old, "result", warm.ModelWarmupStatus("failed"))
        if case == "c01":
            view.start(provider, retry=True)
        else:
            original = p415_view.delivery_evidence
            def replace_job():
                if view._job is old:
                    view.start(provider, retry=True)
                return original()
            monkeypatch.setattr(p415_view, "delivery_evidence", replace_job)
    snapshot = p415_view._responsibility_diagnostics()
    jobs = [r for r in snapshot.rows if r.domain == "job"]
    if case == "c01":
        assert len(jobs) == 2 and {r.owner for r in jobs} == {id(old), id(view._job)}
    elif case == "c02":
        assert view._job is not old and jobs[0].owner == id(old) and jobs[0].validity == "STALE"
    else:
        call, = [r.facts[-1] for r in snapshot.rows if r.domain == "admission"]
        assert call.connection_id == id(connection) and call.response_id == id(reply)
        assert dict(call.stages)["connection_close"] == dict(call.stages)["response_close"] == "RETURNED"
        assert effects == ["request", "response_close", "connection_close"]
        assert jobs[0].facts[0].future_state != "PENDING"
        assert snapshot.provider_ownership == snapshot.server_execution == snapshot.provider_termination == "UNKNOWN"


def test_p415_c07_worker_coverage(p415_view):
    gateway = p415_view.gateway
    gateway._executor.submit(lambda: None).result(timeout=5)
    gateway.close()
    gateway._executor.shutdown(wait=True)
    snapshot = p415_view._responsibility_diagnostics()
    workers, = [r for r in snapshot.rows if r.domain == "workers"]
    assert workers.facts and all(w.state == "TERMINATED" for w in workers.facts)
    assert snapshot.worker_coverage == snapshot.executor_termination == "UNKNOWN"


def test_p415_d07_partial_read(p415_view, monkeypatch):
    def unavailable():
        raise RuntimeError("unavailable")

    monkeypatch.setattr(p415_view.gateway, "input_evidence", unavailable)
    rows = p415_view._responsibility_diagnostics().rows
    assert any(r.domain == "input" and r.validity == "UNKNOWN" for r in rows)
    assert {"gateway", "warmup_history", "delivery"} <= {r.domain for r in rows}


def test_p415_d08_diagnostic_only(p415_view, monkeypatch):
    from anchor_desktop.app import _CreationExitBoundary
    from PySide6.QtWidgets import QApplication

    gateway = p415_view.gateway
    app = QApplication.instance()
    boundary = _CreationExitBoundary(app, gateway)
    p415_view._exit_boundary = boundary
    try:
        gateway.close()
        before = boundary.exit_assessment
        with monkeypatch.context() as patch:
            for obj, name in ((gateway, "close"), (gateway, "read_display"), (gateway, "take_opening"),
                              (gateway, "_authorize_relay_seal"), (gateway._executor, "submit"),
                              (gateway._executor, "shutdown"), (boundary, "request")):
                patch.setattr(obj, name, lambda *a, **kw: pytest.fail("unexpected effect"))
            for _ in range(2):
                snapshot = p415_view._responsibility_diagnostics()
                assert snapshot.actual_presentation == snapshot.user_confirmation == "UNKNOWN"
                row, = [r for r in snapshot.rows if r.domain == "gateway"]
                assert not row.blockers and "formal_release" in row.missing
                assert not hasattr(snapshot, "application_ready")
                assert boundary.exit_assessment is before and not boundary._close_requested
    finally:
        app.removeEventFilter(boundary)


@pytest.mark.parametrize("case", ["c01", "c02", "c03", "c04", "c05", "c06", "c07", "c08"])
def test_p417_presubmission(case, exit_gate_gateway, monkeypatch):
    from concurrent.futures import Future

    gateway = exit_gate_gateway
    warmups, submissions, during = [], [], []
    failure = RuntimeError("warmup failed")
    original = gateway._warmup.start
    if case == "c07":
        from anchor_desktop import model_warmup
        from cognitive_world.player.input_understanding import OllamaPlayerInputUnderstandingProvider

        provider = OllamaPlayerInputUnderstandingProvider("http://127.0.0.1:11434/v1", "p417", 1)
        shared = Future()
        shared.warmup_job_id = "existing-shared"
        shared.set_result(model_warmup.ModelWarmupStatus("ready"))
        monkeypatch.setattr(model_warmup, "_JOBS", {("ollama", provider.base_url, provider.model): shared})
        monkeypatch.setattr(gateway, "_input_understanding_provider", provider)
        monkeypatch.setattr(model_warmup.LocalModelWarmup, "_start_job",
                            lambda *args: pytest.fail("unexpected Warmup admission"))

    def warmup(provider):
        warmups.append(provider)
        if case == "c01":
            raise failure
        if case in ("c02", "c03", "c08"):
            with pytest.raises(BlockingIOError):
                gateway.close()
            during.extend(gateway._creation_conclusion_diagnostics().rows)
        if case == "c04":
            during.extend(gateway._creation_conclusion_diagnostics().rows)
        if case == "c06":
            gateway.creation_attempts()[0].retain("fixture_resource", object())
            raise failure
        if case == "c07":
            original(provider)

    def submit(fn):
        submissions.append(fn)
        if case == "c05":
            during.extend(gateway._creation_conclusion_diagnostics().rows)
        return Future()

    monkeypatch.setattr(gateway._warmup, "start", warmup)
    monkeypatch.setattr(gateway._executor, "submit", submit)
    if case in ("c01", "c06"):
        with pytest.raises(RuntimeError) as raised:
            gateway.begin_world("rain-harbor")
        assert raised.value is failure
    elif case in ("c02", "c03", "c08"):
        with pytest.raises(RuntimeError, match="host_closed"):
            gateway.begin_world("rain-harbor")
    else:
        gateway.begin_world("rain-harbor")

    row, = gateway._creation_conclusion_diagnostics().rows
    assert row.formal_conclusion == "NOT_ESTABLISHED"
    assert len(warmups) == 1
    if case in ("c04", "c05", "c07"):
        assert len(submissions) == 1 and row.gc2a == "NOT_APPLICABLE"
        if case == "c07":
            assert row.link.warmup == "RETURNED"
            assert "warmup_accounting" in row.p01_gaps
            assert gateway._warmup._job is shared and not gateway._warmup.subscriptions
            assert row.facts.closure.resources == ()
        else:
            mid, = during
            assert mid.gc2a == mid.p01 == "UNKNOWN"
            assert "dispatch_in_flight" in mid.gc2a_gaps
            assert mid.link.submission.state == ("RESERVED" if case == "c04" else "HANDOFF_ENTERED")
            assert mid.link.submission.external_entry is (True if case == "c05" else None)
            assert mid.facts.closure.future_id is None
    else:
        assert not submissions and row.p01 == "NOT_APPLICABLE" and row.gc2a == "UNKNOWN"
        assert row.link.submission.state == "NOT_ENTERED" and not row.link.invoked
        assert "pending_identity" in row.gc2a_gaps
        if case == "c01":
            assert "failure_reconciliation" in row.coverage_gaps
            assert row.link.warmup == "RAISED_UNKNOWN"
        if case == "c02":
            assert during[0].link.collision and during[0].link.installed
            assert row.link.collision and row.link.shutdown == "NOT_ENTERED"
        if case == "c03":
            assert row.link.closed and not row.link.installed
            assert "normal_close" in row.gc2a_gaps
            assert "submission_exclusion" not in row.gc2a_gaps
        if case == "c06":
            assert "acquired_resources" in row.gc2a_gaps and row.facts.closure.resources
        if case == "c08":
            for _ in range(2):
                assert gateway._creation_conclusion_diagnostics().rows == (row,)
            assert gateway._closed and not submissions and len(warmups) == 1
            with pytest.raises(RuntimeError, match="host_closed"):
                gateway.begin_world("rain-harbor")
            assert len(gateway.creation_attempts()) == 1


@pytest.mark.parametrize("case", ["d01", "d02", "d03", "d04", "d05", "d06", "d07", "d08"])
def test_p417_diagnostic_isolation(case, exit_gate_gateway, monkeypatch, request):
    from concurrent.futures import Future

    gateway = exit_gate_gateway
    calls = []
    if case == "d02":
        from anchor_desktop import host

        package, trust, manager, saved = request.getfixturevalue("cold_creation_inputs")
        monkeypatch.setattr(gateway, "_trust_supplier", lambda: trust)
        monkeypatch.setattr(gateway, "_save_manager", lambda *args: manager)
        gateway.begin_restore(package.world_id, saved.save_id)
        first, = gateway.creation_attempts()
        session = first.submitted_future.result(timeout=10)

        def fail(instance, *args, **kwargs):
            calls.append(instance)
            raise ValueError("partial")

        try:
            monkeypatch.setattr(host.NewWorldSession, "__init__", fail)
            gateway.begin_world(package.world_id)
            _, second = gateway.creation_attempts()
            with pytest.raises(ValueError, match="partial"):
                second.submitted_future.result(timeout=10)
            # Drain the single test executor before inspecting its completion observations.
            gateway._executor.submit(lambda: None).result(timeout=5)
            rows = gateway._creation_conclusion_diagnostics().rows
            assert len(rows) == 2 and len(calls) == 1
            assert all(r.p01 == r.gc2a == "NOT_APPLICABLE" for r in rows)
            assert rows[0].facts.closure.result_id == id(session)
            assert ("session", id(calls[0])) in rows[1].facts.closure.resources
            assert rows[1].facts.failures and rows[1].facts.construction_failures
        finally:
            session.close()
        return

    occupied, finish = Event(), Event()

    def unrelated():
        occupied.set()
        assert finish.wait(10)

    if case == "d07":
        other = gateway._executor.submit(unrelated)
        try:
            assert occupied.wait(5)
            attempt = gateway._submit_creation(("new_world", "queued"), lambda a: calls.append(a))
            assert attempt.cancel()
            row, = gateway._creation_conclusion_diagnostics().rows
            assert not other.done() and not calls
            assert row.p01 == "CANDIDATE" and "queue_residual_custody" in row.p01_gaps
            assert row.completeness == "UNKNOWN"
        finally:
            finish.set()
        return

    future = Future()
    monkeypatch.setattr(gateway._executor, "submit", lambda fn: future)
    gateway.begin_world("rain-harbor")
    attempt, = gateway.creation_attempts()
    if case == "d01":
        assert attempt.cancel()
        gateway.close()
        assert gateway.creation_release_blockers() == ()
        row, = gateway._creation_conclusion_diagnostics().rows
        assert row.formal_conclusion == "NOT_ESTABLISHED"
        assert not gateway.creation_exit_ready() and gateway.creation_attempts() == (attempt,)
        return

    if case == "d05":
        monkeypatch.setattr(gateway._executor, "submit", lambda fn: Future())
        gateway.begin_world("rain-harbor")
        _, other = gateway.creation_attempts()
    if case == "d08":
        def forbidden(*args, **kwargs):
            pytest.fail("diagnostic invoked an effect")

        with monkeypatch.context() as patch:
            for obj, name in ((gateway, "close"), (gateway, "_authorize_relay_seal"),
                              (gateway._executor, "submit"), (gateway._executor, "shutdown"),
                              (future, "cancel"), (future, "add_done_callback"),
                              (gateway._warmup, "start"), (attempt, "cancel")):
                patch.setattr(obj, name, forbidden)
            before = attempt.execution_evidence, gateway.creation_release_blockers()
            one = gateway._creation_conclusion_diagnostics()
            assert one == gateway._creation_conclusion_diagnostics()
            assert (attempt.execution_evidence, gateway.creation_release_blockers()) == before
            assert not gateway.creation_exit_ready()
        return

    original = future.done

    def sample():
        assert not gateway._lock._is_owned() and not attempt._lock._is_owned()
        calls.append(1)
        if case == "d06":
            assert gateway._creation_conclusion_diagnostics().gaps == ("reentrant_observation",)
        if len(calls) == 2:
            if case == "d03":
                attempt.note("late_evidence")
            if case == "d04":
                monkeypatch.setattr(attempt, "_owner_id", "wrong")
            if case == "d05":
                other.note("late_evidence")
        if case == "d04" and len(calls) == 1:
            raise OSError("unavailable")
        return original()

    monkeypatch.setattr(future, "done", sample)
    if case == "d06":
        for lock in (gateway._lock, attempt._lock):
            with lock:
                blocked = gateway._creation_conclusion_diagnostics()
                assert blocked.gaps == ("reentrant_observation",) and not calls
    rows = gateway._creation_conclusion_diagnostics().rows
    assert len(calls) == 2
    row = rows[0]
    if case == "d03":
        assert row.validity == "STALE" and "attempt_facts" in row.stale_reasons
        assert ("late_evidence", None) not in row.facts.events
    elif case == "d04":
        assert "future_unavailable" in row.coverage_gaps
        assert row.validity == "CONFLICT" and "gateway_owner" in row.conflicts
        assert {"gateway_binding", "future_state"} <= set(row.stale_reasons)
    elif case == "d05":
        assert row.validity == "VALID" and rows[1].validity == "STALE"
    else:
        assert row.future_state == "PENDING"


@pytest.mark.parametrize("case", ["F01", "F02", "F03", "F04", "F05", "F06", "F07"])
def test_p418_continuation_validation(p415_view, monkeypatch, case):
    from dataclasses import replace

    gateway = p415_view.gateway
    with gateway._operation("incumbent", (), (), ("effect",)) as claim:
        gateway._run_stage(claim, "effect", lambda: None)
        with pytest.raises(BlockingIOError):
            gateway.close()
    before = gateway.creation_exit_ready()
    original = gateway._continuation_paths
    calls = []

    def read():
        paths = original()
        calls.append(paths)
        if case == "F06" and len(calls) == 1:
            nested = p415_view._responsibility_diagnostics()
            assert len(nested.rows) == 1 and nested.rows[0].validity == "UNKNOWN"
        if len(calls) == 2:
            if case == "F07":
                raise RuntimeError("second read failed")
            if case in ("F04", "F05"):
                return tuple(replace(p, eligibility="UNKNOWN",
                                     validity="CONFLICT" if case == "F05" else "VALID")
                             if p.stage == "executor_shutdown" else p for p in paths)
        return paths

    monkeypatch.setattr(gateway, "_continuation_paths", read)
    for obj, name in ((gateway, "close"), (gateway, "_authorize_relay_seal"),
                      (gateway._executor, "submit"), (gateway._executor, "shutdown")):
        monkeypatch.setattr(obj, name, lambda *a, **kw: pytest.fail("observation executed effect"))
    def observe():
        return {r.identity[-1]: r for r in p415_view._responsibility_diagnostics().rows
                if r.domain == "gateway_path"}

    paths = observe()
    row = paths["executor_shutdown"]
    assert len(calls) == 2
    if case == "F01":
        other = paths["view_close"]
        assert other.path_blocked == "BLOCKED" and other.obligation_blocked == "UNKNOWN"
    elif case == "F02":
        assert row.path_blocked == row.obligation_blocked == "BLOCKED"
        assert row.continuation_coverage == "EXCLUSIVE_PATH"
    elif case == "F03":
        missing = replace(row, original_owner=None)
        assert missing.continuing_bearer is None and missing.obligation_blocked == "UNKNOWN"
    elif case in ("F04", "F05"):
        assert row.validity == ("CONFLICT" if case == "F05" else "STALE")
        assert "path_changed" in row.stale and row.obligation_blocked == row.path_blocked == "UNKNOWN"
        assert ("path_binding" in row.conflicts) == (case == "F05")
        assert paths["view_close"].validity == "VALID"
    elif case == "F06":
        assert row.obligation_blocked == "BLOCKED"
    else:
        assert row.validity == row.obligation_blocked == "UNKNOWN"
        assert observe() == observe()
    assert gateway.creation_exit_ready() == before
