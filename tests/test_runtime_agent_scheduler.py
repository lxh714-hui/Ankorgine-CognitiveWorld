import pytest

from cognitive_world.core.world_state import WorldState
from cognitive_world.runtime import AgentScheduler


def test_agent_can_be_scheduled_and_is_returned_when_due():
    scheduler = AgentScheduler()

    scheduler.schedule_agent("agent_001", execute_time=5)

    assert scheduler.get_due_agents(current_time=5) == ("agent_001",)
    assert scheduler.get_due_agents(current_time=5) == ()


def test_agent_not_yet_due_is_not_returned():
    scheduler = AgentScheduler()
    scheduler.schedule_agent("agent_001", execute_time=5)

    assert scheduler.get_due_agents(current_time=4) == ()
    assert scheduler.get_due_agents(current_time=5) == ("agent_001",)


def test_due_agents_are_returned_by_execution_time():
    scheduler = AgentScheduler()
    scheduler.schedule_agent("agent_later", execute_time=8)
    scheduler.schedule_agent("agent_earlier", execute_time=3)
    scheduler.schedule_agent("agent_same_time", execute_time=3)

    assert scheduler.get_due_agents(current_time=8) == (
        "agent_earlier",
        "agent_same_time",
        "agent_later",
    )


def test_scheduler_does_not_execute_agents_or_modify_world_state():
    scheduler = AgentScheduler()
    world_state = WorldState()
    before_entities = world_state.entities
    before_facts = world_state.facts

    scheduler.schedule_agent("agent_001", execute_time=1)
    due_agents = scheduler.get_due_agents(current_time=1)

    assert due_agents == ("agent_001",)
    assert world_state.entities == before_entities
    assert world_state.facts == before_facts
    assert not hasattr(scheduler, "agent_action_loop")


def test_standalone_agent_extraction_retains_duplicate_occurrences_without_coalescing():
    scheduler = AgentScheduler()
    scheduler.schedule_agent("same", 3)
    scheduler.schedule_agent("same", 2)
    assert scheduler.get_due_agents(3) == ("same", "same")
    old, new = scheduler.responsibility_evidence().admissions
    batch, = scheduler.responsibility_evidence().batches
    assert batch.retired and batch.invocation is None
    assert batch.items[0].admission is new
    assert batch.items[1].admission is old
    assert all(item.handoff == "STANDALONE" and item.selected_occurrence is None for item in batch.items)


@pytest.mark.parametrize("empty_first", [False, True])
def test_agent_extraction_replaces_caller_queue_without_mutating_it(empty_first):
    future = (2, "future")
    first = (1, "repeated")
    caller_queue = [future, first]
    scheduler = AgentScheduler(caller_queue)
    assert scheduler._scheduled_agents is caller_queue
    scheduler.schedule_agent("repeated", 1)
    second = caller_queue[-1]
    assert second == first and second is not first
    admissions = scheduler.responsibility_evidence().admissions

    if empty_first:
        assert scheduler.get_due_agents(0) == ()
        assert scheduler._scheduled_agents is not caller_queue
        assert scheduler._scheduled_agents == [future, first, second]

    assert scheduler.get_due_agents(1) == ("repeated", "repeated")
    remaining = scheduler._scheduled_agents
    assert remaining is not caller_queue and remaining == [future]
    assert caller_queue == [future, first, second]
    caller_queue[:] = [(2, "external")]
    assert scheduler.get_due_agents(2) == ("future",)
    assert scheduler._scheduled_agents is not remaining
    assert remaining == [future]
    assert caller_queue == [(2, "external")]
    assert scheduler.get_due_agents(2) == ()

    evidence = scheduler.responsibility_evidence()
    assert evidence.admissions == admissions
    first_batch, second_batch = evidence.batches
    first_item, second_item = first_batch.items
    assert first_item.admission is admissions[1]
    assert first_item.admission.scheduled is first
    assert second_item.admission is admissions[2]
    assert second_item.admission.scheduled is second
    assert second_batch.items[0].admission is admissions[0]
    assert evidence.queue_coverage == "TRACKED"


@pytest.mark.parametrize("removed_index", [0, 1])
def test_agent_caller_mutation_leaves_duplicate_occurrence_unknown(removed_index):
    repeated = (1, "agent")
    caller_queue = [repeated, repeated]
    scheduler = AgentScheduler(caller_queue)
    original = scheduler.responsibility_evidence().admissions
    assert scheduler.responsibility_evidence().queued == original

    assert caller_queue.pop(removed_index) is repeated
    pending = scheduler.responsibility_evidence()
    assert pending.queue_coverage == "UNKNOWN"
    assert pending.queued == ()
    assert pending.admissions == original

    assert scheduler.get_due_agents(1) == ("agent",)
    final = scheduler.responsibility_evidence()
    batch, = final.batches
    extracted, = batch.items
    unknown = extracted.admission
    assert final.admissions == (*original, unknown)
    assert unknown.occurrence not in {admission.occurrence for admission in original}
    assert unknown.scheduled is repeated
    assert unknown.source == unknown.publication == "UNKNOWN"
    assert batch.extraction == "RETURNED"
    assert caller_queue == [repeated]


@pytest.mark.parametrize("removed_index", [0, 1])
def test_agent_reinsertion_preserves_observed_ambiguity(removed_index):
    repeated = (1, "repeated")
    unrelated = (1, "unrelated")
    future = (2, "future")
    caller_queue = [repeated, repeated, unrelated, unrelated, future]
    scheduler = AgentScheduler(caller_queue)
    original = scheduler.responsibility_evidence().admissions

    removed = caller_queue.pop(removed_index)
    observed = scheduler.responsibility_evidence()
    assert observed.queue_coverage == "UNKNOWN"
    assert observed.queued == original[2:]
    caller_queue.insert(removed_index, removed)
    for _ in range(2):
        restored = scheduler.responsibility_evidence()
        assert restored.queue_coverage == "UNKNOWN"
        assert restored.queued == original[2:]
        assert restored.admissions == original

    assert scheduler.get_due_agents(1) == ("repeated", "repeated", "unrelated", "unrelated")
    evidence = scheduler.responsibility_evidence()
    first, = evidence.batches
    a, b, c, d = [item.admission for item in first.items]
    assert evidence.admissions == (*original, a, b)
    assert a is not b and a.scheduled is b.scheduled is repeated
    assert a.source == a.publication == b.source == b.publication == "UNKNOWN"
    assert c is original[2] and d is original[3]
    assert scheduler.get_due_agents(2) == ("future",)
    retained, later = scheduler.responsibility_evidence().batches
    assert retained == first
    assert later.items[0].admission is original[4]


@pytest.mark.parametrize("queue", [
    [], [(1, "npc")], [(5, "player")], [(0, "a"), (0, "a")],
    [(6, "npc"), (1, "npc"), (3, "player")],
])
@pytest.mark.parametrize("failure", [False, True])
def test_wp03_reaction_never_consumes_timed_work(queue, failure):
    from cognitive_world.runtime.scheduler import _Invocation, _consume_batch

    scheduler = AgentScheduler(queue)
    before = scheduler.responsibility_evidence()
    original = tuple(queue)
    invocation = _Invocation("world", 3)
    error = RuntimeError("decision")
    try:
        with _consume_batch(scheduler._reaction_batch("npc", 3, invocation)) as batch:
            with batch.effect(0, "AGENT_TURN", "npc"):
                if failure:
                    raise error
    except RuntimeError as caught:
        assert failure and caught is error
    evidence = scheduler.responsibility_evidence()
    assert scheduler._scheduled_agents is queue and tuple(queue) == original
    assert evidence.queued == before.queued
    assert evidence.admissions[:-1] == before.admissions
    reaction, = evidence.batches
    item, = reaction.items
    assert reaction.retired and reaction.invocation is invocation and reaction.tick == 3
    assert item.admission is evidence.admissions[-1]
    assert item.admission.source == "REACTION" and item.admission.scheduled == (3, "npc")
    assert (reaction.failure is not None) == failure
    assert scheduler.get_due_agents(3) == tuple(a for t, a in sorted(original) if t <= 3)
