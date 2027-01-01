"""Bounded historical selection data, authenticated only by the existing B3 issuer."""
from collections.abc import Mapping
from dataclasses import dataclass, fields, is_dataclass
from enum import Enum
import json

from cognitive_world.decision.diagnostics import (
    CandidateDiagnostic, DecisionDiagnostics, canonical, digest, number, text, loads_canonical,
)

CONTEXT_BYTES = 131_072
CANDIDATE_BYTES = 12_000
DESCRIPTOR_BYTES = 16_384


def snapshot(value, *, depth=0):
    """Detached historical data only. Never serialize a live capability or seal."""
    from cognitive_world.decision.snapshot import FrozenRecordSnapshot
    if depth > 64:
        raise ValueError("selection input nesting exceeds persistence boundary")
    convert = lambda item: snapshot(item, depth=depth + 1)
    if value is None or type(value) is bool:
        return value
    if type(value) in (int, float):
        return number(value)
    if type(value) is str:
        return text(value, CONTEXT_BYTES)
    if type(value) is bytes:
        return {"encoding": "hex", "value": value.hex()}
    if isinstance(value, Enum):
        return convert(value.value)
    if isinstance(value, FrozenRecordSnapshot):
        return {"record_type": value.record_type, "fields": convert(value._fields)}
    if isinstance(value, Mapping):
        if any(type(k) is not str for k in value):
            raise ValueError("selection input keys must be text")
        return {text(k, CONTEXT_BYTES): convert(v) for k, v in value.items()}
    if type(value) in (tuple, list):
        return [convert(v) for v in value]
    if is_dataclass(value) and not isinstance(value, type):
        return {f.name: convert(getattr(value, f.name)) for f in fields(value)
                if f.init and not f.name.startswith('_')}
    raise ValueError("unsupported authoritative selection input")


def bounded_bytes(value, limit):
    encoded = canonical(value)
    if len(encoded) > limit:
        raise ValueError("selection canonical byte budget exceeded")
    return encoded


def candidate_record(candidate):
    from cognitive_world.decision.autonomous import ActionCandidate
    if type(candidate) is not ActionCandidate:
        raise ValueError("exact typed candidate required")
    for value in (candidate.candidate_id, candidate.owner_id):
        text(value, 128, required=True)
    if candidate.domain_payload is not None:
        extension = candidate.domain_payload
        extension.__post_init__()
        text(extension.schema_id, 128, required=True)
        if type(extension.schema_version) is not int or not 1 <= extension.schema_version <= 2**31-1:
            raise ValueError("invalid candidate extension version")
    result = snapshot(candidate)
    bounded_bytes(result, CANDIDATE_BYTES)
    return result


def candidate_from_record(record):
    from cognitive_world.decision.autonomous import ActionCandidate, CandidateExtension
    if type(record) is not dict or set(record) != {f.name for f in fields(ActionCandidate)}:
        raise ValueError('invalid complete candidate schema')
    values = dict(record)
    for key in ('tools','required_capabilities','preconditions','steps','uncertainties','source_refs'):
        if type(values[key]) is not list:
            raise ValueError('invalid candidate sequence')
        values[key] = tuple(values[key])
    extension = values['domain_payload']
    if extension is not None:
        if (type(extension) is not dict or set(extension) != {'schema_id','schema_version','payload','sha256_hex'}
                or type(extension['payload']) is not dict or set(extension['payload']) != {'encoding','value'}
                or extension['payload']['encoding'] != 'hex'):
            raise ValueError('invalid complete extension schema')
        values['domain_payload'] = CandidateExtension(extension['schema_id'], extension['schema_version'],
            bytes.fromhex(extension['payload']['value']), extension['sha256_hex'])
    candidate = ActionCandidate(**values)
    if candidate_record(candidate) != record:
        raise ValueError('candidate canonical round-trip mismatch')
    return candidate


def policy_descriptor(policy):
    from cognitive_world.decision.autonomous import DeterministicActionEvaluationPolicy, BoundedDecisionReviewPolicy
    from cognitive_world.decision.evidence_review import EvidenceAwareEvaluationPolicy
    from cognitive_world.decision.evidence_review import DeterministicLocalEvidenceReviewProvider
    if type(policy) in (DeterministicActionEvaluationPolicy, BoundedDecisionReviewPolicy):
        result = {"schema_id": type(policy).__name__, "schema_version": 1, "configuration": snapshot(policy)}
    elif type(policy) is EvidenceAwareEvaluationPolicy:
        if type(policy.provider) is not DeterministicLocalEvidenceReviewProvider:
            raise ValueError("unsupported evidence provider descriptor")
        result = {"schema_id": "EvidenceAwareEvaluationPolicy", "schema_version": 1,
                  "configuration": {"base": policy_descriptor(policy.base_policy),
                      "provider": {"schema_id": "deterministic-local-evidence-review", "schema_version": 1},
                      "simulation_tick": policy.simulation_tick}}
    else:
        provider = getattr(policy, 'decision_descriptor', None)
        if not callable(provider):
            raise ValueError("evaluator/review lacks a versioned selection descriptor")
        result = snapshot(provider())
    if type(result) is not dict or set(result) != {'schema_id', 'schema_version', 'configuration'}:
        raise ValueError("malformed evaluator descriptor")
    text(result['schema_id'], 128, required=True)
    if type(result['schema_version']) is not int or not 1 <= result['schema_version'] <= 2**31-1:
        raise ValueError("invalid evaluator descriptor version")
    bounded_bytes(result, DESCRIPTOR_BYTES)
    return result


@dataclass(frozen=True)
class SelectionContext:
    """Immutable JCS bytes. No authority; a B3 signature must authenticate them."""
    canonical_json: bytes

    def __post_init__(self):
        if type(self.canonical_json) is not bytes or len(self.canonical_json) > CONTEXT_BYTES:
            raise ValueError("selection context exceeds 128 KiB")
        value = loads_canonical(self.canonical_json)
        expected = {'schema_version', 'inputs', 'diagnostics', 'diagnostic_digest'}
        if type(value) is not dict or set(value) != expected or type(value['schema_version']) is not int or value['schema_version'] != 1:
            raise ValueError("invalid selection context schema")
        if canonical(value) != self.canonical_json:
            raise ValueError("noncanonical selection context")
        inputs = value['inputs']
        if type(inputs) is not dict or set(inputs) != {'proposal_id', 'owner_id', 'selected_candidate_id',
                'candidates', 'evaluator', 'review', 'situation', 'reference', 'evidence', 'feedback', 'runtime'}:
            raise ValueError("invalid closed selection inputs")
        diagnostics = DecisionDiagnostics.from_projection(value['diagnostics'])
        if type(inputs['situation']) is not dict or inputs['situation'].get('owner_id') != inputs['owner_id']:
            raise ValueError('selection situation owner mismatch')
        feedback = inputs['feedback']
        if feedback is not None and (type(feedback) is not dict
                or any(item.get('owner_id') != inputs['owner_id'] for item in feedback.get('history', []))):
            raise ValueError('selection feedback owner mismatch')
        if (diagnostics.sha256_hex != value['diagnostic_digest']
                or diagnostics.selection_context_digest != digest(inputs)
                or any(getattr(diagnostics, k) != inputs[k] for k in ('owner_id','proposal_id','selected_candidate_id'))):
            raise ValueError("selection/diagnostic association mismatch")
        candidates = inputs['candidates']
        if type(candidates) is not list or len(candidates) != len(diagnostics.candidates):
            raise ValueError("incomplete persisted candidate set")
        for record, diagnostic in zip(candidates, diagnostics.candidates, strict=True):
            candidate_from_record(record)
            if (record.get('candidate_id') != diagnostic.candidate_id
                    or record.get('owner_id') != inputs['owner_id']
                    or digest(record) != diagnostic.candidate_payload_digest):
                raise ValueError("candidate payload substitution")
            bounded_bytes(record, CANDIDATE_BYTES)
        if sum(len(canonical(c)) for c in candidates) > 72_000:
            raise ValueError("candidate aggregate budget exceeded")
        for key in ('evaluator', 'review'):
            descriptor = inputs[key]
            if type(descriptor) is not dict or set(descriptor) != {'schema_id','schema_version','configuration'}:
                raise ValueError('invalid persisted evaluator descriptor')
            text(descriptor['schema_id'], 128, required=True)
            if type(descriptor['schema_version']) is not int or not 1 <= descriptor['schema_version'] <= 2**31-1:
                raise ValueError('invalid persisted evaluator version')
            bounded_bytes(inputs[key], DESCRIPTOR_BYTES)
        runtime = inputs['runtime']
        if type(runtime) is not dict or set(runtime) != {'timeline_id','generation','session_id','tick'}:
            raise ValueError('invalid selection Runtime context')
        for key in ('generation','tick'):
            if type(runtime[key]) is not int or not 0 <= runtime[key] <= 2**53-1:
                raise ValueError('invalid selection generation/time')
        for key in ('timeline_id','session_id'):
            text(runtime[key], CONTEXT_BYTES, required=True)
        reference = inputs['reference']
        if type(reference) is not dict or set(reference) != {'schema_version','policy','enabled','epsilon','evaluations','gaps','eligible'}:
            raise ValueError('invalid reference comparison context')
        if (type(reference['schema_version']) is not int or reference['schema_version'] != 1
                or reference['policy'] != 'ReferencePolicy/v0.1' or type(reference['enabled']) is not bool):
            raise ValueError('invalid reference policy version')
        ids = [c.candidate_id for c in diagnostics.candidates]
        if reference['enabled']:
            epsilon = number(reference['epsilon'])
            if epsilon < 0 or type(reference['evaluations']) is not list or len(reference['evaluations']) != len(ids):
                raise ValueError('invalid reference evaluation batch')
            scores = {}
            for row in reference['evaluations']:
                if type(row) is not dict or set(row) != {'candidate_id','score','factors','uncertainty'}:
                    raise ValueError('invalid reference evaluation')
                if row['candidate_id'] in scores:
                    raise ValueError('duplicate reference identity')
                # Reference explanations receive the same scalar admission rules.
                CandidateDiagnostic(row['candidate_id'], '0'*64, row['score'],
                    tuple(tuple(p) for p in row['factors']), tuple(row['uncertainty']))
                scores[row['candidate_id']] = number(row['score'])
            if set(scores) != set(ids):
                raise ValueError('reference candidate set mismatch')
            best = max(scores.values())
            gaps = {k: number(best-v) for k,v in scores.items()}
            eligible = [k for k in ids if gaps[k] <= epsilon]
            if (type(reference['gaps']) is not dict or set(reference['gaps']) != set(gaps)
                    or any(number(v) < 0 for v in reference['gaps'].values())):
                raise ValueError('invalid reference gaps')
            if reference['gaps'] != gaps:
                raise ValueError('reference gaps changed')
        else:
            if any(reference[k] is not None for k in ('epsilon','evaluations','gaps')):
                raise ValueError('disabled reference policy has comparison data')
            eligible = ids
        if reference['eligible'] != eligible or not eligible:
            raise ValueError('reference eligibility mismatch')
        scores = {c.candidate_id: c.score for c in diagnostics.candidates}
        if min(eligible, key=lambda k: (-scores[k], k)) != inputs['selected_candidate_id']:
            raise ValueError('selected candidate disagrees with admitted ranking')

    @property
    def projection(self):
        return loads_canonical(self.canonical_json)

    @property
    def diagnostics(self):
        return DecisionDiagnostics.from_projection(self.projection['diagnostics'])


def build_context(proposal_id, owner_id, selected, candidates, evaluations, *, evaluator,
                  review, situation, reference, epsilon, evidence, feedback, runtime):
    records = [candidate_record(c) for c in candidates]
    actual = {e.candidate_id: e for e in evaluations}
    reference_scores = None if reference is None else {e.candidate_id: number(e.score) for e in reference}
    best = None if reference is None else max(reference_scores.values())
    inputs = {'proposal_id': proposal_id, 'owner_id': owner_id, 'selected_candidate_id': selected.candidate_id,
        'candidates': records, 'evaluator': policy_descriptor(evaluator), 'review': policy_descriptor(review),
        'situation': snapshot(situation), 'evidence': snapshot(evidence), 'feedback': snapshot(feedback),
        'runtime': runtime,
        'reference': {'schema_version': 1, 'policy': 'ReferencePolicy/v0.1', 'enabled': reference is not None,
            'epsilon': None if reference is None else number(epsilon),
            'evaluations': None if reference is None else snapshot(reference),
            'gaps': None if reference is None else {k: number(best-v) for k,v in reference_scores.items()},
            'eligible': [c.candidate_id for c in candidates if reference is None or best-reference_scores[c.candidate_id] <= epsilon]}}
    diagnostics = DecisionDiagnostics(1, proposal_id, owner_id, selected.candidate_id, digest(inputs),
        tuple(CandidateDiagnostic(c.candidate_id, digest(record), actual[c.candidate_id].score,
            actual[c.candidate_id].factors, actual[c.candidate_id].uncertainty)
            for c, record in zip(candidates, records, strict=True)))
    return SelectionContext(bounded_bytes({'schema_version': 1, 'inputs': inputs,
        'diagnostics': diagnostics.projection(), 'diagnostic_digest': diagnostics.sha256_hex}, CONTEXT_BYTES))
