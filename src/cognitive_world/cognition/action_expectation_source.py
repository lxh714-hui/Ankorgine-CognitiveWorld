"""Closed historical action-entry provenance; never a Runtime authorization token."""
from dataclasses import asdict,dataclass
from contextlib import contextmanager
from hashlib import sha256
import json
import re
from cognitive_world.cognition.memory import SystemOnlyMemoryContent

SOURCE_TYPE="system_action_expectation_source_v1"
SOURCE_PURPOSE="cognitive-world/action-expectation-source/v1"
SOURCE_POLICY="trusted-action-entry/v1"
SOURCE_REF_KEY="action_expectation_source"
PLAYER_ABSENCE_POLICY="player-no-explicit-expectation/v1"
_PLAYER_ENTRY_AUTHORITY=object()


class AmbiguousActionExpectationSource(PermissionError):
    code="ambiguous_action_expectation_source"


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode()


def source_id(timeline,owner,proposal_id):
    return "action-expectation-source:"+sha256(canonical((1,timeline,owner,proposal_id))).hexdigest()


@dataclass(frozen=True)
class NpcSelectedExpectation:
    candidate_id:str
    decision_tick:int
    expected_text:str


@dataclass(frozen=True)
class PlayerExpectationAbsent:
    absence_policy:str


@dataclass(frozen=True)
class ActionExpectationSourceBinding(SystemOnlyMemoryContent):
    version:int
    record_id:str
    policy:str
    source_kind:str
    owner_id:str
    timeline_id:str
    proposal_id:str
    proposal_digest:str
    representation:str
    source_data:NpcSelectedExpectation|PlayerExpectationAbsent
    source_refs:tuple[str,...]
    issued_tick:int
    signature_hex:str

    def body(self):
        value=asdict(self);value.pop("signature_hex")
        return canonical(value)


@dataclass(frozen=True)
class ActionSelectionSourceBindingV2(ActionExpectationSourceBinding):
    selection_context_json: str

    def body(self):
        from cognitive_world.decision.diagnostics import canonical as jcs
        value = asdict(self)
        value.pop('signature_hex')
        return jcs(value)


SOURCE_CLASSES = (ActionExpectationSourceBinding, ActionSelectionSourceBindingV2)


def source_digest(binding):
    return sha256(binding.body()).hexdigest()


def validate_source_structure(binding):
    if (type(binding) not in SOURCE_CLASSES
            or type(binding.version) is not int or binding.version != (2 if type(binding) is ActionSelectionSourceBindingV2 else 1)
            or binding.policy!=SOURCE_POLICY):
        raise PermissionError("unsupported expectation source schema/policy")
    if type(binding) is ActionSelectionSourceBindingV2:
        from cognitive_world.decision.selection_context import SelectionContext
        try:
            context = SelectionContext(binding.selection_context_json.encode('utf-8'))
            inputs = context.projection['inputs']
            if (inputs['owner_id'] != binding.owner_id or inputs['proposal_id'] != binding.proposal_id
                    or inputs['selected_candidate_id'] != binding.source_data.candidate_id
                    or inputs['runtime']['timeline_id'] != binding.timeline_id
                    or inputs['runtime']['tick'] != binding.issued_tick):
                raise ValueError('B3 selection context identity mismatch')
        except (ValueError, TypeError, KeyError, AttributeError) as exc:
            raise PermissionError('source binding mismatch: invalid B3 selection context') from exc
    if (any(not isinstance(s,str) or not s for s in
            (binding.record_id,binding.owner_id,binding.timeline_id,binding.proposal_id))
            or binding.record_id!=source_id(binding.timeline_id,binding.owner_id,binding.proposal_id)
            or not isinstance(binding.proposal_digest,str)
            or re.fullmatch(r"[0-9a-f]{64}",binding.proposal_digest) is None
            or type(binding.issued_tick) is not int or binding.issued_tick<0
            or type(binding.source_refs) is not tuple or len(binding.source_refs)>8
            or any(not isinstance(s,str) or not s for s in binding.source_refs)):
        raise PermissionError("invalid expectation source bindings")
    data=binding.source_data
    if binding.source_kind=="npc_selected":
        if (type(data) is not NpcSelectedExpectation or binding.representation!="free_text"
                or not isinstance(data.candidate_id,str) or not data.candidate_id
                or not isinstance(data.expected_text,str) or not 1<=len(data.expected_text)<=2000
                or type(data.decision_tick) is not int or data.decision_tick!=binding.issued_tick):
            raise PermissionError("invalid NPC selection source")
    elif binding.source_kind=="player_action":
        if (type(data) is not PlayerExpectationAbsent
                or binding.representation!="expectation_absent"
                or data.absence_policy!=PLAYER_ABSENCE_POLICY):
            raise PermissionError("invalid trusted player absence source")
    else:
        raise PermissionError("unknown expectation source kind")


def verify_source(binding,trust):
    validate_source_structure(binding)
    try:signature=bytes.fromhex(binding.signature_hex)
    except (TypeError,ValueError):raise PermissionError("invalid source signature encoding") from None
    if not trust.verify(SOURCE_PURPOSE,binding.body(),signature):
        raise PermissionError("invalid expectation source signature")


def attempt_source_reference(snapshot):
    if (not isinstance(snapshot,(tuple,list)) or len(snapshot)!=9
            or not isinstance(snapshot[5],dict) or not isinstance(snapshot[6],dict)):
        raise PermissionError("invalid canonical Attempt shape")
    reference=snapshot[6].get(SOURCE_REF_KEY)
    if reference is None:
        raise AmbiguousActionExpectationSource("legacy B3 Attempt has no independently verifiable source")
    if (type(reference) is not dict or set(reference)!={"version","record_id","content_digest"}
            or type(reference["version"]) is not int or reference["version"] not in (1, 2)
            or not isinstance(reference["record_id"],str) or not reference["record_id"]
            or not isinstance(reference["content_digest"],str)
            or re.fullmatch(r"[0-9a-f]{64}",reference["content_digest"]) is None):
        raise PermissionError("malformed Attempt source reference")
    return reference


def _proposal_from_attempt(snapshot):
    metadata=dict(snapshot[6]);metadata.pop(SOURCE_REF_KEY)
    refs=metadata.pop("action_proposal_reasoning_refs",None)
    if not isinstance(refs,(tuple,list)) or any(not isinstance(r,str) for r in refs):
        raise PermissionError("Attempt lacks original proposal source references")
    return {"proposal_id":snapshot[2],"agent_id":snapshot[1],"action_type":snapshot[3],
            "target_refs":snapshot[4],"parameters":snapshot[5],"reasoning_refs":list(refs),"metadata":metadata},tuple(refs)


def validate_attempt_source(snapshot,binding):
    """Pure shared rule: compare to source evidence, never to an origin claim."""
    validate_source_structure(binding)
    reference=attempt_source_reference(snapshot)
    proposal,refs=_proposal_from_attempt(snapshot)
    if type(binding) is ActionSelectionSourceBindingV2:
        from cognitive_world.decision.diagnostics import canonical as jcs
        from cognitive_world.decision.selection_context import SelectionContext, candidate_from_record
        context = SelectionContext(binding.selection_context_json.encode('utf-8'))
        diagnostic = context.diagnostics
        metadata = proposal['metadata']
        if (type(metadata.get('decision_schema_version')) is not int or metadata['decision_schema_version'] != 1
                or metadata.get('diagnostic_digest') != diagnostic.sha256_hex
                or metadata.get('selection_context_digest') != diagnostic.selection_context_digest):
            raise PermissionError('v1 source/diagnostic metadata mismatch')
        selected = next(candidate_from_record(c) for c in context.projection['inputs']['candidates']
            if c['candidate_id'] == diagnostic.selected_candidate_id)
        expected_parameters = {k: getattr(selected, k) for k in ('goal_id','intent','method','tools',
            'required_capabilities','preconditions','steps','expected_result','uncertainties',
            'estimated_risk','estimated_cost','commitment','domain_payload')}
        # Attempt JSON arrays are compared canonically to the original tuple values.
        if (jcs(proposal['parameters']) != jcs(expected_parameters)
                or proposal['action_type'] != selected.intent
                or list(proposal['target_refs']) != ([] if selected.target is None else [selected.target])
                or tuple(refs) != selected.source_refs):
            raise PermissionError('conflicting v1 selected payload/source binding mismatch')
        proposal_digest = sha256(jcs(proposal)).hexdigest()
    else:
        proposal_digest = sha256(canonical(proposal)).hexdigest()
    if (reference["record_id"]!=binding.record_id or reference["content_digest"]!=source_digest(binding)
            or reference['version'] != binding.version
            or snapshot[1]!=binding.owner_id or snapshot[2]!=binding.proposal_id
            or proposal_digest!=binding.proposal_digest
            or refs!=binding.source_refs):
        raise PermissionError("conflicting Attempt/proposal/source binding mismatch")
    if binding.source_kind=="npc_selected":
        data=binding.source_data
        if (snapshot[5].get("expected_result")!=data.expected_text
                or snapshot[6].get("selected_candidate_id")!=data.candidate_id):
            raise PermissionError("original NPC selection differs from final Attempt")
    # Player absence is established by the authenticated player-entry policy;
    # an unrelated open Attempt parameter is not interpreted as a prediction.


def validate_expectation_source(record,binding):
    snapshot=json.loads(record.attempt_json)
    validate_attempt_source(snapshot,binding)
    if (record.owner_id!=binding.owner_id or record.timeline_id!=binding.timeline_id
            or record.proposal_id!=binding.proposal_id or record.freeze_tick<binding.issued_tick):
        raise PermissionError("expectation/source owner, Timeline or time mismatch")
    if binding.source_kind=="npc_selected":
        data=binding.source_data
        expected=("npc","free_text",data.expected_text,data.candidate_id,data.decision_tick)
    else:
        expected=("player","expectation_absent",None,None,None)
    if (record.origin,record.representation,record.expected_text,record.candidate_id,record.decision_tick)!=expected:
        raise PermissionError("expectation semantics differ from trusted action source")


def verify_source_records(memories,trust,*,checkpoint_tick=None):
    from cognitive_world.cognition.action_expectation import EXPECTATION_TYPE,ActionExpectationRecord
    sources={}
    for memory in memories:
        if memory.type!=SOURCE_TYPE:continue
        binding=memory.content
        if (type(binding) not in SOURCE_CLASSES or memory.id!=binding.record_id
                or memory.owner_id!=binding.owner_id or memory.source_event!=""):
            raise PermissionError("malformed source Memory envelope")
        verify_source(binding,trust)
        if checkpoint_tick is not None and binding.issued_tick>checkpoint_tick:
            raise PermissionError("source binding is later than checkpoint")
        if binding.record_id in sources:raise PermissionError("duplicate source binding")
        sources[binding.record_id]=binding
    for memory in memories:
        if memory.type!=EXPECTATION_TYPE:continue
        if type(memory.content) is not ActionExpectationRecord:
            raise PermissionError("invalid expectation type")
        reference=attempt_source_reference(json.loads(memory.content.attempt_json))
        binding=sources.get(reference["record_id"])
        if binding is None:
            raise AmbiguousActionExpectationSource("required historical source binding is unavailable")
        validate_expectation_source(memory.content,binding)
    return sources


def _trusted_receipt(proposal):
    receipt=getattr(proposal,"_b3_source",None)
    if receipt is None:return None
    from cognitive_world.cognition.action_expectation import (
        _SourceBindingReceipt,_AUTHORITY,ActionExpectationIssuer,
    )
    if (type(receipt) is not _SourceBindingReceipt or receipt.authority is not _AUTHORITY
            or type(receipt.issuer) is not ActionExpectationIssuer):
        raise PermissionError("proposal has no trusted source receipt")
    return receipt


def reference_for_proposal(proposal):
    receipt=_trusted_receipt(proposal)
    if receipt is None and 'decision_schema_version' in proposal.metadata:
        raise PermissionError('v1 proposal has no authoritative B3 binding')
    return None if receipt is None else receipt.issuer.reference_for(proposal,receipt)


@contextmanager
def source_reference_scope(proposal):
    """Hold the same fence until the new immutable Attempt is fully frozen."""
    receipt=_trusted_receipt(proposal)
    if receipt is None:
        if 'decision_schema_version' in proposal.metadata:
            raise PermissionError('v1 proposal has no authoritative B3 binding')
        yield None
        return
    with receipt.issuer.fence.commit_scope():
        yield receipt.issuer.reference_for(proposal,receipt)


def require_current_selection(proposal, *, issuer):
    """Verify current NPC selection at an effect-producing consumer boundary.

    Historical source verification and Legacy trace reading do not satisfy this
    contract. The consumer supplies its canonical issuer, never a caller claim.
    """
    from cognitive_world.cognition.action_expectation import ActionExpectationIssuer
    if type(issuer) is not ActionExpectationIssuer:
        raise PermissionError('current NPC execution requires the Runtime B3 issuer')
    receipt = _trusted_receipt(proposal)
    if (receipt is None or receipt.issuer is not issuer
            or type(receipt.binding) is not ActionSelectionSourceBindingV2
            or type(proposal.metadata.get('decision_schema_version')) is not int
            or proposal.metadata['decision_schema_version'] != 1):
        raise PermissionError('current NPC execution requires a bound v1 selection')
    if issuer._source_permits.get(receipt.binding.record_id) is not receipt.permit:
        raise PermissionError('historical selection has no current source authorization')
    issuer.reference_for(proposal, receipt)
    return receipt.binding


def proposal_trace(proposal, *, require_current=False):
    """Compatibility projection, backed by verified B3 for new records only.

    Returned dictionaries are detached views, never execution capabilities.
    """
    if require_current:
        receipt = _trusted_receipt(proposal)
        require_current_selection(proposal, issuer=None if receipt is None else receipt.issuer)
    if 'decision_schema_version' not in proposal.metadata:
        return proposal.metadata.get('decision_trace', ())
    if type(proposal.metadata['decision_schema_version']) is not int or proposal.metadata['decision_schema_version'] != 1:
        raise PermissionError('unsupported decision schema')
    receipt = _trusted_receipt(proposal)
    if receipt is None:
        raise PermissionError('missing authoritative selection binding')
    if not require_current:
        # Historical explanation is not a fresh operation authorization.
        from cognitive_world.resolution.causal import ActionInterpreter
        verify_source(receipt.binding, receipt.issuer.trust)
        if (receipt.binding.proposal_id != proposal.proposal_id
                or receipt.binding.owner_id != proposal.agent_id
                or receipt.binding.proposal_digest != ActionInterpreter().proposal_fingerprint(proposal)):
            raise PermissionError('diagnostic proposal substitution')
    from cognitive_world.decision.selection_context import SelectionContext
    from cognitive_world.decision.autonomous import CandidateExtension
    context = SelectionContext(receipt.binding.selection_context_json.encode('utf-8'))
    value = context.projection
    rows = []
    diagnostics = {row['candidate_id']: row for row in value['diagnostics']['candidates']}
    for candidate in value['inputs']['candidates']:
        payload = candidate['domain_payload']
        if payload is not None:
            payload = CandidateExtension(payload['schema_id'], payload['schema_version'],
                bytes.fromhex(payload['payload']['value']), payload['sha256_hex'])
        row = {**candidate, **diagnostics[candidate['candidate_id']],
            'candidate_source': candidate['strategy'], 'domain_payload': payload,
            'source_refs': tuple(candidate['source_refs']),
            'required_capabilities': tuple(candidate['required_capabilities']),
            'factors': tuple(tuple(p) for p in diagnostics[candidate['candidate_id']]['factors']),
            'uncertainty': tuple(diagnostics[candidate['candidate_id']]['uncertainty']),
            'scheduler_finding_ids': tuple(f['finding_id'] for f in value['inputs']['situation']['scheduler_findings']
                if candidate['candidate_id'] in f['candidate_ids'])}
        rows.append(row)
    return tuple(sorted(rows, key=lambda r: (-r['score'], r['candidate_id'])))
