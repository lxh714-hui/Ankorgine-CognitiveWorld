"""Stepwise execution preserves the exact live B3 action, never a host claim."""
from copy import deepcopy
from dataclasses import replace

import pytest

from cognitive_world.cognition.runtime import CognitionState
from cognitive_world.decision import AgentDecision
from cognitive_world.decision.autonomous import ActionCandidate
from cognitive_world.decision.context import DecisionContext
from cognitive_world.event import EventProcessor, EventHistory
from cognitive_world.resolution.action_flow import ActionResolutionFlow
from cognitive_world.resolution.causal import MethodBasedResolutionEngine
from cognitive_world.resolution.stepwise import StepwisePlanExecutor, StepProgressStatus
from cognitive_world.runtime.clock import SimulationClock
from test_causal_resolution_open_methods import _route_world


def state(world, history):
    return deepcopy((dict(world.entities), dict(world.locations), dict(world.environment),
                     dict(world.relationships), tuple(history.get_events())))


def unbound():
    candidate = ActionCandidate('oc04-route', 'agent-a', None, 'move', 'route-1',
        'walk through route 1', (), (), (), ('walk through route 1',),
        'No assumed outcome.', (), 0., 0., .5, (), 'content')
    return AgentDecision().propose_from_candidates(DecisionContext(CognitionState('agent-a')), (candidate,))


@pytest.mark.parametrize('entry', ['advance', '_advance'])
def test_original_unconfigured_oc04_rejects_before_resolution(entry, monkeypatch):
    world, clock, history = _route_world(), SimulationClock(1), EventHistory()
    processor = EventProcessor(world_state=world, event_history=history, simulation_clock=clock)
    flow = ActionResolutionFlow(MethodBasedResolutionEngine(world), world_state=world)
    executor = StepwisePlanExecutor(flow, processor, world)
    proposal = unbound()
    assert proposal.metadata.get('decision_schema_version') is None
    assert not hasattr(proposal, '_b3_source')
    before = state(world, history)
    def forbidden(*args, **kwargs): pytest.fail('unbound plan reached Resolution')
    monkeypatch.setattr(flow, 'execute_with_result', forbidden)
    with pytest.raises(PermissionError):
        getattr(executor, entry)(proposal, simulation_tick=clock.capture())
    assert state(world, history) == before
    assert processor.write_fence is None and processor.action_expectations is None
    assert proposal.runtime_write_permit is None


class OneAction:
    def __init__(self, target, steps=1): self.target, self.steps = target, steps
    def generate(self, situation):
        method = 'push open the door'
        return (ActionCandidate('oc04-open', situation.owner_id, None, 'Open', 'object:' + self.target,
            method, (), (), (), (method,) * self.steps, 'No assumed outcome.', (),
            0., 0., .5, (), 'content'),)


def host(*, locked=False, steps=1):
    from cognitive_world.core.persistence import HmacPersistenceTrust
    from test_save_restore_end_to_end import _live_runtime, _observe_door, DOOR_ID
    rt, cognition, memory = _live_runtime(HmacPersistenceTrust(b'oc04-source-test-key-material-000'), door_locked=locked)
    _observe_door(rt, 'oc04-observed')
    rt.agent_decision = AgentDecision(candidate_policy=OneAction(DOOR_ID, steps))
    executor = StepwisePlanExecutor(rt.agent_action_loop.action_resolution_flow,
                                    rt.event_processor, rt.context.world_state)
    return rt, memory, executor


def select(rt):
    from test_action_expectation import _selected
    return _selected(rt)[0]


@pytest.mark.parametrize('locked', [False, True])
def test_bound_exact_action_uses_real_b3_resolution_and_processor(locked):
    from test_save_restore_end_to_end import DOOR_ID
    rt, memory, executor = host(locked=locked)
    with rt.write_fence.operation():
        proposal = select(rt)
        before = proposal.parameters
        result = executor.advance(proposal, simulation_tick=rt.context.clock.capture())
        assert result.event is not None
        assert rt.context.event_history.get_event(result.event.id) == result.event
        assert result.event.metadata['action_proposal_id'] == proposal.proposal_id
        assert result.attempt.action_proposal_id == proposal.proposal_id
        assert result.attempt.parameters == before
        assert proposal.parameters == before
        assert result.progress.status is (StepProgressStatus.FAILED if locked else StepProgressStatus.COMPLETE)
        events, memories = tuple(rt.context.event_history.get_events()), memory.get_all_memories()
        assert executor.advance(proposal, progress=result.progress, simulation_tick=rt.context.clock.capture()) == result
        assert tuple(rt.context.event_history.get_events()) == events
        assert memory.get_all_memories() == memories
        rival = StepwisePlanExecutor(rt.agent_action_loop.action_resolution_flow,
                                      rt.event_processor, rt.context.world_state)
        with pytest.raises(PermissionError): rival.advance(proposal, simulation_tick=rt.context.clock.capture())
        assert tuple(rt.context.event_history.get_events()) == events
    assert rt.context.world_state.environment[DOOR_ID].is_open is (not locked)


@pytest.mark.parametrize('defect', ['no_fence', 'no_issuer', 'foreign_fence', 'foreign_issuer',
    'flow_issuer', 'owner', 'timeline', 'generation', 'tick', 'marker', 'payload',
    'selected', 'digest', 'legacy', 'progress'])
def test_partial_or_forged_source_has_no_effect(defect):
    from cognitive_world.runtime.write_fence import RuntimeWriteFence
    rt, memory, executor = host()
    other = host()[0] if defect == 'foreign_issuer' else None
    with rt.write_fence.operation():
        proposal = select(rt)
        before, memories = state(rt.context.world_state, rt.context.event_history), memory.get_all_memories()
        if defect == 'no_fence': rt.event_processor.write_fence = None
        elif defect == 'no_issuer': rt.event_processor.action_expectations = None
        elif defect == 'foreign_fence': rt.event_processor.write_fence = RuntimeWriteFence()
        elif defect == 'foreign_issuer':
            rt.event_processor.action_expectations = other.event_processor.action_expectations
        elif defect == 'flow_issuer': executor.action_resolution_flow.action_expectations = None
        elif defect == 'owner': proposal.agent_id = 'foreign-owner'
        elif defect == 'timeline':
            proposal._b3_source = replace(proposal._b3_source,
                binding=replace(proposal._b3_source.binding, timeline_id='sibling'))
        elif defect == 'generation': rt.write_fence.freeze_and_advance(); rt.write_fence.unfreeze()
        elif defect == 'tick': rt.context.clock.advance(1)
        elif defect == 'marker': proposal._metadata['decision_schema_version'] = True
        elif defect == 'payload': proposal._parameters['method'] = 'different'
        elif defect == 'selected': proposal._metadata['selected_candidate_id'] = 'different'
        elif defect == 'digest': proposal._metadata['selection_context_digest'] = '0'*64
        elif defect == 'legacy':
            proposal._metadata.pop('decision_schema_version')
            proposal._metadata['decision_trace'] = ({'candidate_id': 'host-plan', 'accepted': True},)
        progress = None
        if defect == 'progress':
            from cognitive_world.resolution.stepwise import StepwiseProgress, PlannedStep
            progress = StepwiseProgress(proposal.proposal_id, proposal.agent_id,
                                       (PlannedStep('push open the door', proposal.target_refs[0]),))
        with pytest.raises(PermissionError):
            executor.advance(proposal, progress=progress, simulation_tick=rt.context.clock.capture())
        assert state(rt.context.world_state, rt.context.event_history) == before
        assert memory.get_all_memories() == memories


def test_no_child_step_authority_is_created_for_multi_step_selection():
    rt, memory, executor = host(steps=2)
    with rt.write_fence.operation():
        proposal = select(rt)
        before, memories = state(rt.context.world_state, rt.context.event_history), memory.get_all_memories()
        with pytest.raises(PermissionError, match='separate contract'):
            executor.advance(proposal, simulation_tick=rt.context.clock.capture())
        assert state(rt.context.world_state, rt.context.event_history) == before
        assert memory.get_all_memories() == memories


def test_new_operation_cannot_resume_old_selection():
    rt, memory, executor = host()
    with rt.write_fence.operation(): proposal = select(rt)
    before, memories = state(rt.context.world_state, rt.context.event_history), memory.get_all_memories()
    with rt.write_fence.operation(), pytest.raises(PermissionError):
        executor.advance(proposal, simulation_tick=rt.context.clock.capture())
    assert state(rt.context.world_state, rt.context.event_history) == before
    assert memory.get_all_memories() == memories


@pytest.mark.parametrize('fork', [False, True])
def test_restored_pending_selection_is_history_not_execution_authority(tmp_path, fork):
    from cognitive_world.runtime.save_manager import SaveManager
    from cognitive_world.runtime.cold_restore import ColdRuntimePublisher
    from cognitive_world.runtime.recovery import RestoreCoordinator, ActiveRuntimeSlot
    from test_l1_instance import _save
    from test_save_restore_end_to_end import DoorRuntimeAssembler
    from test_runtime_reconstruction import _dependency_manifest
    rt, memory, _ = host()
    with rt.write_fence.operation(): proposal = select(rt)
    issuer = rt.event_processor.action_expectations
    agent = rt.context.agent_registry.get(proposal.agent_id)
    cognition = rt.cognition_context_provider(agent).cognition_container
    manager = SaveManager(tmp_path / 'saves', trust=rt.event_processor.persistence_trust)
    saved = _save(manager, rt, cognition, memory)
    assembler = DoorRuntimeAssembler(rt.event_processor.persistence_trust)
    if fork:
        restored = RestoreCoordinator(ActiveRuntimeSlot(rt)).activate(manager.stage_restore(
            saved.save_id, timeline_id=saved.timeline_id, active_runtime=rt, assembler=assembler,
            dependencies=_dependency_manifest(), new_timeline_id='oc04-child'))
    else:
        restored = ColdRuntimePublisher().activate(manager.stage_cold_resume(saved.save_id,
            timeline_id=saved.timeline_id, assembler=assembler,
            dependencies=_dependency_manifest())).current
    executor = StepwisePlanExecutor(restored.agent_action_loop.action_resolution_flow,
                                   restored.event_processor, restored.context.world_state)
    before = state(restored.context.world_state, restored.context.event_history)
    with restored.write_fence.operation(), pytest.raises(PermissionError):
        executor.advance(proposal, simulation_tick=restored.context.clock.capture())
    assert state(restored.context.world_state, restored.context.event_history) == before
    assert issuer is not restored.event_processor.action_expectations
    assert not restored.event_processor.action_expectations._source_permits
