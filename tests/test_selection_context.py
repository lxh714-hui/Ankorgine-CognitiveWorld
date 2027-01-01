"""Production B3 integrity, aggregate admission and historical compatibility."""
from dataclasses import asdict, replace
from hashlib import sha256
import json

import pytest

from cognitive_world.cognition.action_expectation_source import (
    ActionExpectationSourceBinding, ActionSelectionSourceBindingV2,
    NpcSelectedExpectation, SOURCE_POLICY, canonical as legacy_canonical,
    proposal_trace, source_id, verify_source, validate_attempt_source,
)
from cognitive_world.decision.diagnostics import canonical, digest, loads_canonical
from cognitive_world.decision.selection_context import (
    SelectionContext, candidate_record, policy_descriptor, bounded_bytes,
)
from test_action_expectation import _fresh, _selected


def selection():
    runtime, cognition, store, trust = _fresh()
    with runtime.write_fence.operation():
        proposal, attempt = _selected(runtime)
    return runtime, cognition, store, trust, proposal, attempt


def reseal(value):
    # Pure fixtures only, deliberately not a B3 signature or live authority.
    value['diagnostics']['selection_context_digest'] = digest(value['inputs'])
    value['diagnostic_digest'] = digest(value['diagnostics'])
    return canonical(value)


def test_real_selection_has_full_bound_context_and_no_execution_trace():
    runtime, _, store, trust, proposal, attempt = selection()
    binding = proposal._b3_source.binding
    assert type(binding) is ActionSelectionSourceBindingV2 and binding.version == 2
    verify_source(binding, trust)
    context = SelectionContext(binding.selection_context_json.encode())
    assert 'decision_trace' not in proposal.metadata
    assert 'decision_trace' not in attempt.metadata
    assert context.diagnostics.sha256_hex == proposal.metadata['diagnostic_digest']
    assert context.projection['inputs']['runtime']['generation'] == runtime.write_fence.restore_generation
    assert context.projection['inputs']['reference']['enabled'] is False
    assert context.projection['inputs']['situation']['owner_id'] == proposal.agent_id
    assert len(proposal_trace(proposal)) == len(context.diagnostics.candidates)
    assert store.get_memory(binding.record_id).content == binding
    validate_attempt_source(attempt._resolution_snapshot(), binding)
    # Historical engineering reads do not grant fresh operation authority.
    with runtime.write_fence.operation():
        with pytest.raises(PermissionError): proposal_trace(proposal, require_current=True)


@pytest.mark.parametrize('attack', ['factor','delete_factor','score','uncertainty','candidate','selected',
    'owner','proposal','timeline','generation','payload','diagnostic_digest','descriptor','epsilon',
    'reference_score','eligibility','reorder'])
def test_signed_binding_rejects_changed_selection_data(attack):
    runtime, _, _, trust, proposal, attempt = selection()
    binding = proposal._b3_source.binding
    value = SelectionContext(binding.selection_context_json.encode()).projection
    row = value['diagnostics']['candidates'][0]
    inputs = value['inputs']
    if attack == 'factor': row['factors'][0][1] += .01
    elif attack == 'delete_factor': row['factors'].pop()
    elif attack == 'score': row['score'] += .01
    elif attack == 'uncertainty': row['uncertainty'].append('changed')
    elif attack == 'candidate': row['candidate_id'] = 'replacement'
    elif attack == 'selected': inputs['selected_candidate_id'] = 'replacement'
    elif attack == 'owner': inputs['owner_id'] = 'foreign-owner'
    elif attack == 'proposal': inputs['proposal_id'] = 'foreign-proposal'
    elif attack == 'timeline': inputs['runtime']['timeline_id'] = 'sibling'
    elif attack == 'generation': inputs['runtime']['generation'] += 1
    elif attack == 'payload': inputs['candidates'][0]['method'] += ' changed'
    elif attack == 'diagnostic_digest': value['diagnostic_digest'] = '0'*64
    elif attack == 'descriptor': inputs['evaluator']['schema_version'] += 1
    elif attack == 'epsilon': inputs['reference']['epsilon'] = 1
    elif attack == 'reference_score': inputs['reference']['evaluations'] = [{'score':1}]
    elif attack == 'eligibility': inputs['reference']['eligible'] = []
    elif attack == 'reorder': row['factors'].reverse()
    changed = replace(binding, selection_context_json=canonical(value).decode())
    with pytest.raises(PermissionError): verify_source(changed, trust)
    with pytest.raises(PermissionError): validate_attempt_source(attempt._resolution_snapshot(), changed)
    assert not runtime.write_fence.recovery_required


def test_aggregate_exact_boundary_and_plus_one():
    *_, proposal, _ = selection()
    value = proposal._selection_context.projection
    # A complete bounded input snapshot can carry an arbitrarily long original
    # working-memory string until the independent aggregate admission gate.
    value['inputs']['situation']['working_memory'] = ['']
    empty = reseal(value)
    value['inputs']['situation']['working_memory'][0] = 'x'*(131_072-len(empty))
    exact = reseal(value)
    assert len(exact) == 131_072
    assert SelectionContext(exact).canonical_json == exact
    value['inputs']['situation']['working_memory'][0] += 'x'
    over = reseal(value)
    assert len(over) == 131_073
    with pytest.raises(ValueError): SelectionContext(over)


def test_candidate_payload_individual_boundary():
    from cognitive_world.decision.autonomous import ActionCandidate
    candidate = ActionCandidate('c','owner',None,'try',None,'try',(),(),(),(),
        'unknown',(),None,None,.1,(),'content')
    base = len(canonical(candidate_record(candidate)))
    # Raw whitespace is never collapsed by the new admission layer.
    exact = replace(candidate, method='try'+' '*(12_000-base))
    assert len(canonical(candidate_record(exact))) == 12_000
    with pytest.raises(ValueError): candidate_record(replace(exact, method=exact.method+' '))


def test_descriptor_individual_boundary_and_unsupported_evaluator():
    class Evaluator:
        def __init__(self, size): self.size=size
        def decision_descriptor(self):
            return {'schema_id':'test-evaluator','schema_version':1,'configuration':{'text':'x'*self.size}}
    base = len(canonical(policy_descriptor(Evaluator(0))))
    assert len(canonical(policy_descriptor(Evaluator(16_384-base)))) == 16_384
    with pytest.raises(ValueError): policy_descriptor(Evaluator(16_385-base))
    with pytest.raises(ValueError): policy_descriptor(object())


@pytest.mark.parametrize('invalid', ['factors','uncertainty','descriptor'])
def test_alternative_evaluator_rejected_before_binding_or_attempt(invalid, monkeypatch):
    from cognitive_world.cognition.action_expectation import selection_scope
    from cognitive_world.decision.autonomous import CandidateEvaluation
    from cognitive_world.decision import AgentDecision
    runtime, _, store, _ = _fresh()
    class Evaluator:
        def decision_descriptor(self):
            return {'schema_id':'alternative-evaluator','schema_version':1,
                    'configuration':{'text':'x'*(16_384 if invalid=='descriptor' else 0)}}
        def evaluate(self, situation, candidates):
            return tuple(CandidateEvaluation(c.candidate_id, 1,
                (('f',1),)*(23 if invalid=='factors' else 1),
                ('u',)*(53 if invalid=='uncertainty' else 0)) for c in candidates)
    before = store.get_all_memories()
    events_before = runtime.context.event_history.get_events()
    def forbidden(*a, **k): pytest.fail('Selection Binding issued for invalid diagnostics')
    monkeypatch.setattr(runtime.event_processor.action_expectations, '_issue_npc_source', forbidden)
    runtime.agent_decision = AgentDecision(evaluation_policy=Evaluator())
    with runtime.write_fence.operation(), selection_scope(runtime.event_processor.action_expectations):
        with pytest.raises(ValueError): _selected(runtime)
    assert store.get_all_memories() == before
    assert runtime.context.event_history.get_events() == events_before
    assert not runtime.write_fence.recovery_required


def test_legacy_source_body_and_codec_remain_byte_exact():
    from cognitive_world.cognition.snapshot import cognitive_snapshot_codec
    from cognitive_world.core.persistence import HmacPersistenceTrust
    trust = HmacPersistenceTrust(b'legacy-diagnostic-test-key-material')
    legacy = ActionExpectationSourceBinding(1, source_id('timeline','owner','proposal'), SOURCE_POLICY,
        'npc_selected','owner','timeline','proposal','a'*64,'free_text',
        NpcSelectedExpectation('c',1,'Unknown.'),(),1,'')
    original = asdict(legacy); original.pop('signature_hex')
    assert legacy.body() == legacy_canonical(original)
    signed = replace(legacy, signature_hex=trust.sign('cognitive-world/action-expectation-source/v1',legacy.body()).hex())
    codec = cognitive_snapshot_codec()
    encoded = codec.dumps(signed)
    restored = codec.loads(encoded)
    assert type(restored) is ActionExpectationSourceBinding
    assert codec.dumps(restored) == encoded
    assert restored.body() == legacy.body()
    verify_source(restored, trust)


def test_new_codec_roundtrip_does_not_create_a_live_receipt():
    from cognitive_world.cognition.snapshot import cognitive_snapshot_codec
    _, _, _, trust, proposal, _ = selection()
    binding = proposal._b3_source.binding
    codec = cognitive_snapshot_codec()
    restored = codec.loads(codec.dumps(binding))
    assert type(restored) is ActionSelectionSourceBindingV2
    assert restored == binding
    assert restored.selection_context_json == binding.selection_context_json
    assert not hasattr(restored, 'permit')
    verify_source(restored, trust)


def test_finite_large_binary64_roundtrip_is_not_an_unsafe_integer_coercion():
    assert loads_canonical(canonical(1e20)) == 1e20
    from cognitive_world.decision.diagnostics import number
    with pytest.raises(ValueError): number(10**20)


def test_cold_restore_preserves_full_context_without_reissuing_source(tmp_path, monkeypatch):
    from cognitive_world.cognition.action_expectation_source import SOURCE_TYPE, SOURCE_PURPOSE
    from cognitive_world.core.persistence import HmacPersistenceTrust
    from cognitive_world.runtime.save_manager import SaveManager
    from cognitive_world.runtime.cold_restore import ColdRuntimePublisher
    from test_l1_instance import _fixture, _save
    from test_save_restore_end_to_end import PARENT, AGENT_ID, DoorRuntimeAssembler
    from test_runtime_reconstruction import _dependency_manifest
    runtime, cognition, store, trust, _, _ = _fixture()
    before = {m.id: m.content for m in store.get_all_memories() if m.type == SOURCE_TYPE}
    assert before and all(type(b) is ActionSelectionSourceBindingV2 for b in before.values())
    manager = SaveManager(tmp_path/'saves', trust=trust)
    saved = _save(manager, runtime, cognition, store)
    original = HmacPersistenceTrust.sign
    from hmac import compare_digest
    monkeypatch.setattr(HmacPersistenceTrust, 'verify', lambda self,p,b,s: compare_digest(original(self,p,b),s))
    def sign(self, purpose, payload):
        if purpose == SOURCE_PURPOSE: pytest.fail('Restore reissued a historical selection source')
        return original(self,purpose,payload)
    monkeypatch.setattr(HmacPersistenceTrust,'sign',sign)
    restored = ColdRuntimePublisher().activate(manager.stage_cold_resume(saved.save_id,
        timeline_id=PARENT, assembler=DoorRuntimeAssembler(trust), dependencies=_dependency_manifest())).current
    restored_store = restored.cognition_context_provider(restored.context.agent_registry.get(AGENT_ID)).memory_store
    after = {m.id: m.content for m in restored_store.get_all_memories() if m.type == SOURCE_TYPE}
    assert before == after
    for identity, binding in after.items():
        assert binding.selection_context_json == before[identity].selection_context_json
        assert SelectionContext(binding.selection_context_json.encode()).diagnostics == SelectionContext(before[identity].selection_context_json.encode()).diagnostics
        assert identity not in restored.event_processor.action_expectations._source_permits


def test_22_factor_selection_reaches_real_attempt_resolution_and_processor():
    from cognitive_world.decision import AgentDecision
    from cognitive_world.decision.autonomous import CandidateEvaluation
    from cognitive_world.cognition.action_expectation import selection_scope
    runtime, _, _, _ = _fresh()
    class Evaluator:
        def decision_descriptor(self):
            return {'schema_id':'test-22-factor-evaluator','schema_version':1,
                    'configuration':{'target_score':1,'other_score':0,'factor_count':22}}
        def evaluate(self, situation, candidates):
            return tuple(CandidateEvaluation(c.candidate_id, 1 if c.target else 0,
                tuple((f'f{i}', (1 if c.target else 0) if i==0 else 0) for i in range(22)),
                c.uncertainties) for c in candidates)
    class Review:
        def decision_descriptor(self):
            return {'schema_id':'test-22-factor-no-review','schema_version':1,'configuration':{}}
        def should_review(self, *args): return False
    runtime.agent_decision = AgentDecision(evaluation_policy=Evaluator(),review_policy=Review())
    world_before = runtime.context.world_state.environment
    with runtime.write_fence.operation(), selection_scope(runtime.event_processor.action_expectations):
        proposal, attempt = _selected(runtime)
        assert all(len(c.factors) == 22 for c in proposal._selection_context.diagnostics.candidates)
        assert 'decision_trace' not in attempt.metadata
        result = runtime.agent_action_loop.run_proposal_with_result(proposal,
            simulation_tick=runtime.context.clock.capture())
        assert result.attempt is not None and result.resolution.confirmed
        assert result.resolution.success is False
        runtime.event_processor.dispatch_with_evidence(result.event)
    assert runtime.context.event_history.get_event(result.event.id) == result.event
    assert runtime.context.world_state.environment == world_before


def test_duplicate_review_rows_reject_before_binding(monkeypatch):
    from cognitive_world.decision import AgentDecision
    runtime, _, store, _ = _fresh()
    class Review:
        def decision_descriptor(self):
            return {'schema_id':'test-duplicate-review','schema_version':1,'configuration':{}}
        def should_review(self, *args): return True
        def reassess(self, situation, candidates, evaluations):
            return (*evaluations, evaluations[0])
    runtime.agent_decision = AgentDecision(review_policy=Review())
    before = store.get_all_memories()
    def forbidden(*args, **kwargs): pytest.fail('binding issued for duplicate evaluation rows')
    monkeypatch.setattr(runtime.event_processor.action_expectations,'_issue_npc_source',forbidden)
    with runtime.write_fence.operation(), pytest.raises(ValueError,match='duplicate'):
        _selected(runtime)
    assert store.get_all_memories() == before


def test_reference_context_retains_real_17_factor_social_selection():
    from test_social_fixed_choices import scene_with_experience
    scene = scene_with_experience(True, key_available=False)
    turn = scene.advance()[0]
    assert turn.failure_type is None
    proposal = turn.execution.proposal
    context = proposal._selection_context
    reference = context.projection['inputs']['reference']
    assert reference['enabled'] is True and reference['epsilon'] == 10
    ids = {row.candidate_id for row in context.diagnostics.candidates}
    assert set(reference['gaps']) == ids
    assert {row['candidate_id'] for row in reference['evaluations']} == ids
    assert proposal.metadata['selected_candidate_id'] in reference['eligible']
    assert len(next(row for row in context.diagnostics.candidates if row.candidate_id=='choice-open').factors) == 17
    assert turn.execution.attempt is not None and turn.execution.resolution.confirmed
    assert turn.execution.resolution.success is False


def test_six_complete_candidate_records_reach_aggregate_local_ceiling():
    from cognitive_world.decision.selection_context import candidate_from_record
    *_, proposal, _ = selection()
    value = proposal._selection_context.projection
    template = value['inputs']['candidates'][0]
    records, rows = [], []
    for i in range(6):
        record = {**template, 'candidate_id': f'c{i}'}
        record['method'] += ' '*(12_000-len(canonical(record)))
        candidate_from_record(record)
        assert len(canonical(record)) == 12_000
        records.append(record)
        rows.append({'candidate_id': f'c{i}', 'candidate_payload_digest':digest(record),
                     'score':1, 'factors':[], 'uncertainty':[]})
    value['inputs']['candidates'] = records
    value['inputs']['selected_candidate_id'] = 'c0'
    value['inputs']['reference']['eligible'] = [f'c{i}' for i in range(6)]
    value['diagnostics']['selected_candidate_id'] = 'c0'
    value['diagnostics']['candidates'] = rows
    assert sum(len(canonical(c)) for c in records) == 72_000
    assert len(SelectionContext(reseal(value)).diagnostics.candidates) == 6
    record = {**records[-1], 'method':records[-1]['method']+' '}
    with pytest.raises(ValueError): candidate_from_record(record)
