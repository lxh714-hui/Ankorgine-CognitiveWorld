"""Bounded one-step-at-a-time execution for open-ended plans."""

from dataclasses import dataclass, field, replace
from enum import Enum
import hmac
import secrets

from cognitive_world.agent.cognition_context import CognitionContext
from cognitive_world.core.event import Event
from cognitive_world.core.world_state import WorldState
from cognitive_world.cognition.runtime import CognitiveRuntime
from cognitive_world.decision.action_proposal import ActionProposal
from cognitive_world.decision.attempt import Attempt
from cognitive_world.event.processor import EventProcessor
from cognitive_world.observation.observable import FactScalar
from cognitive_world.resolution.action_flow import ActionResolutionFlow
from cognitive_world.resolution.causal import ActionInterpreter
from cognitive_world.runtime.clock import SimulationTime
from cognitive_world.safety.governance import UniversalSafetyGovernance


MAX_PLAN_STEPS = 5
_PROGRESS_KEY = secrets.token_bytes(32)


class StepProgressStatus(str, Enum):
    READY = "ready"
    WAITING_FOR_OBSERVATION = "waiting_for_observation"
    COMPLETE = "complete"
    FAILED = "failed"
    UNRESOLVED = "unresolved"


@dataclass(frozen=True)
class PlannedStep:
    method: str
    target: str | None = None
    condition: tuple[str, FactScalar, str | None] | None = None


@dataclass(frozen=True)
class StepwiseProgress:
    """Caller-carried immutable plan progress, never an authority to write."""

    proposal_id: str
    actor_id: str
    steps: tuple[PlannedStep, ...]
    next_step_index: int = 0
    completed_event_ids: tuple[str, ...] = ()
    last_event_id: str | None = None
    status: StepProgressStatus = StepProgressStatus.READY
    provider_calls_used: int = 0
    integrity_token: str = field(default="", repr=False, compare=False)
    runtime_binding: tuple[int, int, int] = field(default=(0, 0, 0), repr=False)
    proposal_fingerprint: str = field(default="", repr=False)


def _progress_payload(progress: StepwiseProgress) -> bytes:
    return repr((
        progress.proposal_id,
        progress.actor_id,
        progress.steps,
        progress.next_step_index,
        progress.completed_event_ids,
        progress.last_event_id,
        progress.status.value,
        progress.provider_calls_used,
        progress.runtime_binding,
        progress.proposal_fingerprint,
    )).encode("utf-8")


def _seal_progress(progress: StepwiseProgress) -> StepwiseProgress:
    token = hmac.digest(_PROGRESS_KEY, _progress_payload(progress), "sha256").hex()
    return replace(progress, integrity_token=token)


def _validate_progress(progress: StepwiseProgress) -> bool:
    if not isinstance(progress, StepwiseProgress) or not progress.integrity_token:
        return False
    try:
        expected = hmac.digest(_PROGRESS_KEY, _progress_payload(progress), "sha256").hex()
        return hmac.compare_digest(progress.integrity_token, expected)
    except (AttributeError, TypeError, ValueError):
        return False


@dataclass(frozen=True)
class StepwiseStepResult:
    progress: StepwiseProgress
    attempt: Attempt | None
    event: Event | None
    outcome: str


@dataclass
class StepwisePlanExecutor:
    """Execute the exact single action admitted by the current B3 source.

    Progress does not authorize derived steps or independent host plans.
    """

    action_resolution_flow: ActionResolutionFlow
    event_processor: EventProcessor
    world_state: WorldState
    interpreter: ActionInterpreter = field(default_factory=ActionInterpreter)
    maximum_steps: int = MAX_PLAN_STEPS
    cognitive_runtime: CognitiveRuntime | None = None
    safety_governance: UniversalSafetyGovernance | None = None
    _selection_results: dict[tuple[str, str], StepwiseStepResult] = field(default_factory=dict, init=False, repr=False)

    def __post_init__(self) -> None:
        if not 1 <= self.maximum_steps <= MAX_PLAN_STEPS:
            raise ValueError("maximum_steps must be within the trusted plan bound")
        if self.safety_governance is None:
            self.safety_governance = self.action_resolution_flow.safety_governance
        elif self.safety_governance is not self.action_resolution_flow.safety_governance:
            raise ValueError("StepwisePlanExecutor must share ActionResolutionFlow safety governance")
        self.action_resolution_flow.world_state = self.world_state
        self.action_resolution_flow.event_history = self.event_processor.event_history
        self.event_processor.world_state = self.world_state
        if self.cognitive_runtime is not None:
            self.cognitive_runtime._bind_observation_history(
                self.event_processor.event_history, codec=self.event_processor.persistence_codec,
                trust=self.event_processor.persistence_trust)
        if not isinstance(self.safety_governance, UniversalSafetyGovernance):
            raise RuntimeError("StepwisePlanExecutor has no valid safety governance")
        self.safety_governance.bind_world_state(self.world_state)

    def _require_execution_source(self, proposal, simulation_tick):
        from cognitive_world.cognition.action_expectation import ActionExpectationIssuer
        from cognitive_world.cognition.action_expectation_source import require_current_selection
        processor, flow = self.event_processor, self.action_resolution_flow
        issuer = processor.action_expectations
        if (type(issuer) is not ActionExpectationIssuer or processor.write_fence is not issuer.fence
                or flow.action_expectations is not issuer or flow.expectation_origin != "npc"
                or issuer.context.world_state is not self.world_state
                or processor.world_state is not self.world_state
                or issuer.history is not processor.event_history
                or issuer.clock is not processor.simulation_clock):
            raise PermissionError("Stepwise execution requires canonical current B3 provenance; host-plan authority is not installed")
        binding = require_current_selection(proposal, issuer=issuer)
        if (type(simulation_tick) is not SimulationTime or not simulation_tick.is_clock_issued()
                or simulation_tick.tick != issuer.clock.current_time
                or binding.issued_tick != simulation_tick.tick):
            raise PermissionError("Stepwise selection is not current at this tick")
        if type(self.interpreter) is not ActionInterpreter or self.interpreter.provider is not None:
            raise PermissionError("a bound Stepwise selection cannot be reinterpreted")
        return issuer

    def advance(
        self,
        proposal: ActionProposal,
        *,
        progress: StepwiseProgress | None = None,
        cognition_context: CognitionContext | None = None,
        simulation_tick: SimulationTime | None = None,
    ) -> StepwiseStepResult:
        """Submit one unchanged, currently bound action; never mint child authority.

        Unknown/independent host plans have no installed provenance contract.
        Historical progress is readable data, not a current execution grant.
        """
        if not isinstance(proposal, ActionProposal):
            raise TypeError("proposal must be an ActionProposal")
        issuer = self._require_execution_source(proposal, simulation_tick)
        with issuer.fence.commit_scope():
            self._require_execution_source(proposal, simulation_tick)
            fingerprint = self.interpreter.proposal_fingerprint(proposal, actor_id=proposal.agent_id)
            params = proposal.parameters
            raw_steps = params.get("steps", ())
            if (not isinstance(raw_steps, (tuple, list)) or len(raw_steps) != 1
                    or type(raw_steps[0]) is not str or raw_steps[0] != params.get("method")
                    or len(proposal.target_refs) != 1):
                raise PermissionError("derived or multi-step execution requires a separate contract; only the exact bound action is supported")
            steps = (PlannedStep(raw_steps[0], proposal.target_refs[0]),)
            if progress is not None:
                if (not _validate_progress(progress) or progress.runtime_binding != self._runtime_binding()
                        or progress.proposal_fingerprint != fingerprint
                        or progress.proposal_id != proposal.proposal_id
                        or progress.actor_id != proposal.agent_id or progress.steps != steps):
                    raise PermissionError("step progress is not intact for this exact selection and executor")
            key = (proposal.agent_id, proposal.proposal_id)
            cached = self._selection_results.get(key)
            if cached is not None:
                if progress is not None and progress != cached.progress:
                    raise PermissionError("step progress differs from the original execution result")
                if cached.progress.proposal_fingerprint != fingerprint:
                    raise PermissionError("selected plan changed after submission")
                if cached.event is not None:
                    history = self.event_processor.event_history
                    evidence = history.get_processing_evidence(cached.event.id)
                    status = history.get_processing_status(cached.event.id)
                    if (not cached.event.has_trusted_source("resolution")
                            or history.get_event(cached.event.id) != cached.event
                            or evidence is None or not evidence.has_trusted_source(cached.event)
                            or status is None or status.value != "complete"):
                        raise PermissionError("the original Stepwise result is not completely published; do not replay")
                return cached
            if progress is not None:
                raise PermissionError("historical or foreign progress cannot start current execution")
            from cognitive_world.decision.action_pipeline import ActionPipeline
            attempt = ActionPipeline(safety_governance=self.safety_governance).create_attempt(proposal)
            result, event = self.action_resolution_flow.execute_with_result(
                attempt, action_proposal=proposal, action_proposal_id=proposal.proposal_id,
                simulation_tick=simulation_tick)
            self._require_execution_source(proposal, simulation_tick)
            if event is not None:
                self.event_processor.dispatch_with_evidence(event)
            status = (StepProgressStatus.UNRESOLVED if event is None else
                      StepProgressStatus.COMPLETE if result.success else StepProgressStatus.FAILED)
            current = _seal_progress(StepwiseProgress(
                proposal.proposal_id, proposal.agent_id, steps,
                0 if event is None else 1, () if event is None else (event.id,),
                None if event is None else event.id, status,
                runtime_binding=self._runtime_binding(), proposal_fingerprint=fingerprint))
            output = StepwiseStepResult(current, attempt, event, result.outcome)
            # This process-local duplicate-result cache is not an authority.
            # Every access above revalidates the original current B3 source.
            self._selection_results[key] = output
            return output

    def _runtime_binding(self) -> tuple[int, int, int]:
        return (id(self), id(self.world_state), id(self.event_processor.event_history))

    def _advance(self, proposal, *, progress=None, cognition_context=None, simulation_tick=None):
        # Retain the old internal entry name without leaving an unchecked path.
        return self.advance(proposal, progress=progress, cognition_context=cognition_context,
                            simulation_tick=simulation_tick)
