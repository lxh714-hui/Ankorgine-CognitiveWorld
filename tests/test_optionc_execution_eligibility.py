"""Current NPC effects cannot obtain eligibility through Legacy read paths."""
from copy import deepcopy
from dataclasses import replace
import json

import pytest

from cognitive_world.cognition.action_expectation_source import (
    SOURCE_TYPE, proposal_trace, require_current_selection,
)
from cognitive_world.decision import AgentDecision
from cognitive_world.decision.action_proposal import ActionProposal
from cognitive_world.decision.autonomous import CandidateEvaluation
from cognitive_world.decision.diagnostics import canonical
from cognitive_world.decision.selection_context import SelectionContext
from test_selection_context import selection, reseal


class NoReview:
    def decision_descriptor(self):
        return {'schema_id': 'closure-no-review', 'schema_version': 1, 'configuration': {}}
    def should_review(self, *args):
        return False


class InspectScores:
    def __init__(self, count): self.count = count
    def decision_descriptor(self):
        return {'schema_id': 'closure-inspect-scores', 'schema_version': 1,
                'configuration': {'factor_count': self.count, 'inspect_score': 1, 'defer_score': 0}}
    def evaluate(self, situation, candidates):
        return tuple(CandidateEvaluation(c.candidate_id, 1 if c.intent == 'Inspect' else 0,
            tuple((f'f{i}', 0) for i in range(self.count)), c.uncertainties) for c in candidates)


def scheduled_inspection(count=None):
    from cognitive_world.agent import RuntimeAgent
    from cognitive_world.agent.inspection import AutonomousInspectionService
    from cognitive_world.cognition import Goal
    from cognitive_world.cognition.personality import Personality
    from cognitive_world.observation.container_inspection import ContainerInspectionAuthority
    from test_autonomous_inspection import setup, exterior
    from test_container_inspection import Policy
    from test_runtime_content_commit_boundary import _signed_runtime
    rt, cognition, memory, _ = _signed_runtime()
    initial, *_ = setup()
    world, processor = rt.context.world_state, rt.event_processor
    for entity in initial.entities.values(): world.load_entity(entity)
    for key, value in initial.locations.items(): world.load_location(key, value)
    for relation in initial.relationships.values(): world.load_relationship(relation)
    world.load_environment_data('room', {'light_on': True})
    processor.agent_registry.register(RuntimeAgent('a', 'a', goal_ids=['inspect-goal']))
    with rt.write_fence.operation():
        cognition.add_personality(Personality('a'))
        cognition.add_goal(Goal('inspect-goal', 'a', 'inspect bag', .9, 'active'))
        exterior(processor)
    turn = rt.agent_action_loop.agent_turn
    rt.agent_action_loop.inspection_service = AutonomousInspectionService(processor, turn.cognitive_runtime)
    processor.container_inspection_authority = ContainerInspectionAuthority(processor, Policy())
    if count is not None:
        rt.agent_decision = AgentDecision(evaluation_policy=InspectScores(count), review_policy=NoReview())
    rt.context.agent_scheduler.schedule_agent('a', rt.context.clock.current_time + 1)
    return rt, memory


@pytest.mark.parametrize('count', [None, 23])
def test_scheduled_runtime_inspection_enters_admission_before_authority(count):
    rt, memory = scheduled_inspection(count)
    world = rt.context.world_state
    before = deepcopy((dict(world.entities), dict(world.locations), dict(world.relationships)))
    history = rt.context.event_history
    events = tuple(history.get_events())
    sources = tuple(m for m in memory.get_all_memories() if m.type == SOURCE_TYPE)
    rt.step()
    record, = [r for r in rt.last_agent_turn_results if r.agent_id == 'a']
    assert record.failure_type is None
    assert (world.entities, world.locations, world.relationships) == before
    if count == 23:
        assert not record.event_committed and record.execution.event is None
        assert record.execution.inspection_result.status == 'deferred'
        assert tuple(history.get_events()) == events
        assert tuple(m for m in memory.get_all_memories() if m.type == SOURCE_TYPE) == sources
        assert not any(o.content.fact_type == 'container_content' for o in rt.context.observation_store.all())
    else:
        proposal = record.execution.proposal
        assert record.event_committed and proposal.metadata['decision_schema_version'] == 1
        assert proposal._b3_source.binding.version == 2
        assert proposal._selection_context.diagnostics.owner_id == 'a'
        assert history.get_event(record.execution.event.id).type == 'container_inspected'


def social():
    from test_npc_social_interaction import _world
    rt, *_ = _world(communication=True)
    rt.step()
    record = next(t for t in rt.last_agent_turn_results if t.agent_id == 'npc-a')
    assert record.event_committed and record.execution.communication_result is not None
    return rt, record.execution.proposal


@pytest.mark.parametrize('marker', ['missing', 'forged'])
def test_new_legacy_looking_proposal_cannot_deliver(marker):
    rt, original = social()
    metadata = {k: v for k, v in original.metadata.items()
                if k not in ('decision_schema_version','diagnostic_digest','selection_context_digest')}
    metadata['decision_trace'] = proposal_trace(original)
    if marker == 'forged': metadata['decision_schema_version'] = 1
    owner = rt.context.agent_registry.get(original.agent_id)
    history = tuple(rt.context.event_history.get_events())
    observations = rt.context.observation_store.all()
    store = rt.cognition_context_provider(owner).memory_store
    memories = store.get_all_memories()
    deliveries = dict(rt.npc_dialogue_service._results)
    with rt.write_fence.operation():
        clone = ActionProposal('unbound-new-proposal', original.agent_id, original.action_type,
            original.target_refs, original.parameters, original.reasoning_refs, metadata)
        if marker == 'missing': assert proposal_trace(clone) == metadata['decision_trace']
        with pytest.raises(PermissionError): proposal_trace(clone, require_current=True)
        with pytest.raises(PermissionError):
            rt.npc_dialogue_service.deliver_selected(owner, clone, rt.cognition_context_provider(owner), rt.context.clock.capture())
    assert tuple(rt.context.event_history.get_events()) == history
    assert rt.context.observation_store.all() == observations
    assert store.get_all_memories() == memories
    assert rt.npc_dialogue_service._results == deliveries


@pytest.mark.parametrize('attack', ['marker_missing','marker_false','owner','selected','payload',
    'context','source','coordinated'])
def test_current_communication_rejects_tampering_in_original_operation(attack, monkeypatch):
    from test_npc_social_interaction import _world
    rt, *_ = _world(communication=True)
    service = rt.npc_dialogue_service
    deliver = service.deliver_selected
    checked = []
    def hostile(owner, proposal, cognition, tick):
        before = (tuple(rt.context.event_history.get_events()), rt.context.observation_store.all(),
                  cognition.memory_store.get_all_memories(), dict(service._results))
        if attack == 'marker_missing': proposal._metadata.pop('decision_schema_version')
        elif attack == 'marker_false': proposal._metadata['decision_schema_version'] = False
        elif attack == 'owner': proposal.agent_id = 'npc-b'
        elif attack == 'selected': proposal._metadata['selected_candidate_id'] = 'substitute'
        elif attack == 'payload': proposal._parameters['method'] += ' changed'
        elif attack == 'context':
            value = proposal._selection_context.projection
            value['inputs']['situation']['working_memory'] = ['changed']
            proposal._selection_context = SelectionContext(reseal(value))
        elif attack == 'source':
            proposal._b3_source = replace(proposal._b3_source,
                binding=replace(proposal._b3_source.binding, timeline_id='sibling'))
        else:
            proposal._metadata.pop('decision_schema_version')
            proposal._metadata['decision_trace'] = ({'candidate_id':'substitute'},)
            proposal._metadata['selected_candidate_id'] = 'substitute'
            proposal._parameters['method'] = 'changed'
            del proposal._b3_source
        with pytest.raises(PermissionError): deliver(owner, proposal, cognition, tick)
        assert before == (tuple(rt.context.event_history.get_events()), rt.context.observation_store.all(),
                          cognition.memory_store.get_all_memories(), dict(service._results))
        checked.append(True)
        raise PermissionError('expected test rejection')
    monkeypatch.setattr(service, 'deliver_selected', hostile)
    rt.step()
    assert checked == [True]
    assert not any(e.type == 'dialogue_input' for e in rt.context.event_history.get_events())


@pytest.mark.parametrize('attack', ['operation','generation','timeline','issuer'])
def test_current_communication_rejects_old_or_foreign_qualification(attack):
    rt, proposal = social()
    if attack == 'generation': rt.write_fence.freeze_and_advance(); rt.write_fence.unfreeze()
    if attack == 'timeline': rt.context.event_history.timeline_id = 'sibling'
    issuer = rt.event_processor.action_expectations
    if attack == 'issuer':
        other, _ = social()
        issuer = other.event_processor.action_expectations
    before = tuple(rt.context.event_history.get_events())
    with rt.write_fence.operation(), pytest.raises(PermissionError):
        require_current_selection(proposal, issuer=issuer)
    assert tuple(rt.context.event_history.get_events()) == before


@pytest.mark.parametrize('value', [False, True, -1, '0', None, [], {}])
def test_reference_gap_invalid_types_reject_at_context_admission(value):
    *_, proposal, _ = selection()
    payload = proposal._selection_context.projection
    ids = [r['candidate_id'] for r in payload['diagnostics']['candidates']]
    payload['inputs']['reference'] = dict(schema_version=1, policy='ReferencePolicy/v0.1',
        enabled=True, epsilon=0, evaluations=[dict(candidate_id=i, score=1, factors=[], uncertainty=[]) for i in ids],
        gaps={i: value for i in ids}, eligible=ids)
    with pytest.raises(ValueError): SelectionContext(reseal(payload))


@pytest.mark.parametrize('value', [0, 0.0])
def test_reference_gap_zero_is_valid(value):
    *_, proposal, _ = selection()
    payload = proposal._selection_context.projection
    ids = [r['candidate_id'] for r in payload['diagnostics']['candidates']]
    payload['inputs']['reference'] = dict(schema_version=1, policy='ReferencePolicy/v0.1',
        enabled=True, epsilon=0, evaluations=[dict(candidate_id=i, score=1, factors=[], uncertainty=[]) for i in ids],
        gaps={i: value for i in ids}, eligible=ids)
    assert SelectionContext(reseal(payload)).projection['inputs']['reference']['gaps'] == {i: value for i in ids}


@pytest.mark.parametrize('token', ['NaN','Infinity','-Infinity'])
def test_nonfinite_gap_rejects_at_context_admission(token):
    *_, proposal, _ = selection()
    payload = proposal._selection_context.projection
    ids = [r['candidate_id'] for r in payload['diagnostics']['candidates']]
    payload['inputs']['reference']['gaps'] = {i: 'NONFINITE-GAP-TOKEN' for i in ids}
    raw = canonical(payload).replace(b'"NONFINITE-GAP-TOKEN"', token.encode())
    # Nonfinite JSON has no legal JCS digest; rejection precedes digest acceptance.
    with pytest.raises(ValueError): SelectionContext(raw)


def test_direct_decision_still_evaluates_but_cannot_submit():
    from test_action_expectation import _fresh
    rt, _, store, _ = _fresh()
    owner = rt.context.agent_registry.all_agents()[0]
    events, memories = tuple(rt.context.event_history.get_events()), store.get_all_memories()
    with rt.write_fence.operation():
        context, _ = rt.agent_action_loop.agent_turn.prepare_decision_context(owner,
            rt.cognition_context_provider(owner), simulation_tick=rt.context.clock.capture())
        proposal = AgentDecision().propose(context)
        assert 'decision_trace' in proposal.metadata
        assert rt.agent_action_loop.action_pipeline.create_attempt(proposal) is not None
        with pytest.raises(PermissionError):
            rt.agent_action_loop.run_proposal_with_result(proposal, simulation_tick=rt.context.clock.capture())
    assert tuple(rt.context.event_history.get_events()) == events
    assert store.get_all_memories() == memories


@pytest.mark.parametrize('strip_metadata', [False, True])
def test_runtime_stepwise_cannot_downgrade_unbound_decision(strip_metadata):
    from test_action_expectation import _fresh
    from cognitive_world.resolution.stepwise import StepwisePlanExecutor
    rt, _, store, _ = _fresh()
    executor = StepwisePlanExecutor(rt.agent_action_loop.action_resolution_flow,
        rt.event_processor, rt.context.world_state)
    owner = rt.context.agent_registry.all_agents()[0]
    events, memories = tuple(rt.context.event_history.get_events()), store.get_all_memories()
    with rt.write_fence.operation():
        context, _ = rt.agent_action_loop.agent_turn.prepare_decision_context(owner,
            rt.cognition_context_provider(owner), simulation_tick=rt.context.clock.capture())
        proposal = AgentDecision().propose(context)
        if strip_metadata: proposal._metadata.clear()
        with pytest.raises(PermissionError): executor.advance(proposal, simulation_tick=rt.context.clock.capture())
    assert tuple(rt.context.event_history.get_events()) == events
    assert store.get_all_memories() == memories


def test_missing_inspection_issuer_fails_before_source_or_policy(monkeypatch):
    from test_autonomous_inspection import setup, exterior, run
    _, processor, authority, _, _, memory, cognition, _, _, _, loop = setup()
    processor.action_expectations = None
    def forbidden(*args): pytest.fail('inspection policy ran without current selection authority')
    monkeypatch.setattr(authority.policy, 'evaluate', forbidden)
    with processor.write_fence.operation():
        exterior(processor)
        before = tuple(processor.event_history.get_events()), memory.get_all_memories()
        result = run(processor, loop, cognition)
        assert result.event is None and result.inspection_result.code == 'selection_authority_unavailable'
        assert before == (tuple(processor.event_history.get_events()), memory.get_all_memories())


def test_reply_binding_cannot_use_new_unbound_legacy_proposal():
    from test_dialogue_runtime import make_dialogue, SingleResponse, DialogueRequest
    service, context, processor, observations, history, _ = make_dialogue(
        response_provider=SingleResponse('reject', 'I decline.'))
    result = service.submit(DialogueRequest('closure-reply', 'listener', 'Please help.'))
    _, original = service.reply_handler._selected_replies[result.reply_event_id]
    before = tuple(history.get_events()), observations.all(), dict(service.reply_handler._selected_replies)
    with processor.write_fence.operation():
        metadata = {k:v for k,v in original.metadata.items()
                    if k not in ('decision_schema_version','diagnostic_digest','selection_context_digest')}
        metadata['decision_trace'] = proposal_trace(original)
        clone = ActionProposal(original.proposal_id, original.agent_id, original.action_type,
            original.target_refs, original.parameters, original.reasoning_refs, metadata)
        with pytest.raises(PermissionError):
            service.reply_handler.bind_selected_reply(history.get_event(result.reply_event_id), clone)
    assert before == (tuple(history.get_events()), observations.all(), dict(service.reply_handler._selected_replies))


@pytest.mark.parametrize('invalid', [False, True])
def test_dialogue_response_uses_bound_selection_or_rejects_before_reply(invalid):
    from test_dialogue_runtime import make_dialogue, SingleResponse, DialogueRequest
    decision = AgentDecision(evaluation_policy=InspectScores(23), review_policy=NoReview()) if invalid else AgentDecision()
    service, context, processor, observations, history, _ = make_dialogue(
        response_provider=SingleResponse('reject', 'I decline.'), decision=decision)
    result = service.submit(DialogueRequest('closure-response', 'listener', 'Please help.'))
    if invalid:
        assert result.status == 'response_decision_failed'
        assert len(history.get_events()) == 1  # The authorized inbound utterance exists.
        assert not observations.get_by_observer('speaker')
        assert not service.reply_handler._selected_replies
        store = service.cognition_context_provider(context.agent_registry.get('listener')).memory_store
        assert not any(m.type == SOURCE_TYPE for m in store.get_all_memories())
    else:
        assert result.status == 'reply_delivered'
        snapshot, proposal = service.reply_handler._selected_replies[result.reply_event_id]
        assert proposal._b3_source.binding.version == 2
        assert proposal._selection_context.diagnostics.owner_id == 'listener'
        assert processor.event_history.get_event(result.reply_event_id)._source_snapshot() == snapshot
