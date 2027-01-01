"""Save publication failure evidence, without starting a Runtime or UI."""

from concurrent.futures import Future
from threading import RLock
from types import SimpleNamespace

import pytest

from anchor_desktop.product_gateway import DesktopProductGateway
from cognitive_world.core.persistence import HmacPersistenceTrust
from cognitive_world.runtime.save_manager import SaveCommittedError, SaveKind, SaveManager


@pytest.fixture
def publication(tmp_path):
    manager = SaveManager(tmp_path / "saves", trust=HmacPersistenceTrust(b"save-knowledge" * 4))
    # Exercise the publication/error boundary directly. These opaque resources
    # are not presented as a verified or restorable Runtime snapshot.
    bundle = SimpleNamespace(to_bytes=lambda: b"test-bundle", event_chain_head_sha256=None)

    def publish():
        return manager._publish_bundle(
            kind=SaveKind.MANUAL, world_bytes=b"test-world", cognitive_bytes=b"test-cognition",
            behavior_feedback_bytes=b"test-feedback", bundle=bundle, fork=None,
            parent_bundle_bytes=None, event_ids=(), timeline_id="test-timeline", tick=0,
            session_id="test-session", generation=0, name=None, replace_id=None,
        )

    return manager, publish


@pytest.mark.parametrize("failure_at", ["journal", "staging", "collection"])
def test_post_commit_failure_preserves_catalog_and_original_error(publication, monkeypatch, failure_at):
    manager, publish = publication
    original = OSError(failure_at)
    journal = manager._append_journal

    if failure_at == "journal":
        def fail(record):
            if record["phase"] == "COMMITTED":
                raise original
            journal(record)
        monkeypatch.setattr(manager, "_append_journal", fail)
    elif failure_at == "staging":
        def fail(path):
            raise original
        monkeypatch.setattr(manager, "_remove_tree", fail)
    else:
        def fail(records):
            raise original
        monkeypatch.setattr(manager, "_collect_unreferenced", fail)

    with pytest.raises(SaveCommittedError) as caught:
        publish()
    error = caught.value
    assert error.committed is True
    assert [save.save_id for save in manager.list_saves()] == [error.save_id]
    records = manager._load_catalog()["saves"]
    assert all(manager._blob_path(ref).is_file() for ref in records[error.save_id]["resource_ids"])
    if failure_at == "staging":
        assert error.__cause__.exceptions == (original, original)
        assert all(entry.traceback is not None for entry in error.__cause__.ordered_entries)
    else:
        assert error.__cause__ is original
    assert original.__traceback__ is not None


def test_combined_post_commit_failures_retain_both_identities_and_tracebacks(publication, monkeypatch):
    manager, publish = publication
    original, cleanup = OSError("journal"), PermissionError("staging cleanup")
    journal = manager._append_journal
    captured = {}

    def fail_journal(record):
        if record["phase"] == "COMMITTED":
            try:
                raise original
            except OSError as error:
                captured["original"] = error.__traceback__
                raise
        journal(record)

    def fail_cleanup(path):
        try:
            raise cleanup
        except PermissionError as error:
            captured["cleanup"] = error.__traceback__
            raise

    monkeypatch.setattr(manager, "_append_journal", fail_journal)
    monkeypatch.setattr(manager, "_remove_tree", fail_cleanup)
    with pytest.raises(SaveCommittedError) as caught:
        publish()
    error = caught.value
    assert error.committed and manager.list_saves()[0].save_id == error.save_id
    entries = error.__cause__.ordered_entries
    assert tuple(entry.exception for entry in entries) == (original, cleanup)
    # The retained traceback includes the publication/cleanup call sites as well
    # as the original raising frames, even if exceptions are later re-raised.
    for entry, key in zip(entries, ("original", "cleanup")):
        trace = entry.traceback
        while trace is not None and trace is not captured[key]:
            trace = trace.tb_next
        assert trace is captured[key]


def test_pre_commit_failure_does_not_claim_commit(publication, monkeypatch):
    manager, publish = publication
    original = OSError("catalog not published")
    before = manager.catalog_path.read_bytes()

    def fail(body):
        raise original

    monkeypatch.setattr(manager, "_write_catalog", fail)
    with pytest.raises(OSError) as caught:
        publish()
    assert caught.value is original
    assert not isinstance(caught.value, SaveCommittedError)
    assert manager.catalog_path.read_bytes() == before
    assert manager.list_saves() == ()


def test_pre_commit_cleanup_failure_keeps_existing_failure_chain(publication, monkeypatch):
    manager, publish = publication
    original, cleanup = OSError("catalog"), PermissionError("staging cleanup")

    def fail_catalog(body):
        raise original

    def fail_cleanup(path):
        raise cleanup

    monkeypatch.setattr(manager, "_write_catalog", fail_catalog)
    monkeypatch.setattr(manager, "_remove_tree", fail_cleanup)
    with pytest.raises(PermissionError) as caught:
        publish()
    assert caught.value is cleanup
    assert cleanup.__context__ is original
    assert manager.list_saves() == ()


def test_gateway_save_receives_combined_committed_failure_without_resubmission(
    publication, monkeypatch, tmp_path,
):
    manager, publish = publication
    original, cleanup = OSError("journal"), PermissionError("staging cleanup")
    journal = manager._append_journal
    submissions = []

    def fail_journal(record):
        if record["phase"] == "COMMITTED":
            raise original
        journal(record)

    def fail_cleanup(path):
        raise cleanup

    def submit(work):
        submissions.append(work)
        future = Future()
        try:
            future.set_result(work())
        except Exception as error:
            future.set_exception(error)
        return future

    monkeypatch.setattr(manager, "_append_journal", fail_journal)
    monkeypatch.setattr(manager, "_remove_tree", fail_cleanup)
    gateway = DesktopProductGateway(saves_root=tmp_path, trust_supplier=lambda: manager.trust)
    try:
        gateway._active = SimpleNamespace(package=SimpleNamespace(world_id="test-world"),
            runtime=None, cognition=None, memory_store=None, agent_contexts=())
        gateway._save_manager = lambda *args: SimpleNamespace(create_manual_save=lambda **kwargs: publish())
        monkeypatch.setattr(gateway._executor, "submit", submit)
        gateway.begin_save()
        for _ in range(3):
            status = gateway.save_status()
            assert status.state == "saved" and status.error_code == "maintenance_pending"
            assert status.save_id == manager.list_saves()[0].save_id
        assert len(submissions) == 1 and len(manager.list_saves()) == 1
        assert gateway._save.exception().__cause__.exceptions == (original, cleanup)
    finally:
        gateway._active = None  # The publication stub owns no live Session.
        gateway.close()


@pytest.mark.parametrize("committed", [False, True])
def test_gateway_polling_preserves_save_knowledge_without_retry(committed):
    gateway = object.__new__(DesktopProductGateway)
    gateway._lock = RLock()
    future = Future()
    error = SaveCommittedError("save-1", "save publication", "cleanup") if committed else OSError("before commit")
    future.set_exception(error)
    gateway._save = future

    def forbidden_retry(*args, **kwargs):
        pytest.fail("save status observation must not submit or retry a save")

    gateway._executor = SimpleNamespace(submit=forbidden_retry)
    gateway._save_manager = forbidden_retry
    for _ in range(3):
        status = gateway.save_status()
        assert status.state == ("saved" if committed else "failed")
        assert status.save_id == ("save-1" if committed else None)
        assert status.error_code == ("maintenance_pending" if committed else "OSError")
        assert gateway._save is future and future.exception() is error


@pytest.fixture
def fail_actual_unlock(monkeypatch):
    import os
    if os.name != "nt":
        pytest.skip("exercises the native Windows SaveManager unlock path")
    import msvcrt
    locking = msvcrt.locking
    failure = OSError("catalog unlock failed")
    observed = []

    def fail_once(fd, mode, length):
        result = locking(fd, mode, length)
        if mode == msvcrt.LK_UNLCK and not observed:
            # Release the real test lock before injecting the reported error,
            # so later inspection does not strand a test-owned OS lock.
            try:
                raise failure
            except OSError as error:
                observed.append(error.__traceback__)
                raise
        return result

    monkeypatch.setattr(msvcrt, "locking", fail_once)
    return failure, observed


@pytest.mark.parametrize("finalization", ["normal", "journal", "journal_and_staging"])
def test_actual_unlock_failure_preserves_committed_result(
    publication, fail_actual_unlock, monkeypatch, finalization,
):
    manager, publish = publication
    unlock, observed = fail_actual_unlock
    journal_error, cleanup_error = OSError("journal"), PermissionError("staging")
    original_journal = manager._append_journal
    committed_errors = []
    # Record each instance without replacing the exception class used by except.
    original_init = SaveCommittedError.__init__

    def remember_init(error, *args):
        original_init(error, *args)
        committed_errors.append(error)

    monkeypatch.setattr(SaveCommittedError, "__init__", remember_init)

    def fail_journal(record):
        if record["phase"] == "COMMITTED":
            raise journal_error
        original_journal(record)

    def fail_cleanup(path):
        raise cleanup_error

    if finalization != "normal":
        monkeypatch.setattr(manager, "_append_journal", fail_journal)
    if finalization == "journal_and_staging":
        monkeypatch.setattr(manager, "_remove_tree", fail_cleanup)

    with pytest.raises(SaveCommittedError) as caught:
        publish()
    error = caught.value
    assert error.committed and error.save_id == manager.list_saves()[0].save_id
    assert committed_errors == [error]  # no replacement/double wrapping
    assert len(observed) == 1
    if finalization == "normal":
        assert error.__cause__ is unlock
        unlock_trace = unlock.__traceback__
    else:
        entries = error.__cause__.ordered_entries
        assert [entry.role for entry in entries] == ["save_finalization", "catalog_lock_exit"]
        assert entries[1].exception is unlock
        unlock_trace = entries[1].traceback
        if finalization == "journal":
            assert entries[0].exception is journal_error
            assert entries[0].traceback is not None
        else:
            inner = entries[0].exception.ordered_entries
            assert [entry.exception for entry in inner] == [journal_error, cleanup_error]
            assert all(entry.traceback is not None for entry in inner)
    while unlock_trace is not None and unlock_trace is not observed[0]:
        unlock_trace = unlock_trace.tb_next
    assert unlock_trace is observed[0]
    gateway = object.__new__(DesktopProductGateway)
    gateway._lock, gateway._save = RLock(), Future()
    gateway._save.set_exception(error)
    gateway._executor = SimpleNamespace(submit=lambda *args: pytest.fail("unexpected resubmission"))
    for _ in range(3):
        status = gateway.save_status()
        assert (status.state, status.save_id, status.error_code) == (
            "saved", error.save_id, "maintenance_pending",
        )
        assert gateway._save.exception() is error
    assert len(manager.list_saves()) == 1


@pytest.mark.parametrize("historical_committed_cause", [False, True])
def test_actual_unlock_failure_before_commit_never_infers_success(
    publication, fail_actual_unlock, monkeypatch, historical_committed_cause,
):
    manager, publish = publication
    unlock, observed = fail_actual_unlock
    failure = OSError("catalog not published")
    before = manager.catalog_path.read_bytes()

    def fail_catalog(body):
        if historical_committed_cause:
            raise failure from SaveCommittedError("unrelated-save", "previous operation", "maintenance")
        raise failure

    monkeypatch.setattr(manager, "_write_catalog", fail_catalog)
    with pytest.raises(OSError) as caught:
        publish()
    assert caught.value is unlock and unlock.__context__ is failure
    assert observed and failure.__traceback__ is not None
    assert manager.catalog_path.read_bytes() == before and manager.list_saves() == ()
    gateway = object.__new__(DesktopProductGateway)
    gateway._lock, gateway._save = RLock(), Future()
    gateway._save.set_exception(unlock)
    assert gateway.save_status().state == "failed"
    assert gateway.save_status().save_id is None
