"""RF01: real application assembly, followed by hostile reuse at Runtime entry."""
from copy import copy, deepcopy
from dataclasses import replace
from threading import Barrier, Event, RLock, Thread, get_ident

import pytest

from anchor_desktop.host import _assemble_player_runtime
from cognitive_world.agent.registry import AgentRegistry
from cognitive_world.agent.runtime_agent import RuntimeAgent
from cognitive_world.core.world_state import WorldState
from cognitive_world.event.history import EventHistory
from cognitive_world.runtime.clock import SimulationClock
from cognitive_world.runtime.context import RuntimeContext, _PlayerSessionAdmission
from cognitive_world.runtime.runtime import SimulationRuntime
from cognitive_world.runtime.write_fence import RuntimeWriteFence
from test_runtime_session_authority import runtime, assert_invalid


def context():
    registry = AgentRegistry()
    registry.register(RuntimeAgent('actor', 'character'))
    return RuntimeContext(SimulationClock(), WorldState(), EventHistory(), agent_registry=registry)


def assemble(ctx=None, **kwargs):
    return _assemble_player_runtime(ctx or context(), player_id='player', actor_id='actor',
        allow_environment_provider_discovery=False, **kwargs)


def denied(rt):
    def state():
        world = rt.context.world_state
        return (dict(world.entities), dict(world.locations), dict(world.relationships),
                dict(world.facts), dict(world.environment), tuple(rt.context.event_history.get_events()))
    before = state()
    assert not rt.session_authority_snapshot()[1]
    with rt.write_fence.operation(), pytest.raises(PermissionError):
        with rt.player_session_commit_scope(rt.context.player_session, 'actor'):
            pytest.fail('unadmitted Runtime entered commit')
    assert state() == before


@pytest.mark.parametrize('variant', ['same_context', 'shallow_context', 'new_context',
    'shallow_binding', 'deep_binding', 'equal_binding', 'changed_id', 'new_fence'])
def test_old_description_never_admits_another_runtime(variant):
    old, binding = runtime()
    old.invalidate_player_session(reason='leave_world')
    if variant in {'same_context', 'new_fence'}:
        ctx = old.context
    elif variant == 'shallow_context':
        ctx = copy(old.context)
    else:
        ctx = context()
        ctx.player_session = (copy(binding) if variant == 'shallow_binding' else
            deepcopy(binding) if variant == 'deep_binding' else
            replace(binding) if variant == 'equal_binding' else
            replace(binding, session_id='different-session') if variant == 'changed_id' else binding)
    candidate = object.__new__(SimulationRuntime)
    with pytest.raises(PermissionError):
        SimulationRuntime.__init__(candidate, ctx, allow_environment_provider_discovery=False)
    assert candidate.write_fence is not old.write_fence
    denied(candidate)
    with pytest.raises(PermissionError): assemble(ctx)
    assert_invalid(old, binding)


def test_deep_context_is_not_a_transferable_runtime_capability():
    old, binding = runtime()
    old.invalidate_player_session(reason='leave_world')
    # Canonical Context holds non-copyable locks; copying the descriptive part
    # separately is covered above and never supplies admission.
    with pytest.raises(TypeError): deepcopy(old.context)
    assert_invalid(old, binding)


def test_fresh_application_admission_does_not_revive_old_runtime():
    old, binding = runtime()
    old.invalidate_player_session(reason='leave_world')
    fresh = assemble()
    assert fresh.context.player_session.session_id != binding.session_id
    assert fresh.session_authority_snapshot()[1:]==(True, frozenset(), False)
    with fresh.write_fence.operation(), fresh.player_session_commit_scope(fresh.context.player_session, 'actor'):
        pass
    assert_invalid(old, binding)


@pytest.fixture
def admissions(monkeypatch):
    # Observe actual composition issuance/consumption; never manufacture a receipt.
    records = []
    original = _PlayerSessionAdmission._consume
    def consume(admission, rt):
        records.append((admission, rt))
        return original(admission, rt)
    monkeypatch.setattr(_PlayerSessionAdmission, '_consume', consume)
    return records


def test_consumed_admission_rejects_copy_serialization_and_new_target(admissions):
    import pickle
    first = assemble()
    admission, target = admissions[0]
    assert target is first
    for operation in (copy, deepcopy, pickle.dumps):
        with pytest.raises(PermissionError): operation(admission)
    with pytest.raises(PermissionError): admission._consume(first)
    with pytest.raises(PermissionError):
        SimulationRuntime(context(), session_admission=admission, allow_environment_provider_discovery=False)
    assert first.session_authority_snapshot()[1]


def test_initialization_failure_burns_admission_and_fence_rebind_cannot_revive(monkeypatch, admissions):
    original = SimulationRuntime._initialize_runtime
    def fail(rt):
        assert not rt.session_authority_snapshot()[1]
        raise ValueError('dependency failed')
    monkeypatch.setattr(SimulationRuntime, '_initialize_runtime', fail)
    with pytest.raises(ValueError): assemble()
    admission, failed = admissions[0]
    denied(failed)
    failed.write_fence.bind_session_runtime(failed)
    monkeypatch.setattr(SimulationRuntime, '_initialize_runtime', original)
    with pytest.raises(PermissionError): failed.__post_init__(admission)
    for _ in range(2):
        with pytest.raises(PermissionError):
            SimulationRuntime(context(), session_admission=admission, allow_environment_provider_discovery=False)
    denied(failed)


def test_unconsumed_admission_is_exact_target_bound(monkeypatch):
    original = _PlayerSessionAdmission._consume
    captured = []
    def substitute(admission, target):
        impostor = object.__new__(SimulationRuntime)
        captured.append(impostor)
        with pytest.raises(PermissionError):
            SimulationRuntime.__init__(impostor, target.context, write_fence=target.write_fence,
                session_admission=admission, allow_environment_provider_discovery=False)
        return original(admission, target)
    monkeypatch.setattr(_PlayerSessionAdmission, '_consume', original)
    # A real application's newly issued admission is intercepted only to attempt
    # a wrong-target consume; that attempt burns it before the target can publish.
    def intercept(admission, target):
        monkeypatch.setattr(_PlayerSessionAdmission, '_consume', original)
        return substitute(admission, target)
    monkeypatch.setattr(_PlayerSessionAdmission, '_consume', intercept)
    with pytest.raises(PermissionError): assemble()
    denied(captured[0])


@pytest.mark.parametrize('fault', ['invalidate', 'actor_removed', 'binding_changed',
    'generation', 'recovery', 'fence', 'exception'])
def test_initialization_never_publishes_changed_or_failed_qualification(monkeypatch, admissions, fault):
    original = SimulationRuntime._initialize_runtime
    def initialize(rt):
        original(rt)
        assert not rt.session_authority_snapshot()[1]
        if fault == 'invalidate': rt.invalidate_player_session(reason='leave_world')
        elif fault == 'actor_removed': rt.context.agent_registry.remove('actor')
        elif fault == 'binding_changed': rt.context.player_session = replace(rt.context.player_session)
        elif fault == 'generation': rt.write_fence.freeze_and_advance()
        elif fault == 'recovery': rt.write_fence.mark_recovery_required()
        elif fault == 'fence': rt.write_fence = RuntimeWriteFence()
        else: raise ValueError('late initialization error')
    monkeypatch.setattr(SimulationRuntime, '_initialize_runtime', initialize)
    if fault == 'invalidate':
        with pytest.raises(PermissionError): assemble()
        rt = admissions[0][1]
        assert_invalid(rt, rt.context.player_session)
    else:
        with pytest.raises((PermissionError, ValueError)): assemble()
        rt = admissions[0][1]
        assert not rt.session_authority_snapshot()[1]
    assert not rt.context.event_history.get_events()
    with pytest.raises(PermissionError): rt.__post_init__()


def test_two_runtimes_cannot_consume_one_actual_admission_concurrently(admissions):
    first = assemble()
    admission, _ = admissions[0]
    barrier, outcomes = Barrier(3), []
    def compete():
        barrier.wait(timeout=3)
        try: SimulationRuntime(context(), session_admission=admission, allow_environment_provider_discovery=False)
        except PermissionError: outcomes.append('denied')
    threads = [Thread(target=compete) for _ in range(2)]
    for t in threads: t.start()
    barrier.wait(timeout=3)
    for t in threads:
        t.join(3)
        assert not t.is_alive()
    assert outcomes == ['denied', 'denied']
    assert first.session_authority_snapshot()[1]


def test_fake_admission_is_not_accepted():
    with pytest.raises(PermissionError):
        SimulationRuntime(context(), session_admission=True, allow_environment_provider_discovery=False)
    with pytest.raises(PermissionError):
        SimulationRuntime(context(), session_admission=object.__new__(_PlayerSessionAdmission),
                          allow_environment_provider_discovery=False)


def test_fresh_admission_race_has_at_most_one_exact_target(monkeypatch):
    original = _PlayerSessionAdmission._consume
    outcomes, threads = [], []
    def intercept(admission, target):
        monkeypatch.setattr(_PlayerSessionAdmission, '_consume', original)
        barrier = Barrier(3)
        def wrong_target():
            barrier.wait(timeout=3)
            try:
                SimulationRuntime(context(), session_admission=admission,
                                  allow_environment_provider_discovery=False)
            except PermissionError: outcomes.append('wrong denied')
            else: outcomes.append('wrong accepted')
        threads.extend(Thread(target=wrong_target) for _ in range(2))
        for thread in threads: thread.start()
        barrier.wait(timeout=3)
        return original(admission, target)
    monkeypatch.setattr(_PlayerSessionAdmission, '_consume', intercept)
    try:
        rt = assemble()
    except PermissionError:
        outcomes.append('target denied')
    else:
        outcomes.append('target accepted')
        with rt.write_fence.operation(), rt.player_session_commit_scope(rt.context.player_session, 'actor'): pass
    for thread in threads:
        thread.join(3)
        assert not thread.is_alive()
    assert outcomes.count('wrong denied') == 2
    assert 'wrong accepted' not in outcomes
    assert outcomes.count('target accepted') <= 1


@pytest.mark.parametrize('fail_publication', [False, True])
def test_restore_preserves_old_invalidation_and_never_reissues_old_qualification(monkeypatch, fail_publication):
    import test_runtime_reconstruction as support
    from cognitive_world.runtime.reconstruction import DependencyStrategy, RuntimeDependencyManifest
    from cognitive_world.runtime.recovery import ActiveRuntimeSlot, RestoreCoordinator, RuntimeRestoreError
    # The existing signed reconstruction fixture supplies trusted Actor rosters.
    # Both its source and staged assemblies use the actual application producer.
    def application(ctx, **kwargs):
        kwargs['allow_environment_provider_discovery'] = False
        return _assemble_player_runtime(ctx, player_id='player', actor_id='agent-a', **kwargs)
    monkeypatch.setattr(support, 'SimulationRuntime', application)
    trust, checkpoint, cognition, roster, manifest, fork, source = support._signed_inputs()
    binding = source.context.player_session
    source.invalidate_player_session(reason='leave_world')
    dependencies = RuntimeDependencyManifest(tuple(
        replace(item, strategy=DependencyStrategy.HOST) if item.role == 'player_session_policy' else item
        for item in support._dependency_manifest().resolutions))
    staged = support._stage(active_runtime=source, trust=trust, checkpoint=checkpoint,
        cognition_bytes=cognition, roster=roster, manifest=manifest, fork=fork, dependencies=dependencies)
    fresh = staged.runtime
    assert fresh.context.player_session.session_id != binding.session_id
    with pytest.raises(PermissionError): fresh.write_fence.capture()
    slot = ActiveRuntimeSlot(source)
    def fail(_): raise ValueError('pre-publication fault')
    coordinator = RestoreCoordinator(slot, pre_publish_hook=fail if fail_publication else None)
    generation = source.write_fence.restore_generation
    if fail_publication:
        with pytest.raises(RuntimeRestoreError): coordinator.activate(staged)
        assert slot.current is source and not source.write_fence.frozen
        assert source.write_fence.restore_generation == generation + 1
        with pytest.raises(PermissionError): fresh.write_fence.capture()
    else:
        assert coordinator.activate(staged) is fresh and slot.current is fresh
        assert source.write_fence.retired
        with fresh.write_fence.operation(), fresh.player_session_commit_scope(fresh.context.player_session, 'agent-a'): pass
    assert source.session_authority_snapshot()[1:] == (False, frozenset({'agent-a'}), False)
    with pytest.raises(PermissionError):
        with source.write_fence.operation(), source.player_session_commit_scope(binding, 'agent-a'): pass


def test_actor_and_fence_failure_cannot_leave_qualification(monkeypatch, admissions):
    invalid = context()
    invalid.agent_registry.remove('actor')
    with pytest.raises(PermissionError): assemble(invalid)
    assert invalid.player_session is None
    owner = assemble()
    with pytest.raises(PermissionError): assemble(write_fence=owner.write_fence)
    candidate = admissions[-1][1]
    assert not candidate.session_authority_snapshot()[1]
    denied(candidate)
    assert owner.session_authority_snapshot()[1]


def test_late_copied_task_cannot_adopt_new_runtime_qualification():
    from contextvars import copy_context
    old, binding = runtime()
    with old.write_fence.operation(): late = copy_context()
    old.invalidate_player_session(reason='application_close')
    fresh = assemble()
    def old_submit():
        with old.player_session_commit_scope(binding, 'actor'): pytest.fail('revived old Session')
    def new_submit():
        with fresh.player_session_commit_scope(fresh.context.player_session, 'actor'):
            pytest.fail('old permit adopted fresh Session')
    for submit in (old_submit, new_submit):
        with pytest.raises(PermissionError): late.run(submit)
    assert_invalid(old, binding)


def test_runtime_copy_and_dependency_reconstruction_cannot_transfer_qualification():
    old, binding = runtime()
    cloned = copy(old)
    with old.write_fence.operation(), pytest.raises(PermissionError):
        with cloned.player_session_commit_scope(binding, 'actor'): pass
    fresh_fence = RuntimeWriteFence()
    old.write_fence = fresh_fence
    fresh_fence.bind_session_runtime(old)
    with fresh_fence.operation(), pytest.raises(PermissionError):
        with old.player_session_commit_scope(binding, 'actor'): pass
    assert not old.context.event_history.get_events()


def test_external_invalidation_contends_with_initialization_on_the_actual_fence(monkeypatch):
    # Observe a failed nonblocking acquisition, not merely a notification before
    # the invalidation call. This is an RF01 initialization interleaving test;
    # it does not modify or replace the separately tracked F02 test.
    entered, contended, done = Event(), Event(), Event()
    fence = RuntimeWriteFence()
    owner = get_ident()
    class ObservedLock:
        def __init__(self): self.lock = RLock()
        def __enter__(self):
            if not self.lock.acquire(blocking=False):
                if get_ident() != owner: contended.set()
                self.lock.acquire()
            return self
        def __exit__(self, *error): self.lock.release()
    fence._lock = ObservedLock()
    original = SimulationRuntime._initialize_runtime
    outcomes, threads = [], []
    def initialize(rt):
        original(rt)
        def invalidate():
            entered.set()
            try: outcomes.append(rt.invalidate_player_session(reason='leave_world'))
            except BaseException as error: outcomes.append(error)
            finally: done.set()
        thread = Thread(target=invalidate)
        threads.append(thread)
        thread.start()
        assert entered.wait(3) and contended.wait(3)
        assert not done.is_set()
        assert not rt.session_authority_snapshot()[1]
    monkeypatch.setattr(SimulationRuntime, '_initialize_runtime', initialize)
    rt = assemble(write_fence=fence)
    assert done.wait(3)
    for thread in threads:
        thread.join(3)
        assert not thread.is_alive()
    # Initialization owned the Fence first; invalidation linearizes after it.
    # There was no published qualification during dependency construction, and
    # after formal invalidation no late Session commit can regain qualification.
    assert outcomes == ['effective']
    assert_invalid(rt, rt.context.player_session)
    assert not rt.context.event_history.get_events()
