"""Dependency references for one simulation runtime instance."""

from dataclasses import dataclass
from enum import Enum
from threading import Lock

from cognitive_world.agent.registry import AgentRegistry
from cognitive_world.core.world_state import WorldState
from cognitive_world.event.history import EventHistory
from cognitive_world.runtime.agent_scheduler import AgentScheduler
from cognitive_world.runtime.clock import SimulationClock
from cognitive_world.runtime.scheduler import EventScheduler
from cognitive_world.observation.store import ObservationStore
from cognitive_world.safety.governance import UniversalSafetyGovernance


class PlayerMode(str, Enum):
    """Player presentation modes recognized by the trusted runtime binding."""

    ROLEPLAY = "roleplay"
    OBSERVER = "observer"
    DIRECTOR = "director"


@dataclass(frozen=True)
class PlayerSessionBinding:
    """Host-supplied identity and viewpoint binding for one runtime session.

    This contract does not authenticate a network user. The application host
    must populate it from its trusted session setup; absence means deny.
    """

    session_id: str
    player_id: str
    mode: PlayerMode
    controlled_agent_id: str | None = None
    observer_agent_id: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.session_id, str) or not self.session_id:
            raise ValueError("session_id must be a non-empty string")
        if not isinstance(self.player_id, str) or not self.player_id:
            raise ValueError("player_id must be a non-empty string")
        if not isinstance(self.mode, PlayerMode):
            raise TypeError("mode must be a PlayerMode")
        for name in ("controlled_agent_id", "observer_agent_id"):
            value = getattr(self, name)
            if value is not None and (not isinstance(value, str) or not value):
                raise ValueError(f"{name} must be non-empty when provided")
        if self.mode is PlayerMode.ROLEPLAY and not self.controlled_agent_id:
            raise ValueError("roleplay mode requires a controlled_agent_id")
        if self.mode is PlayerMode.OBSERVER and not self.observer_agent_id:
            raise ValueError("observer mode requires an observer_agent_id")


# Installation seal only; no Session validity state is kept outside Runtime.
_SESSION_ADMISSION_INSTALLATION = object()


class _PlayerSessionAdmission:
    """Non-transferable construction admission from trusted app composition.

    This is an in-process capability, not isolation from hostile Python code.
    """

    def __init__(self, runtime, context, fence, *, installation):
        if installation is not _SESSION_ADMISSION_INSTALLATION:
            raise PermissionError("trusted Session admission installation required")
        self._installation = installation
        self._runtime, self._context, self._fence = runtime, context, fence
        self._binding = context.player_session
        self._registry = context.agent_registry
        self._generation = fence.restore_generation
        self._used = False
        self._lock = Lock()

    def __copy__(self):
        raise PermissionError("Session admission cannot be copied")

    def __deepcopy__(self, memo):
        raise PermissionError("Session admission cannot be copied")

    def __reduce_ex__(self, protocol):
        raise PermissionError("Session admission cannot be serialized")

    def _consume(self, runtime):
        # Called under the target Fence. No callbacks or other Fence locks.
        # Failure burns the admission too; construction cannot retry it.
        if getattr(self, '_installation', None) is not _SESSION_ADMISSION_INSTALLATION:
            raise PermissionError("Session admission was not issued by trusted composition")
        with self._lock:
            if self._used:
                raise PermissionError("Session admission already consumed")
            self._used = True
            if (runtime is not self._runtime or runtime.context is not self._context
                    or runtime.write_fence is not self._fence
                    or runtime.context.player_session is not self._binding
                    or runtime.context.agent_registry is not self._registry
                    or runtime.write_fence.restore_generation != self._generation
                    or runtime.write_fence.recovery_required or runtime.write_fence.retired):
                raise PermissionError("Session admission does not match Runtime construction")
            binding = self._binding
            registry = runtime.context.agent_registry
            if type(binding) is not PlayerSessionBinding or registry is None:
                raise PermissionError("Session admission requires canonical Actor identity")
            actor_id = (binding.controlled_agent_id if binding.mode is PlayerMode.ROLEPLAY
                        else binding.observer_agent_id if binding.mode is PlayerMode.OBSERVER else None)
            actor = registry.get(actor_id) if actor_id else None
            if actor is None or not actor.character_id:
                raise PermissionError("Session admission Actor is not registered")
            return binding, actor.character_id, self._generation, registry


@dataclass(init=False)
class RuntimeContext:
    """Hold references to a runtime's clock, world records, and schedulers."""

    clock: SimulationClock
    world_state: WorldState
    event_history: EventHistory
    event_scheduler: EventScheduler | None = None
    agent_scheduler: AgentScheduler | None = None
    agent_registry: AgentRegistry | None = None
    observation_store: ObservationStore | None = None
    player_session: PlayerSessionBinding | None = None
    safety_governance: UniversalSafetyGovernance

    def __init__(
        self,
        clock: SimulationClock,
        world_state: WorldState,
        event_history: EventHistory,
        scheduler: EventScheduler | None = None,
        event_scheduler: EventScheduler | None = None,
        agent_scheduler: AgentScheduler | None = None,
        agent_registry: AgentRegistry | None = None,
        observation_store: ObservationStore | None = None,
        player_session: PlayerSessionBinding | None = None,
        safety_governance: UniversalSafetyGovernance | None = None,
    ) -> None:
        if (
            scheduler is not None
            and event_scheduler is not None
            and scheduler is not event_scheduler
        ):
            raise ValueError("scheduler and event_scheduler must reference the same object")
        self.clock = clock
        self.world_state = world_state
        self.event_history = event_history
        self.event_scheduler = event_scheduler if event_scheduler is not None else scheduler
        self.agent_scheduler = agent_scheduler
        self.agent_registry = agent_registry
        self.observation_store = observation_store
        if player_session is not None and not isinstance(
            player_session, PlayerSessionBinding
        ):
            raise TypeError("player_session must be a PlayerSessionBinding or None")
        self.player_session = player_session
        if safety_governance is None:
            safety_governance = UniversalSafetyGovernance()
        if not isinstance(safety_governance, UniversalSafetyGovernance):
            raise TypeError("safety_governance must be UniversalSafetyGovernance")
        safety_governance.bind_runtime(world_state, clock)
        self.safety_governance = safety_governance

    @property
    def scheduler(self) -> EventScheduler | None:
        """Compatibility alias for the EventScheduler reference."""
        return self.event_scheduler

    @scheduler.setter
    def scheduler(self, value: EventScheduler | None) -> None:
        self.event_scheduler = value
