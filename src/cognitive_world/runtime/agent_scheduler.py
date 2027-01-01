"""Time-based scheduling of Agent turns."""

from dataclasses import dataclass, field

from cognitive_world.runtime.scheduler import (
    _Batch, _DefaultQueue, _Invocation, _ScheduleHistory, _SchedulerEvidence,
    _SchedulerHistoryReceipt, _consume_batch,
)


@dataclass
class AgentScheduler:
    """Queue Agent identifiers until their scheduled turn time is due."""

    _scheduled_agents: list[tuple[int, str]] = field(default_factory=_DefaultQueue, repr=False)

    def __post_init__(self) -> None:
        caller_owned = type(self._scheduled_agents) is not _DefaultQueue
        if not caller_owned:
            self._scheduled_agents = []
        self._history = _ScheduleHistory(self._scheduled_agents, caller_owned=caller_owned)

    def schedule_agent(self, agent_id: str, execute_time: int) -> None:
        """Schedule an Agent identifier for a simulation time."""
        if not isinstance(agent_id, str):
            raise TypeError("agent_id must be a string")
        with self._history.lock:
            self._history.admit(self._scheduled_agents, (execute_time, agent_id))

    def _replace_queue(self, queue: list[tuple[int, str]]) -> None:
        self._scheduled_agents = queue

    def _extract(
        self, current_time: int, invocation: _Invocation | None = None,
    ) -> _Batch[tuple[int, str]] | None:
        with self._history.lock:
            return self._history.extract(
                self._scheduled_agents, current_time, lambda item: item[0],
                invocation, self._replace_queue,
            )

    def get_due_agents(self, current_time: int) -> tuple[str, ...]:
        """Remove and return Agent identifiers due by ``current_time``."""
        with _consume_batch(self._extract(current_time)) as batch:
            if batch is None:
                return ()
            due = tuple(item.admission.scheduled[1] for item in batch.items)
            for index in range(len(batch.items)):
                batch.update(index, disposition="HANDOFF", handoff="STANDALONE")
            return due

    def responsibility_evidence(self) -> _SchedulerEvidence[tuple[int, str]]:
        """Copy evidence for the exact scheduled Agent occurrences."""
        with self._history.lock:
            return self._history.snapshot(self._scheduled_agents)

    def retain_responsibility_history(self) -> _SchedulerHistoryReceipt[tuple[int, str]]:
        """Return an owner-issued receipt for an existing local custodian."""
        return self._history.retain_history(lambda: self._scheduled_agents)
