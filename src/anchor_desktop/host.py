"""Application composition for new and signed cold-resumed world sessions.

Canonical state and capabilities stay inside CW; callers receive projections.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from threading import Lock
from types import TracebackType
from typing import NamedTuple
from uuid import uuid4
from weakref import ref

from cognitive_world.agent import AgentActionLoop, CognitionContext
from cognitive_world.agent.character import Character
from cognitive_world.agent.registry import AgentRegistry
from cognitive_world.agent.runtime_agent import RuntimeAgent
from cognitive_world.agent.turn import AgentTurn
from cognitive_world.cognition import CognitionContainer, MemoryStore
from cognitive_world.content.pipeline import ContentInstantiator, ContentRegistry, ContentValidator
from cognitive_world.core.persistence import PersistenceTrust
from cognitive_world.content.persistence import scenario_snapshot_codec
from cognitive_world.core.world_state import WorldState
from cognitive_world.decision.action_pipeline import ActionPipeline
from cognitive_world.decision.agent_decision import AgentDecision
from cognitive_world.decision.evidence_review import DeterministicLocalEvidenceReviewProvider
from cognitive_world.event.factory import SystemEventFactory
from cognitive_world.event.history import EventHistory
from cognitive_world.event.processor import EventProcessor
from cognitive_world.observation.store import ObservationStore
from cognitive_world.player.async_coordinator import PlayerInputTaskCoordinator
from cognitive_world.player.input_understanding import PlayerInputUnderstandingProvider
from cognitive_world.player.service import PlayerActionService
from cognitive_world.presentation.gateway import InMemoryChatOutputGateway
from cognitive_world.presentation.pipeline import PresentationPipeline
from cognitive_world.resolution.action_flow import ActionResolutionFlow
from cognitive_world.resolution.causal import MethodBasedResolutionEngine
from cognitive_world.runtime.agent_scheduler import AgentScheduler
from cognitive_world.runtime.cold_restore import ColdRuntimePublisher
from cognitive_world.runtime.clock import SimulationClock
from cognitive_world.runtime.conflict_opportunity import ConflictOpportunityScheduler
from cognitive_world.runtime.context import PlayerMode, PlayerSessionBinding, RuntimeContext
from cognitive_world.runtime.runtime import SimulationRuntime
from cognitive_world.runtime.reconstruction import (
    DependencyStrategy, RuntimeAssemblyInputs, RuntimeDependencyManifest,
    RuntimeDependencyResolution,
)
from cognitive_world.runtime.save_manager import SaveManager
from cognitive_world.runtime.scheduler import (
    EventScheduler, _RuntimeSchedulerHistory, _capture_runtime_scheduler_history,
)
from cognitive_world.runtime.write_fence import RuntimeWriteFence
from cognitive_world.runtime.creation_custody import (
    retain_creation_resource, creation_resource_effect,
    construct_creation_resource, creation_disposal_evidence, record_creation_failure,
    acquire_creation_resource, creation_construction, record_host_construction_failure,
    _creation_attempt_for_session,
)
from cognitive_world.safety.governance import UniversalSafetyGovernance
from cognitive_world.content.runtime import ScenarioRuntimeState

from .world_packages import WorldPackage


def _record_failed_host_cleanup(error, tasks, runtime):
    captured = record_host_construction_failure(error, record_creation_failure)
    try:
        if tasks is not None:
            with creation_disposal_evidence("task_coordinator", tasks, "close", primary=error):
                tasks.close()
        with creation_disposal_evidence("runtime", runtime, "freeze_writes", primary=error):
            runtime.freeze_writes()
    except BaseException as cleanup_error:
        # For a captured construction failure, the disposal boundary has
        # already retained the secondary error without using the failed recorder.
        if not captured:
            if not isinstance(cleanup_error, Exception):
                raise
            record_creation_failure(cleanup_error)


def _assemble_player_runtime(context, *, player_id, actor_id, **dependencies):
    """Trusted composition after package/roster validation of the player role.

    Input bindings never prove fresh qualification. Identity is created here;
    Runtime alone consumes admission and publishes its validity state.
    """
    from cognitive_world.runtime.context import (
        _PlayerSessionAdmission, _SESSION_ADMISSION_INSTALLATION,
    )
    if context.player_session is not None:
        raise PermissionError("new Session assembly cannot reuse an input binding")
    registry = context.agent_registry
    actor = registry.get(actor_id) if registry is not None else None
    if actor is None or not actor.character_id:
        raise PermissionError("trusted player role requires a registered Actor/Character")
    context.player_session = PlayerSessionBinding(
        f"player-session:{uuid4().hex}", player_id, PlayerMode.ROLEPLAY, actor_id,
    )
    if "write_fence" not in dependencies:
        dependencies["write_fence"] = RuntimeWriteFence()
    fence = dependencies["write_fence"]
    retain_creation_resource("fence", fence)
    retain_creation_resource("runtime_context", context)
    with creation_construction("runtime"):
        runtime = object.__new__(SimulationRuntime)
        retain_creation_resource("runtime", runtime)
        admission = _PlayerSessionAdmission(runtime, context, fence,
                                            installation=_SESSION_ADMISSION_INSTALLATION)
        SimulationRuntime.__init__(runtime, context, session_admission=admission, **dependencies)
    creation_resource_effect("runtime", "initialized",
                             (context.event_history.timeline_id, fence.restore_generation))
    return runtime


def _install_host_take(processor, policy, actors):
    """Trusted application composition only; no default actor scope or policy."""
    from cognitive_world.runtime.host_take import HostTakeService, _INSTALLATION_AUTHORITY
    if getattr(processor, 'host_take_service', None) is not None:
        raise PermissionError('Take installation is immutable for this Runtime')
    service = HostTakeService(processor, policy, frozenset(actors), installation=_INSTALLATION_AUTHORITY)
    processor.host_take_service = service
    return service


def _install_host_physical(runtime, policy, actors, operations):
    """Application composition: explicit finite Boolean scope; no default policy."""
    from cognitive_world.runtime.host_physical import HostPhysicalService, _INSTALLATION
    p = runtime.event_processor
    if getattr(p, 'host_physical_service', None) is not None:
        raise PermissionError('physical installation is immutable for this Runtime')
    service = HostPhysicalService(runtime, policy, frozenset(actors), frozenset(operations),
                                  installation=_INSTALLATION)
    p.host_physical_service = service
    return service


def _install_system_dialogue(runtime,recipients,notification_kinds):
    """Application-only finite system notification capability installation."""
    from cognitive_world.dialogue.source import SystemDialoguePrincipal, _SYSTEM_INSTALLATION
    from cognitive_world.dialogue.runtime import SystemNotificationHandler
    p=runtime.event_processor
    if p.system_dialogue_principal is not None:
        raise PermissionError('system Dialogue already installed')
    recipients=frozenset(recipients)
    if any(runtime.context.agent_registry.get(recipient) is None for recipient in recipients):
        raise PermissionError('system notification recipient is not registered')
    principal=SystemDialoguePrincipal(runtime,recipients,frozenset(notification_kinds),installation=_SYSTEM_INSTALLATION)
    p.system_dialogue_principal=principal
    p.register_handler('system_notification',SystemNotificationHandler())
    return principal


def _bind_observer(package, runtime, service):
    if (package.world_id, package.scenario_template_id, package.player_character_key) != (
            "rain-harbor", "harbor-visit", "traveler"):
        return
    session = runtime.context.player_session
    prefix, sep, role = session.controlled_agent_id.rpartition(":agent:")
    if sep and role == package.player_character_key:
        observer = runtime.context.agent_registry.get(prefix + ":agent:observer")
        if observer is not None and observer.character_id == prefix + ":character:observer":
            service._reaction_target = (runtime, session, observer)


class _SessionCloseSnapshot(NamedTuple):
    state: str
    coordinator_close: str
    runtime_freeze: str
    failure: BaseException | None
    traceback: TracebackType | None


@dataclass(frozen=True)
class _SessionSchedulerHistory:
    before_close: _RuntimeSchedulerHistory
    after_close: _RuntimeSchedulerHistory | None = None


@dataclass
class NewWorldSession:
    """Host-private authorities; never serialize this object to a client."""

    package: WorldPackage
    runtime: SimulationRuntime
    cognition: CognitionContainer
    memory_store: MemoryStore
    agent_contexts: tuple[CognitionContext, ...]
    player_service: PlayerActionService
    player_tasks: PlayerInputTaskCoordinator
    output: InMemoryChatOutputGateway

    _close_lock: Lock = field(default_factory=Lock, init=False, repr=False, compare=False)
    _close_state: str = field(default="NOT_STARTED", init=False, repr=False, compare=False)
    _coordinator_close: str = field(default="NOT_ENTERED", init=False, repr=False, compare=False)
    _runtime_freeze: str = field(default="NOT_ENTERED", init=False, repr=False, compare=False)
    _close_failure: BaseException | None = field(default=None, init=False, repr=False, compare=False)
    _close_traceback: TracebackType | None = field(default=None, init=False, repr=False, compare=False)
    _scheduler_history: _SessionSchedulerHistory | None = field(default=None, init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        self._scheduler_runtime = self.runtime
        attempt = _creation_attempt_for_session(self, self.runtime)
        self._scheduler_attempt = ref(attempt) if attempt is not None else None

    def _close_snapshot(self) -> _SessionCloseSnapshot:
        with self._close_lock:
            return _SessionCloseSnapshot(
                self._close_state, self._coordinator_close, self._runtime_freeze,
                self._close_failure, self._close_traceback,
            )

    def scheduler_history(self) -> _SessionSchedulerHistory | None:
        with self._close_lock:
            return self._scheduler_history

    def _capture_scheduler_history(self) -> _RuntimeSchedulerHistory:
        runtime = self._scheduler_runtime
        if self.runtime is runtime:
            evidence = _capture_runtime_scheduler_history(runtime)
            if self.runtime is runtime:
                return evidence
        return _RuntimeSchedulerHistory(None, None)

    def _retain_scheduler_history(self, history: _SessionSchedulerHistory) -> None:
        with self._close_lock:
            self._scheduler_history = history
        if self._scheduler_attempt is not None:
            attempt = self._scheduler_attempt()
            if attempt is not None:
                attempt._retain_scheduler_history(self, self._scheduler_runtime, history)

    def close(self) -> None:
        with self._close_lock:
            if self._close_state == "IN_PROGRESS":
                raise BlockingIOError("Session close is already in progress")
            if self._close_state == "RETURNED":
                return
            failure = self._close_failure
            if self._close_state == "NOT_STARTED":
                self._close_state = "IN_PROGRESS"
        if failure is not None:
            raise failure

        before_close = _RuntimeSchedulerHistory(None, None)
        try:
            before_close = self._capture_scheduler_history()
            self._retain_scheduler_history(_SessionSchedulerHistory(before_close))
        except BaseException:
            # A diagnostic failure cannot change Close or its effect ordering.
            pass

        raised_stage = None
        try:
            for stage, effect in (
                ("_coordinator_close", self.player_tasks.close),
                ("_runtime_freeze", self.runtime.freeze_writes),
            ):
                with self._close_lock:
                    setattr(self, stage, "ENTERED_PENDING")
                try:
                    effect()
                except BaseException:
                    raised_stage = stage
                    raise
                # If publication fails, retain ENTERED_PENDING. The effect
                # was entered, but its outcome was not safely published.
                with self._close_lock:
                    setattr(self, stage, "RETURNED")
            with self._close_lock:
                self._close_state = "RETURNED"
        except BaseException as error:
            with self._close_lock:
                self._close_failure = error
                self._close_traceback = error.__traceback__
                self._close_state = "FAILED"
                if raised_stage is not None:
                    setattr(self, raised_stage, "RAISED_UNKNOWN")
            raise
        finally:
            try:
                self._retain_scheduler_history(_SessionSchedulerHistory(
                    before_close, self._capture_scheduler_history(),
                ))
            except BaseException:
                # Keep the earlier receipt and the original Close outcome.
                pass


def _desktop_dependencies() -> RuntimeDependencyManifest:
    """State where the host obtains each executable, non-snapshot dependency."""
    host_roles = {
        "agent_character_catalog", "agent_runtime_metadata", "agent_scheduler_state",
        "event_scheduler_state", "event_handler_registry", "agent_decision_policy",
        "agent_action_loop_policy", "cognition_context_provider", "safety_policy",
        "observation_policy", "player_session_policy",
    }
    disabled = {"provider_policy", "content_expansion_policy"}
    roles = (
        "agent_character_catalog", "agent_runtime_metadata", "agent_scheduler_state",
        "event_scheduler_state", "event_handler_registry", "agent_decision_policy",
        "agent_action_loop_policy", "cognition_context_provider", "safety_policy",
        "observation_policy", "provider_policy", "conflict_scheduler_policy",
        "event_tree_policy", "content_expansion_policy", "player_session_policy",
    )
    return RuntimeDependencyManifest(tuple(
        RuntimeDependencyResolution(
            role,
            DependencyStrategy.HOST if role in host_roles else (
                DependencyStrategy.DISABLED if role in disabled else DependencyStrategy.REBUILT
            ),
            f"anchor-host:{role}",
        ) for role in roles
    ))


class _DesktopColdAssembler:
    def __init__(self, package: WorldPackage, trust: PersistenceTrust) -> None:
        self.package, self.trust = package, trust

    def assemble(self, inputs: RuntimeAssemblyInputs) -> SimulationRuntime:
        # Match the trusted package's declared player role against identities in
        # the signed WorldState and Agent roster; no character is invented.
        states = tuple(value for value in inputs.world_state.facts.values()
                       if type(value) is ScenarioRuntimeState)
        if (len(states) != 1 or states[0].world_id != self.package.world_id
                or states[0].template_id != self.package.scenario_template_id):
            raise PermissionError("saved world does not identify one trusted scenario instance")
        state = states[0]
        player_id = (f"{state.world_id}:{state.instance_id}:agent:"
                     f"{self.package.player_character_key}")
        expected = {entry.agent_id: entry.character_id for entry in inputs.expected_agents}
        if (expected.get(player_id) != f"{state.world_id}:{state.instance_id}:character:"
                f"{self.package.player_character_key}"):
            raise PermissionError("saved player identity differs from the trusted package")
        registry, observations = AgentRegistry(), ObservationStore()
        links = {item.agent_id: item for item in inputs.agent_links}
        for entry in inputs.expected_agents:
            link = links.get(entry.agent_id)
            if link is None or link.character_id != entry.character_id:
                raise PermissionError("saved Agent/Character link is incomplete")
            registry.register(RuntimeAgent(entry.agent_id, entry.character_id,
                                           goal_ids=list(link.goal_ids)))
        safety = UniversalSafetyGovernance()
        context = RuntimeContext(
            inputs.clock, inputs.world_state, inputs.event_history,
            event_scheduler=EventScheduler(), agent_scheduler=AgentScheduler(),
            agent_registry=registry, observation_store=observations,
            safety_governance=safety,
        )
        processor = EventProcessor(
            event_history=inputs.event_history, world_state=inputs.world_state,
            simulation_clock=inputs.clock, agent_registry=registry,
            observation_store=observations, persistence_trust=self.trust,
            persistence_codec=scenario_snapshot_codec(), write_fence=inputs.write_fence,
        )
        def cognition_context_for(agent: RuntimeAgent) -> CognitionContext:
            link = links[agent.agent_id]
            character = Character(
                link.character_id, link.agent_id, link.personality_id or "",
                list(link.memory_ids), list(link.belief_ids), link.emotion_id or "",
                goal_ids=list(link.goal_ids),
            )
            return CognitionContext.from_character(
                character, inputs.cognition, inputs.memory_store,
                observation_store=observations,
            )
        flow = ActionResolutionFlow(
            MethodBasedResolutionEngine(world_state=inputs.world_state),
            world_state=inputs.world_state, event_history=inputs.event_history,
            safety_governance=safety,
        )
        loop = AgentActionLoop(
            agent_turn=AgentTurn(write_fence=inputs.write_fence),
            action_resolution_flow=flow, safety_governance=safety,
            write_fence=inputs.write_fence,
        )
        return _assemble_player_runtime(
            context, player_id="local-player", actor_id=player_id, write_fence=inputs.write_fence,
            event_processor=processor, agent_action_loop=loop,
            cognition_context_provider=cognition_context_for,
            agent_decision=AgentDecision(),
            behavior_feedback=inputs.behavior_feedback,
            behavior_feedback_status=inputs.behavior_feedback_status,
            memory_revision_lineage=inputs.memory_revision_lineage,
            evidence_review_provider=DeterministicLocalEvidenceReviewProvider(),
            conflict_opportunity_scheduler=ConflictOpportunityScheduler(),
            allow_environment_provider_discovery=False,
            strict_dependency_binding=True,
        )


def resume_saved_world(
    package: WorldPackage, *, manager: SaveManager, save_id: str,
    timeline_id: str, trust: PersistenceTrust,
    input_understanding_provider: PlayerInputUnderstandingProvider | None = None,
    host_take_policy=None, host_take_actor_keys=(), take_policy=None,
    system_notification_recipient_keys=(), system_notification_kinds=(),
) -> NewWorldSession:
    """Resume the signed original Timeline and publish only after final validation."""
    if manager.trust is not trust:
        raise PermissionError("save manager and desktop host require the same trust root")
    retain_creation_resource("save_manager", manager)
    staged = manager.stage_cold_resume(
        save_id, timeline_id=timeline_id,
        assembler=_DesktopColdAssembler(package, trust),
        dependencies=_desktop_dependencies(),
    )
    publisher = retain_creation_resource("publisher", ColdRuntimePublisher())
    slot = publisher.activate(staged)
    creation_resource_effect("slot", "published", (staged, publisher))
    # Cold resume reads an existing Catalog; Slot publication is not a new
    # SaveManager Catalog commit and cannot be recorded as one.
    creation_resource_effect("save_manager", "checkpoint_selected", (save_id, timeline_id))
    runtime = slot.current
    context = runtime.context
    if system_notification_recipient_keys or system_notification_kinds:
        state, = (value for value in context.world_state.facts.values() if type(value) is ScenarioRuntimeState)
        _install_system_dialogue(runtime,
            tuple(f'{state.world_id}:{state.instance_id}:agent:{key}' for key in system_notification_recipient_keys),
            system_notification_kinds)
    if take_policy is not None:
        from cognitive_world.items.take import TakePolicy
        if type(take_policy) is not TakePolicy:
            raise TypeError('typed TakePolicy required')
        runtime.event_processor.take_policy = take_policy
    if host_take_policy is not None:
        from cognitive_world.items.take import TakePolicy
        if type(take_policy) is not TakePolicy:
            raise TypeError('explicit typed TakePolicy required for host Take')
        state, = (value for value in context.world_state.facts.values() if type(value) is ScenarioRuntimeState)
        _install_host_take(runtime.event_processor, host_take_policy,
            tuple(f'{state.world_id}:{state.instance_id}:agent:{key}' for key in host_take_actor_keys))
    elif host_take_actor_keys:
        raise PermissionError('Take actor scope requires an explicit host policy')
    output = construct_creation_resource("output", InMemoryChatOutputGateway, context)
    tasks = None
    try:
        service = construct_creation_resource("player_service", PlayerActionService,
            context, runtime.event_processor, ActionPipeline(),
            ActionResolutionFlow(
                MethodBasedResolutionEngine(world_state=context.world_state),
                world_state=context.world_state, event_history=context.event_history,
            ), output, world_id=package.world_id,
            input_understanding_provider=input_understanding_provider,
        )
        retain_creation_resource("service_presentation", service.presentation)
        # ObservationStore is intentionally transient. Obtain a new, authorized
        # observation of current nearby mechanisms through EventProcessor; do
        # not manufacture a past Observation from the signed history alone.
        player_location = context.world_state.locations.get(context.player_session.controlled_agent_id)
        presentation = PresentationPipeline.for_runtime(context, output)
        retain_creation_resource("presentation", presentation)
        for mechanism_id, mechanism in context.world_state.environment.items():
            location = getattr(mechanism, "interaction_location_id", None)
            if location is None:
                location = getattr(mechanism, "source_location_id", None)
            if location != player_location:
                continue
            event_id = f"resume-observation:{uuid4().hex}"
            runtime.event_processor.dispatch_with_evidence(SystemEventFactory().create(
                event_id=event_id, event_type="environment_state_observed",
                timestamp=str(context.clock.current_time),
                simulation_tick=context.clock.current_time,
                changes=[{"environment_id": mechanism_id}],
            ))
            presentation.publish_event(event_id)
        _bind_observer(package, runtime, service)
        tasks = construct_creation_resource("task_coordinator", PlayerInputTaskCoordinator, service)
        retain_creation_resource("task_executor", tasks._executor)
        agent_contexts = tuple(runtime.cognition_context_provider(agent)
                               for agent in context.agent_registry.all_agents())
        memory = agent_contexts[0].memory_store
        cognition = agent_contexts[0].cognition_container
        return construct_creation_resource("session", NewWorldSession, package, runtime, cognition, memory, agent_contexts,
                               service, tasks, output)
    except Exception as error:
        _record_failed_host_cleanup(error, tasks, runtime)
        raise


def start_new_world(
    package: WorldPackage, *, trust: PersistenceTrust,
    input_understanding_provider: PlayerInputUnderstandingProvider | None = None,
    host_take_policy=None, host_take_actor_keys=(), take_policy=None,
    system_notification_recipient_keys=(), system_notification_kinds=(),
) -> NewWorldSession:
    """Create a fresh Runtime from one validated package using existing authorities."""

    if type(package) is not WorldPackage:
        raise TypeError("a validated WorldPackage is required")
    if not callable(getattr(trust, "sign", None)) or not callable(getattr(trust, "verify", None)):
        raise TypeError("an explicit persistence trust root is required")
    safety = UniversalSafetyGovernance()
    registry = ContentRegistry(ContentValidator(safety))
    registry.register(package.proposal)
    world = acquire_creation_resource("world_state", WorldState)
    cognition = acquire_creation_resource("cognition", CognitionContainer)
    agents = acquire_creation_resource("agent_registry", AgentRegistry)
    observations = acquire_creation_resource("observation_store", ObservationStore)
    memory = acquire_creation_resource("memory_store", MemoryStore)
    history = acquire_creation_resource(
        "history", EventHistory, timeline_id=f"timeline:{package.world_id}:{uuid4().hex}",
    )
    clock = acquire_creation_resource("clock", SimulationClock)
    fence = acquire_creation_resource("fence", RuntimeWriteFence)
    scenario = registry.scenario(package.scenario_template_id)
    instance = ContentInstantiator(registry).instantiate(
        package.scenario_template_id, f"instance:{uuid4().hex}", package.world_id,
        world=world, cognition=cognition, agents=agents, clock=clock,
    )
    player_key_to_instance = dict(zip(
        (key for key, _, _ in scenario.characters), instance.characters,
    ))
    player_id = player_key_to_instance[package.player_character_key].agent_id
    context = RuntimeContext(
        clock, world, history, event_scheduler=EventScheduler(),
        agent_scheduler=AgentScheduler(), agent_registry=agents,
        observation_store=observations,
        safety_governance=safety,
    )
    processor = EventProcessor(
        event_history=history, world_state=world, simulation_clock=clock,
        agent_registry=agents, observation_store=observations,
        persistence_trust=trust, persistence_codec=scenario_snapshot_codec(),
        write_fence=fence,
    )
    agent_contexts = tuple(
        CognitionContext.from_character(
            ContentInstantiator.character_reference(character, cognition),
            cognition, memory, observation_store=observations,
        ) for character in instance.characters
    )
    for item in agent_contexts:
        item.bind_write_fence(fence)
    by_owner = {item.owner_id: item for item in agent_contexts}
    resolution = ActionResolutionFlow(
        MethodBasedResolutionEngine(world_state=world), world_state=world,
        event_history=history,
    )
    action_loop = AgentActionLoop(
        agent_turn=AgentTurn(write_fence=fence), action_resolution_flow=resolution,
        write_fence=fence,
    )
    runtime = _assemble_player_runtime(
        context, player_id="local-player", actor_id=player_id,
        write_fence=fence, event_processor=processor,
        agent_action_loop=action_loop,
        cognition_context_provider=lambda agent: by_owner[agent.agent_id],
        agent_decision=AgentDecision(),
        allow_environment_provider_discovery=False,
    )
    if system_notification_recipient_keys or system_notification_kinds:
        _install_system_dialogue(runtime,
            tuple(player_key_to_instance[key].agent_id for key in system_notification_recipient_keys),
            system_notification_kinds)
    if take_policy is not None:
        from cognitive_world.items.take import TakePolicy
        if type(take_policy) is not TakePolicy:
            raise TypeError('typed TakePolicy required')
        processor.take_policy = take_policy
    if host_take_policy is not None:
        from cognitive_world.items.take import TakePolicy
        if type(take_policy) is not TakePolicy:
            raise TypeError('explicit typed TakePolicy required for host Take')
        _install_host_take(processor, host_take_policy,
            tuple(player_key_to_instance[key].agent_id for key in host_take_actor_keys))
    elif host_take_actor_keys:
        raise PermissionError('Take actor scope requires an explicit host policy')
    # The package installs state before the first Event. Each initial mechanism
    # becomes a real processed Observation source, never a fabricated target.
    initial_event_ids: list[str] = []
    for location in instance.locations:
        for mechanism_id in location.mechanism_ids:
            event_id = f"initial-environment:{uuid4().hex}"
            processor.dispatch_with_evidence(SystemEventFactory().create(
                event_id=event_id,
                event_type="environment_state_observed", timestamp="0",
                simulation_tick=clock.current_time,
                changes=[{"environment_id": mechanism_id}],
            ))
            initial_event_ids.append(event_id)
    tasks = None
    try:
        runtime.start()
        output = construct_creation_resource("output", InMemoryChatOutputGateway, context)
        player_service = construct_creation_resource("player_service", PlayerActionService,
            context, processor, ActionPipeline(),
            ActionResolutionFlow(
                MethodBasedResolutionEngine(world_state=world), world_state=world,
                event_history=history,
            ), output, world_id=package.world_id,
            input_understanding_provider=input_understanding_provider,
        )
        retain_creation_resource("service_presentation", player_service.presentation)
        # Initial state reaches the desktop through the same observed-Event,
        # authorization and safety projection used by later committed facts.
        presentation = PresentationPipeline.for_runtime(context, output)
        retain_creation_resource("presentation", presentation)
        for event_id in initial_event_ids:
            presentation.publish_event(event_id)
        _bind_observer(package, runtime, player_service)
        tasks = construct_creation_resource("task_coordinator", PlayerInputTaskCoordinator, player_service)
        retain_creation_resource("task_executor", tasks._executor)
        return construct_creation_resource("session", NewWorldSession,
            package, runtime, cognition, memory, agent_contexts,
            player_service, tasks, output,
        )
    except Exception as error:
        _record_failed_host_cleanup(error, tasks, runtime)
        raise
