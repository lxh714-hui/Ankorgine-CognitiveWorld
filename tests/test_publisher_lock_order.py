"""Real staged publishers contend with the normal checkpoint lock path."""
import base64
from copy import deepcopy
import json
from threading import Event, Thread, current_thread, get_ident

import pytest

from cognitive_world.runtime.cold_restore import ColdRuntimeFactory, ColdRuntimePublisher
from cognitive_world.runtime.recovery import (
    ActiveRuntimeSlot, RestoreCoordinator, RestoreState, RuntimeRestoreError,
)
from cognitive_world.runtime.save_manager import SaveManager
from cognitive_world.runtime.scheduler import ScheduledEvent
from cognitive_world.core.persistence import PersistedValueCodec
from _trusted_event_support import make_system_event
from test_runtime_reconstruction import FakeTrust, _dependency_manifest, _signed_inputs, _stage
from test_save_restore_end_to_end import AGENT_ID, DoorRuntimeAssembler, _live_runtime


def test_p49_frozen_capture_never_waits_for_scheduler_lock(monkeypatch):
    trust, checkpoint, cognition, roster, manifest, fork, source = _signed_inputs()
    staged = _stage(active_runtime=source, trust=trust, checkpoint=checkpoint,
                    cognition_bytes=cognition, roster=roster, manifest=manifest, fork=fork)
    slot = ActiveRuntimeSlot(source)
    coordinator = RestoreCoordinator(slot)
    scheduler = source.context.scheduler
    event = ScheduledEvent(1, make_system_event(event_id="p49-before-freeze"))
    scheduler.schedule(event)
    locked = Event()
    release = Event()

    def hold_scheduler():
        with scheduler._history.lock:
            locked.set()
            release.wait(5)

    worker = Thread(target=hold_scheduler)
    freeze = source.write_fence._freeze_for_recovery

    def freeze_then_hold(authority):
        result = freeze(authority)
        worker.start()
        assert locked.wait(5)
        return result

    monkeypatch.setattr(source.write_fence, "_freeze_for_recovery", freeze_then_hold)
    try:
        assert coordinator.activate(staged) is staged.runtime
        assert worker.is_alive()
        retained, = slot.scheduler_history()
        assert retained.frozen.event.captured is None
        assert retained.frozen.event.coverage == "UNKNOWN"
        admission, = retained.before_freeze.event.observe().admissions
        assert admission.scheduled is event
    finally:
        release.set()
        if worker.ident is not None:
            worker.join(5)
    assert not worker.is_alive()


def test_different_candidate_can_activate_inside_validation(tmp_path, monkeypatch):
    _, first = _cold(tmp_path / "first")
    _, second = _cold(tmp_path / "second")
    original = ColdRuntimeFactory.validate
    calls = []
    slots = []
    def validate(candidate, *, activated):
        original(candidate, activated=activated)
        if candidate is first and not activated:
            calls.append(None)
            if len(calls) == 2:
                slots.append(ColdRuntimePublisher().activate(second))
    monkeypatch.setattr(ColdRuntimeFactory, "validate", staticmethod(validate))
    first_slot = ColdRuntimePublisher().activate(first)
    assert first_slot.current is first.runtime and first.runtime.running
    assert slots[0].current is second.runtime and second.runtime.running


class ObservedLock:
    """Keep real RLock semantics; observe actual contention, with bounded failure."""
    def __init__(self, lock, *, before=None, blocked=None):
        self.lock = lock
        self.before = before
        self.blocked = blocked
        self.owner = None
        self.depth = 0

    def __enter__(self):
        if self.before:
            self.before()
        if not self.lock.acquire(False):
            if self.blocked:
                self.blocked()
            assert self.lock.acquire(timeout=5), "lock acquisition timed out"
        self.owner = get_ident()
        self.depth += 1
        return self

    def __exit__(self, *exc):
        self.depth -= 1
        if not self.depth:
            self.owner = None
        self.lock.release()


@pytest.mark.parametrize("outcome", ["catch", "propagate", "error", "base"])
def test_reentrant_candidate_activation_rejected_without_effects(tmp_path, monkeypatch, outcome):
    _, stage = _cold(tmp_path)
    runtime = stage.runtime
    original = ColdRuntimeFactory.validate
    calls = []
    rejection = []
    failure = ValueError("validation") if outcome == "error" else KeyboardInterrupt("validation")
    def validate(candidate, *, activated):
        calls.append(activated)
        original(candidate, activated=activated)
        if len(calls) == 2:
            before = _effects(runtime, stage.trust, stage.codec)
            generation = runtime.write_fence.restore_generation
            try:
                ColdRuntimePublisher().activate(stage)
            except PermissionError as error:
                rejection.append(error)
            else:
                pytest.fail("nested activation accepted")
            _assert_effects(before, _effects(runtime, stage.trust, stage.codec), stage.codec)
            assert runtime.write_fence.restore_generation == generation
            assert not runtime.running
            if outcome == "propagate":
                raise rejection[0]
            if outcome in {"error", "base"}:
                raise failure
    monkeypatch.setattr(ColdRuntimeFactory, "validate", staticmethod(validate))
    if outcome == "catch":
        slot = ColdRuntimePublisher().activate(stage)
        assert slot.current is runtime and runtime.running
        with pytest.raises(PermissionError):
            ColdRuntimePublisher().activate(stage)
        assert runtime.running
    else:
        with pytest.raises(BaseException) as caught:
            ColdRuntimePublisher().activate(stage)
        assert caught.value is (rejection[0] if outcome == "propagate" else failure)
        assert runtime.write_fence._activation_owner is None
        monkeypatch.setattr(ColdRuntimeFactory, "validate", staticmethod(original))
        assert ColdRuntimePublisher().activate(stage).current is runtime
    assert len(rejection) == 1


def _thread(errors, function, name):
    def run():
        try:
            function()
        except BaseException as error:
            errors.append(error)
    thread = Thread(target=run, name=name, daemon=True)
    thread.start()
    return thread


def _join(thread):
    thread.join(7)
    assert not thread.is_alive(), thread.name


def _locks_released(runtime):
    errors = []
    def acquire():
        with runtime.write_fence._lock:
            with runtime.context.agent_registry.snapshot_scope():
                pass
    thread = _thread(errors, acquire, "third-thread-lock-check")
    _join(thread)
    assert not errors


def _cold(tmp_path):
    trust = FakeTrust()
    manager = SaveManager(tmp_path / "saves", trust=trust)
    runtime, cognition, memory = _live_runtime(trust)
    context = runtime.cognition_context_provider(runtime.context.agent_registry.get(AGENT_ID))
    saved = manager.create_manual_save(runtime=runtime, cognition=cognition,
                                       memory_store=memory, agent_contexts=(context,))
    stage = manager.stage_cold_resume(saved.save_id, timeline_id=saved.timeline_id,
                                     assembler=DoorRuntimeAssembler(trust),
                                     dependencies=_dependency_manifest())
    return manager, stage


def _effects(runtime, trust, codec):
    history = runtime.context.event_history
    with runtime.write_fence._lock, runtime.context.agent_registry.snapshot_scope() as registry:
        return {
            "world": runtime.context.world_state.export_persisted_snapshot(
                event_history=history, simulation_tick=runtime.context.clock.current_time,
                timeline_id=history.timeline_id, trust=trust, codec=codec),
            "events": deepcopy(history.get_events()),
            "records": deepcopy(history.export_persisted_records()),
            "history": codec.dumps(history.export_persisted_state()),
            "registry": registry,
        }


def _assert_effects(before, after, codec, *, initialization_sealed=False):
    for field in ("events", "records", "history", "registry"):
        assert after[field] == before[field], field
    assert len(after["events"]) == len(before["events"])
    assert len(after["records"]) == len(before["records"])
    if not initialization_sealed:
        assert after["world"] == before["world"]
        return
    # start() may already have sealed initialization before publication failed.
    # Preserve that legitimate effect; no other persisted body change is allowed.
    envelopes = [json.loads(value["world"].decode("utf-8")) for value in (before, after)]
    bodies = []
    for envelope in envelopes:
        bodies.append(codec.loads(base64.b64decode(envelope.pop("body"), validate=True)))
        envelope.pop("body_sha256")
        envelope.pop("signature")
    assert bodies[1]["initialization_sealed"] is True
    bodies[0]["initialization_sealed"] = True
    assert bodies[1] == bodies[0]
    assert envelopes[1] == envelopes[0]


def test_l01_two_publishers_and_real_checkpoint_do_not_invert_locks(tmp_path, monkeypatch):
    manager, stage = _cold(tmp_path)
    runtime = stage.runtime
    stop_calls = []
    original_stop = runtime.stop
    def stop():
        stop_calls.append(current_thread().name)
        original_stop()
    monkeypatch.setattr(runtime, "stop", stop)
    ready, resume, checkpoint_fence, checkpoint_continue, waiting = (Event() for _ in range(5))
    original_validate = ColdRuntimeFactory.validate
    def validate(candidate, *, activated):
        original_validate(candidate, activated=activated)
        if current_thread().name == "stale-publisher" and not activated:
            ready.set()
            assert resume.wait(5)
    monkeypatch.setattr(ColdRuntimeFactory, "validate", staticmethod(validate))
    def blocked():
        if current_thread().name == "stale-publisher":
            waiting.set()
    fence = ObservedLock(runtime.write_fence._lock, blocked=blocked)
    runtime.write_fence._lock = fence
    def before_registry():
        if current_thread().name == "checkpoint" and not checkpoint_fence.is_set():
            assert fence.owner == get_ident()
            checkpoint_fence.set()
            assert checkpoint_continue.wait(5)
    registry = ObservedLock(runtime.context.agent_registry._lock, before=before_registry)
    runtime.context.agent_registry._lock = registry
    stale_errors, checkpoint_errors = [], []
    stale = _thread(stale_errors, lambda: ColdRuntimePublisher().activate(stage), "stale-publisher")
    assert ready.wait(5)
    winner = ColdRuntimePublisher().activate(stage)
    assert winner.current is runtime
    before_world = runtime.context.world_state.export_persisted_snapshot(
        event_history=runtime.context.event_history, simulation_tick=runtime.context.clock.current_time,
        timeline_id=runtime.context.event_history.timeline_id, trust=stage.trust, codec=stage.codec)
    before_history = runtime.context.event_history.get_events()
    before_effects = _effects(runtime, stage.trust, stage.codec)
    saves = []
    def checkpoint():
        saves.append(manager.create_manual_save(runtime=runtime, cognition=stage.inputs.cognition,
                     memory_store=stage.inputs.memory_store, agent_contexts=()))
    check = _thread(checkpoint_errors, checkpoint, "checkpoint")
    try:
        assert checkpoint_fence.wait(5)
        resume.set()
        assert waiting.wait(5)  # Failed nonblocking acquire, not a scheduling guess.
        assert registry.owner != stale.ident
    finally:
        checkpoint_continue.set()
        resume.set()
        _join(check)
        _join(stale)
    assert not checkpoint_errors
    assert len(saves) == 1
    assert len(stale_errors) == 1 and isinstance(stale_errors[0], PermissionError)
    assert stop_calls == [], (stop_calls, runtime.running)
    assert winner.current is runtime and runtime.running
    assert not runtime.write_fence.frozen and not runtime.write_fence.staged_only
    assert not runtime.write_fence.retired
    assert winner.snapshot().publication_generation == 0
    assert runtime.context.event_history.get_events() == before_history
    assert runtime.context.world_state.export_persisted_snapshot(
        event_history=runtime.context.event_history, simulation_tick=runtime.context.clock.current_time,
        timeline_id=runtime.context.event_history.timeline_id, trust=stage.trust,
        codec=stage.codec) == before_world
    _assert_effects(before_effects, _effects(runtime, stage.trust, stage.codec), stage.codec)
    _locks_released(runtime)


@pytest.mark.parametrize("failure", [None, ValueError("start failed"), KeyboardInterrupt("stop")])
def test_cold_final_validation_order_reentry_and_exception_release(tmp_path, monkeypatch, failure):
    _, stage = _cold(tmp_path)
    runtime = stage.runtime
    before = _effects(runtime, stage.trust, stage.codec)
    generation = runtime.write_fence.restore_generation
    stop_calls = []
    original_stop = runtime.stop
    def stop():
        stop_calls.append(None)
        original_stop()
    monkeypatch.setattr(runtime, "stop", stop)
    fence = ObservedLock(runtime.write_fence._lock)
    runtime.write_fence._lock = fence
    runtime.context.agent_registry._lock = ObservedLock(
        runtime.context.agent_registry._lock,
        before=lambda: _require_fence(fence))
    original = ColdRuntimeFactory.validate
    calls = []
    def validate(candidate, *, activated):
        calls.append(activated)
        original(candidate, activated=activated)
    monkeypatch.setattr(ColdRuntimeFactory, "validate", staticmethod(validate))
    # Initial validation also reads Registry outside the final publication scope.
    runtime.context.agent_registry._lock.before = lambda: (
        _require_fence(fence) if len(calls) > 1 else None)
    start = runtime.start
    def starting():
        with runtime.write_fence._lock, runtime.context.agent_registry.snapshot_scope():
            if failure is not None:
                raise failure
        start()
    monkeypatch.setattr(runtime, "start", starting)
    publisher = ColdRuntimePublisher()
    if failure is None:
        slot = publisher.activate(stage)
        assert slot.current is runtime and runtime.running
        assert publisher._published
        assert stop_calls == []
        assert calls == [False, False, True]
    else:
        with pytest.raises(type(failure)) as caught:
            publisher.activate(stage)
        assert caught.value is failure
        assert calls == [False, False]
        assert runtime.write_fence.frozen and runtime.write_fence.staged_only
        assert not runtime.running
        assert not publisher._published and stop_calls == [None]
        assert runtime.write_fence.restore_generation == generation + 2
        _assert_effects(before, _effects(runtime, stage.trust, stage.codec), stage.codec)
    assert not runtime.write_fence.retired
    runtime.context.agent_registry._lock.before = None
    _locks_released(runtime)


def _require_fence(fence):
    assert fence.owner == get_ident(), "Registry acquired before candidate Fence"


def test_coordinator_final_scope_order_and_validation_sequence(monkeypatch):
    trust, checkpoint, cognition, roster, manifest, fork, source = _signed_inputs()
    stage = _stage(active_runtime=source, trust=trust, checkpoint=checkpoint,
                   cognition_bytes=cognition, roster=roster, manifest=manifest, fork=fork)
    runtime = stage.runtime
    assert runtime.write_fence is not source.write_fence
    assert runtime.context.agent_registry is not source.context.agent_registry
    fence = ObservedLock(runtime.write_fence._lock)
    runtime.write_fence._lock = fence
    coordinator = RestoreCoordinator(ActiveRuntimeSlot(source))
    original = coordinator._validate_staged
    calls = []
    final_ready = False
    runtime.context.agent_registry._lock = ObservedLock(
        runtime.context.agent_registry._lock,
        before=lambda: _require_fence(fence) if final_ready else None)
    def validate(candidate, active, *, activating=False):
        nonlocal final_ready
        calls.append(activating)
        if len(calls) >= 3:
            _require_fence(fence)
            with runtime.context.agent_registry.snapshot_scope():
                pass  # Real same-thread callback reentry remains supported.
        result = original(candidate, active, activating=activating)
        if len(calls) == 2:
            final_ready = True
        return result
    monkeypatch.setattr(coordinator, "_validate_staged", validate)
    assert coordinator.activate(stage) is runtime
    assert calls == [False, False, False, True, True]
    assert source.write_fence.retired
    _locks_released(runtime)


@pytest.mark.parametrize("point", ["start", "final_validation", "pointer_swap"])
def test_coordinator_failure_tree_and_locks_remain_intact(monkeypatch, point):
    trust, checkpoint, cognition, roster, manifest, fork, source = _signed_inputs()
    stage = _stage(active_runtime=source, trust=trust, checkpoint=checkpoint,
                   cognition_bytes=cognition, roster=roster, manifest=manifest, fork=fork)
    runtime = stage.runtime
    slot = ActiveRuntimeSlot(source)
    coordinator = RestoreCoordinator(slot)
    codec = stage._codec or PersistedValueCodec()
    before = _effects(runtime, trust, codec)
    old_before = _effects(source, trust, codec)
    old_running = source.running
    generation = runtime.write_fence.restore_generation
    old_generation = source.write_fence.restore_generation
    failure = ValueError(point)
    def fail(*args, **kwargs):
        raise failure
    if point == "start":
        monkeypatch.setattr(runtime, "start", fail)
    elif point == "pointer_swap":
        monkeypatch.setattr(slot, "_publish", fail)
    else:
        original = coordinator._validate_staged
        calls = []
        def validate(*args, **kwargs):
            calls.append(None)
            if len(calls) == 3:
                raise failure
            return original(*args, **kwargs)
        monkeypatch.setattr(coordinator, "_validate_staged", validate)
    with pytest.raises(RuntimeRestoreError) as caught:
        coordinator.activate(stage)
    assert caught.value.__cause__ is failure
    assert slot.current is source
    assert runtime.write_fence.frozen and runtime.write_fence.staged_only
    assert not runtime.running
    assert slot.snapshot().publication_generation == 0
    assert source.running is (old_running if point == "start" else False)
    assert not runtime.write_fence.retired
    _assert_effects(before, _effects(runtime, trust, codec), codec,
                    initialization_sealed=point == "pointer_swap")
    _assert_effects(old_before, _effects(source, trust, codec), codec)
    assert runtime.write_fence.restore_generation == generation + (0 if point == "final_validation" else 2)
    assert source.write_fence.restore_generation == old_generation + (2 if point == "pointer_swap" else 1)
    if point == "start":
        assert coordinator.state is RestoreState.ACTIVE
        assert not source.write_fence.frozen and not source.write_fence.retired
    else:
        assert coordinator.state is RestoreState.RECOVERY_REQUIRED
        assert source.write_fence.frozen
        assert source.write_fence.retired is (point == "pointer_swap")
    _locks_released(runtime)
    _locks_released(source)


@pytest.mark.parametrize("failure_type", [ValueError, KeyboardInterrupt])
@pytest.mark.parametrize("point", ["after_start", "activated_validation"])
def test_unpublished_started_candidate_is_still_cleaned(tmp_path, monkeypatch, failure_type, point):
    _, stage = _cold(tmp_path)
    runtime = stage.runtime
    before = _effects(runtime, stage.trust, stage.codec)
    failure = failure_type(point)
    stopped = []
    original_start, original_stop = runtime.start, runtime.stop
    def stop():
        stopped.append(runtime.running)
        original_stop()
    monkeypatch.setattr(runtime, "stop", stop)
    if point == "after_start":
        def start():
            original_start()
            raise failure
        monkeypatch.setattr(runtime, "start", start)
    else:
        original_validate = ColdRuntimeFactory.validate
        def validate(candidate, *, activated):
            original_validate(candidate, activated=activated)
            if activated:
                raise failure
        monkeypatch.setattr(ColdRuntimeFactory, "validate", staticmethod(validate))
    publisher = ColdRuntimePublisher()
    with pytest.raises(failure_type) as caught:
        publisher.activate(stage)
    assert caught.value is failure
    assert stopped == [True] and not runtime.running and not publisher._published
    assert runtime.write_fence.frozen and runtime.write_fence.staged_only
    assert not runtime.write_fence.retired
    _assert_effects(before, _effects(runtime, stage.trust, stage.codec), stage.codec,
                    initialization_sealed=True)
    # Failed activation advanced the generation. Another Publisher cannot start
    # this old stage while the first invocation finishes its owned cleanup.
    with pytest.raises(PermissionError):
        ColdRuntimePublisher().activate(stage)
    assert stopped == [True]
    _locks_released(runtime)
