"""Test application wiring for real current NPC selections, not an exemption."""
from uuid import uuid4
from cognitive_world.agent import AgentActionLoop, CognitionContext, Character
from cognitive_world.cognition import CognitionContainer, MemoryStore
from cognitive_world.cognition.action_expectation import selection_scope
from cognitive_world.cognition.runtime import CognitionState
from cognitive_world.decision import AgentDecision, ActionPipeline
from cognitive_world.decision.autonomous import ActionCandidate
from cognitive_world.decision.context import DecisionContext
from cognitive_world.decision.attempt import Attempt
from cognitive_world.resolution.action_flow import ActionResolutionFlow
from cognitive_world.runtime.context import RuntimeContext
from cognitive_world.runtime.runtime import SimulationRuntime


class SelectedResultFlow:
    def __init__(self, runtime, engine):
        self.runtime = runtime
        self.resolution_engine = engine

    def controlled(self, engine):
        return SelectedResultFlow(self.runtime, engine)

    def execute(self, attempt, **kwargs):
        result, event = self.execute_with_result(attempt, **kwargs)
        if event is None:
            raise ValueError('unresolved')
        return event

    def execute_with_result(self, attempt, *, simulation_tick, **kwargs):
        rt = self.runtime
        params = attempt.parameters
        candidate = ActionCandidate(uuid4().hex, attempt.agent_id, None, attempt.action_type,
            attempt.target_refs[0] if attempt.target_refs else None, params['method'],
            tuple(params.get('tools', ())), (), (), (), 'No outcome is presumed.', (),
            0., 0., 1., (), 'result-boundary-test')
        issuer = rt.event_processor.action_expectations
        with selection_scope(issuer):
            proposal = AgentDecision().propose_from_candidates(
                DecisionContext(CognitionState(attempt.agent_id)), (candidate,))
        selected = ActionPipeline().create_attempt(proposal)
        # Preserve the requested test Attempt identity without changing any
        # signed selected execution field or copying another source receipt.
        selected = Attempt(attempt.id, selected.agent_id, selected.action_proposal_id,
            selected.action_type, selected.target_refs, selected.parameters, selected.metadata,
            intent_id=selected.intent_id, initiator_id=selected.initiator_id)
        flow = ActionResolutionFlow(self.resolution_engine, action_expectations=issuer,
            world_state=rt.context.world_state, event_history=rt.context.event_history)
        return flow.execute_with_result(selected, action_proposal=proposal, simulation_tick=simulation_tick)


def assemble_result_runtime(world, clock, history, store, fence, processor, registry, engine):
    cognition, memory = CognitionContainer(), MemoryStore()
    cognition.bind_write_fence(fence)
    memory.bind_write_fence(fence)
    def provide(agent):
        return CognitionContext.from_character(
            Character(agent.character_id, agent.agent_id, ''), cognition, memory, observation_store=store)
    rt = SimulationRuntime(RuntimeContext(clock, world, history, agent_registry=registry, observation_store=store),
        write_fence=fence, event_processor=processor, agent_action_loop=AgentActionLoop(),
        cognition_context_provider=provide, allow_environment_provider_discovery=False)
    return SelectedResultFlow(rt, engine)
