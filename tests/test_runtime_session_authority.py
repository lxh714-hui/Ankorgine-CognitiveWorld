"""S1 only: Runtime authority and real Fence ordering, without S2 consumers."""
from contextlib import ExitStack
from threading import Barrier, Event, Thread

import pytest
from cognitive_world.runtime.failure_aggregate import FailureAggregate

from cognitive_world.runtime.context import PlayerMode, PlayerSessionBinding, RuntimeContext
from cognitive_world.runtime.runtime import SimulationRuntime
from cognitive_world.runtime.clock import SimulationClock
from cognitive_world.core.world_state import WorldState
from cognitive_world.event.history import EventHistory


def runtime():
    from anchor_desktop.host import _assemble_player_runtime
    from cognitive_world.agent.registry import AgentRegistry
    from cognitive_world.agent.runtime_agent import RuntimeAgent
    registry = AgentRegistry()
    registry.register(RuntimeAgent('actor', 'character'))
    rt = _assemble_player_runtime(RuntimeContext(SimulationClock(), WorldState(), EventHistory(),
        agent_registry=registry), player_id='player', actor_id='actor',
        allow_environment_provider_discovery=False)
    return rt, rt.context.player_session


def assert_invalid(rt, binding):
    canonical, valid, suspended, pending = rt.session_authority_snapshot()
    assert canonical is binding and not valid and suspended == {'actor'} and not pending
    with rt.write_fence.operation(), pytest.raises(PermissionError):
        with rt.player_session_commit_scope(binding, 'actor'):
            pytest.fail('invalid Session entered protected operation')


def test_idle_monotonic_and_generation_independent():
    rt, binding = runtime()
    generation = rt.write_fence.restore_generation
    assert rt.invalidate_player_session(reason='leave_world') == 'effective'
    assert rt.invalidate_player_session(reason='application_close') == 'effective'
    assert rt.write_fence.restore_generation == generation and not rt.write_fence.frozen
    rt.context.player_session = binding  # Replacing the dependency cannot revive authority.
    assert_invalid(rt, binding)
    rt.write_fence.freeze_and_advance(); rt.write_fence.unfreeze()
    assert_invalid(rt, binding)


@pytest.mark.parametrize('scopes', [('commit',), ('snapshot',), ('commit','commit'),
    ('snapshot','snapshot'), ('commit','snapshot'), ('snapshot','commit')])
@pytest.mark.parametrize('failure', ['none', 'ordinary', 'recovery'])
def test_outermost_scope_finalizes_without_losing_original_outcome(scopes, failure):
    rt, binding = runtime()
    fence = rt.write_fence
    original = RuntimeError('original operation failure')
    try:
        with fence.operation(), ExitStack() as stack:
            for scope in scopes:
                stack.enter_context(fence.commit_scope() if scope == 'commit' else fence.snapshot_scope())
            assert rt.invalidate_player_session(reason='leave_world') == 'pending'
            assert rt.invalidate_player_session(reason='leave_world') == 'pending'
            assert rt.session_authority_snapshot()[1:]==(True, frozenset(), True)
            if failure == 'recovery': fence.mark_recovery_required()
            if failure != 'none': raise original
    except RuntimeError as caught:
        assert caught is original
    else:
        assert failure == 'none'
    assert rt.session_authority_snapshot()[1:] == (False, frozenset({'actor'}), False)
    assert fence.recovery_required == (failure == 'recovery')
    if failure != 'recovery': assert_invalid(rt, binding)


def test_external_request_waits_for_scope_and_cannot_be_overtaken():
    rt, binding = runtime()
    entered, release, requested, done = Event(), Event(), Event(), Event()
    outcomes = []
    def commit():
        with rt.write_fence.operation(), rt.player_session_commit_scope(binding, 'actor'):
            entered.set()
            assert release.wait(3)
            outcomes.append('operation completed')
    def invalidate():
        requested.set()
        outcomes.append(rt.invalidate_player_session(reason='leave_world'))
        done.set()
    first = Thread(target=commit); second = Thread(target=invalidate)
    first.start(); assert entered.wait(3)
    second.start(); assert requested.wait(3)
    assert not done.is_set()
    release.set(); first.join(3); second.join(3)
    assert not first.is_alive() and not second.is_alive()
    assert outcomes == ['operation completed', 'effective']
    assert_invalid(rt, binding)


def test_concurrent_duplicates_have_one_terminal_state():
    rt, binding = runtime()
    barrier = Barrier(3); results = []
    def invalidate():
        barrier.wait(timeout=3)
        results.append(rt.invalidate_player_session(reason='application_close'))
    threads = [Thread(target=invalidate) for _ in range(2)]
    for thread in threads: thread.start()
    barrier.wait(timeout=3)
    for thread in threads:
        thread.join(3); assert not thread.is_alive()
    assert results == ['effective', 'effective']
    assert_invalid(rt, binding)


def test_pending_waits_for_outer_snapshot_and_external_duplicate():
    rt, binding = runtime()
    requested, done = Event(), Event()
    results = []
    def invalidate():
        requested.set()
        results.append(rt.invalidate_player_session(reason='application_close'))
        done.set()
    with rt.write_fence.operation(), rt.write_fence.snapshot_scope():
        with rt.write_fence.commit_scope():
            assert rt.invalidate_player_session(reason='leave_world') == 'pending'
        assert rt.session_authority_snapshot()[1:] == (True, frozenset(), True)
        thread = Thread(target=invalidate)
        thread.start(); assert requested.wait(3)
        assert not done.is_set()
    thread.join(3); assert not thread.is_alive()
    assert results == ['effective']
    assert_invalid(rt, binding)


def test_copied_old_context_cannot_reenter_session_scope():
    from contextvars import copy_context
    rt, binding = runtime()
    with rt.write_fence.operation():
        copied = copy_context()
    rt.invalidate_player_session(reason='leave_world')
    def submit():
        with rt.player_session_commit_scope(binding, 'actor'):
            pytest.fail('old context revived Session')
    with pytest.raises(PermissionError): copied.run(submit)


def test_invalid_reason_and_foreign_binding_cannot_change_authority():
    rt, binding = runtime()
    before = rt.session_authority_snapshot()
    with pytest.raises(ValueError): rt.invalidate_player_session(reason='task_timeout')
    foreign = PlayerSessionBinding(binding.session_id, binding.player_id, binding.mode, 'actor')
    with rt.write_fence.operation(), pytest.raises(PermissionError):
        with rt.player_session_commit_scope(foreign, 'actor'): pass
    assert rt.session_authority_snapshot() == before


@pytest.mark.parametrize('original_failure', [False, True])
def test_finalization_failure_preserves_both_errors_and_blocks_fence(monkeypatch, original_failure):
    rt, _ = runtime()
    original = RuntimeError('operation'); final = ValueError('finalization')
    def broken(): raise final
    monkeypatch.setattr(rt, '_finalize_session_invalidation', broken)
    with pytest.raises(FailureAggregate if original_failure else ValueError) as caught:
        with rt.write_fence.operation(), rt.write_fence.commit_scope():
            assert rt.invalidate_player_session(reason='leave_world') == 'pending'
            if original_failure: raise original
    if original_failure: assert caught.value.exceptions == (original, final)
    else: assert caught.value is final
    assert rt.write_fence.recovery_required
    assert rt.session_authority_snapshot()[3]


@pytest.mark.parametrize('invalidated', [False, True])
def test_f01_initialization_and_binding_are_one_shot(invalidated):
    rt, binding = runtime()
    assert rt.session_authority_snapshot()[1]
    if invalidated: rt.invalidate_player_session(reason='leave_world')
    before = rt.session_authority_snapshot()
    for _ in range(2):
        with pytest.raises(PermissionError, match='one-shot'): rt.__post_init__()
        rt.write_fence.bind_session_runtime(rt)
        assert rt.session_authority_snapshot() == before
    if invalidated: assert_invalid(rt, binding)
    else:
        with rt.write_fence.operation(), rt.player_session_commit_scope(binding, 'actor'): pass


def test_f01_foreign_runtime_cannot_occupy_fence():
    rt, binding = runtime()
    other, _ = runtime()
    with pytest.raises(PermissionError): rt.write_fence.bind_session_runtime(other)
    assert rt.write_fence._session_runtime is rt
    rt.invalidate_player_session(reason='leave_world')
    assert_invalid(rt, binding)


@pytest.mark.parametrize('invalidate_during_init', [False, True])
def test_f01_partial_initialization_failure_never_publishes_or_retries(monkeypatch, invalidate_during_init):
    captured = []
    original = ValueError('construction failed')
    def fail(rt):
        captured.append(rt)
        binding = rt.context.player_session
        assert not rt.session_authority_snapshot()[1]
        with rt.write_fence.operation(), pytest.raises(PermissionError):
            with rt.player_session_commit_scope(binding, 'actor'): pass
        if invalidate_during_init: rt.invalidate_player_session(reason='leave_world')
        raise original
    monkeypatch.setattr(SimulationRuntime, '_initialize_runtime', fail)
    with pytest.raises(ValueError) as caught: runtime()
    assert caught.value is original
    rt, = captured
    binding = rt.context.player_session
    before = rt.session_authority_snapshot()
    with pytest.raises(PermissionError): rt.__post_init__()
    rt.write_fence.bind_session_runtime(rt)
    assert rt.session_authority_snapshot() == before
    with rt.write_fence.operation(), pytest.raises(PermissionError):
        with rt.player_session_commit_scope(binding, 'actor'): pass
    if invalidate_during_init: assert_invalid(rt, binding)


def test_f01_reentrant_initialization_cannot_erase_pending_or_recovery():
    rt, binding = runtime()
    with rt.write_fence.operation(), rt.write_fence.commit_scope():
        assert rt.invalidate_player_session(reason='leave_world') == 'pending'
        with pytest.raises(PermissionError): rt.__post_init__()
        assert rt.session_authority_snapshot()[3]
        rt.write_fence.mark_recovery_required()
    before = rt.session_authority_snapshot()
    with pytest.raises(PermissionError): rt.__post_init__()
    rt.write_fence.bind_session_runtime(rt)
    assert rt.session_authority_snapshot() == before
    assert rt.write_fence.recovery_required
