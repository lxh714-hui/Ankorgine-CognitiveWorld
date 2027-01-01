"""Finite live input bindings; signed historical Events are not live grants."""
from contextlib import contextmanager, nullcontext
from contextvars import ContextVar
from copy import deepcopy
from dataclasses import dataclass

from cognitive_world.event.factory import SystemEventFactory
from cognitive_world.runtime.write_fence import RuntimeWriteFence

_SEAL = object()
_SYSTEM_INSTALLATION = object()
_NPC_INPUT_ISSUANCE = object()
_PLAYER_INPUT_ISSUANCE = object()
_HANDLING = ContextVar('dialogue_processing_context', default=None)
INPUT_TYPES = frozenset(('dialogue_input', 'system_notification'))


@dataclass(frozen=True)
class _InputReceipt:
    seal: object
    processor: object
    token: object

    def __deepcopy__(self, memo):
        return self


def _register(processor, event, kind, context, **source):
    from cognitive_world.core.world_state import WorldStateSlot
    if not event.has_trusted_source('system'):
        raise PermissionError('Dialogue binding requires an intact controlled Event')
    if event.id in processor._dialogue_inputs:
        raise PermissionError('Dialogue Event identity already bound')
    permit = RuntimeWriteFence.bind_current_permit()
    if processor.write_fence is not None:
        processor.write_fence.require_current_permit(permit)
    receipt = _InputReceipt(_SEAL, processor, object())
    record = dict(receipt=receipt, snapshot=event._source_snapshot(), kind=kind,
        context=context, world=context.world_state, history=context.event_history,
        clock=context.clock, registry=context.agent_registry,
        timeline=context.event_history.timeline_id, tick=context.clock.current_time,
        fence=processor.write_fence, permit=permit, **source)
    record['location_reads']=tuple(context.world_state.read_state_slot(
        WorldStateSlot('locations',owner),event_history=context.event_history).to_record()
        for owner in event.participants)
    processor._dialogue_inputs[event.id] = record
    event._dialogue_input_receipt = receipt
    return record


def bind_npc_input(service, proposal, event, *, authority):
    from cognitive_world.dialogue.npc import NpcDialogueService, NPC_COMMUNICATION_STRATEGY
    from cognitive_world.cognition.action_expectation_source import require_current_selection
    if authority is not _NPC_INPUT_ISSUANCE or type(service) is not NpcDialogueService:
        raise PermissionError('canonical NPC dialogue producer required')
    p = service.processor
    binding = require_current_selection(proposal, issuer=p.action_expectations)
    if binding.issued_tick!=service.context.clock.current_time:
        raise PermissionError('NPC selection is not current at this tick')
    if (proposal.metadata.get('candidate_source')!=NPC_COMMUNICATION_STRATEGY
            or len(proposal.target_refs)!=1 or not proposal.target_refs[0].startswith('agent:')
            or event.type != 'dialogue_input' or event.cause != proposal.proposal_id
            or event.participants != [proposal.agent_id, proposal.target_refs[0][6:]]
            or event.changes != [{'utterance': proposal.parameters['method']}]
            or event.metadata != {'sender_id':proposal.agent_id,
                'recipient_id':proposal.target_refs[0][6:],
                'location_id':service.context.world_state.get_location(proposal.agent_id)}):
        raise PermissionError('utterance differs from the selected NPC action')
    issuer = p.action_expectations
    if binding.record_id in issuer._dialogue_bindings:
        raise PermissionError('selection already bound to a Dialogue Event')
    record = _register(p,event,'NPC_SELECTED_UTTERANCE',service.context,
                       issuer=issuer,proposal=proposal,binding=binding)
    issuer._dialogue_bindings[binding.record_id] = record['receipt']


@contextmanager
def player_input(service, request, fingerprint, event, *, authority):
    from cognitive_world.dialogue.runtime import PlayerDialogueService
    if authority is not _PLAYER_INPUT_ISSUANCE or type(service) is not PlayerDialogueService:
        raise PermissionError('authenticated player Dialogue producer required')
    session = service.context.player_session
    sender = service._sender()
    if (event.type != 'dialogue_input' or event.participants != [sender,request.recipient_id]
            or event.changes != [{'utterance':request.utterance}]
            or event.metadata != {'sender_id':sender,'recipient_id':request.recipient_id,
                                  'location_id':service.context.world_state.get_location(sender)}):
        raise PermissionError('input differs from authenticated request')
    key=(session.session_id,request.request_id)
    fence=service.processor.write_fence
    with (fence.commit_scope() if fence is not None else nullcontext()), service.reply_handler._input_lock:
        if key in service.reply_handler._input_requests:
            raise PermissionError('player Dialogue request already issued; do not re-execute')
        record = _register(service.processor,event,'AUTHENTICATED_PLAYER_INPUT',service.context,
            service=service,request=request,request_id=request.request_id,fingerprint=fingerprint,
            session=session,active=True,request_key=key)
        service.reply_handler._input_requests[key]=record
    try:
        yield
    finally:
        record['active'] = False


def _record(processor,event):
    receipt = getattr(event,'_dialogue_input_receipt',None)
    record = processor._dialogue_inputs.get(event.id)
    if (type(receipt) is not _InputReceipt or receipt.seal is not _SEAL
            or receipt.processor is not processor or record is None
            or record['receipt'] is not receipt or record['snapshot'] != event._source_snapshot()
            or not event.has_trusted_source('system')):
        raise PermissionError('missing or substituted live Dialogue source')
    return record


def _lifecycle(processor,event,record):
    c=record['context']
    if (processor.world_state is not record['world'] or c.world_state is not record['world']
            or processor.event_history is not record['history'] or c.event_history is not record['history']
            or processor.simulation_clock is not record['clock'] or c.clock is not record['clock']
            or processor.agent_registry is not record['registry']
            or c.agent_registry is not record['registry']
            or processor.observation_store is not c.observation_store
            or processor.write_fence is not record['fence']
            or record['timeline'] != processor.event_history.timeline_id
            or record['tick'] != processor.simulation_clock.current_time
            or event.simulation_tick != record['tick']):
        raise PermissionError('Dialogue source Runtime or time changed')
    if record['fence'] is not None:
        record['fence'].require_candidate_origin(record['permit'])
        record['fence'].require_current_permit(record['permit'])
    recipient=event.metadata['recipient_id']
    if (processor.agent_registry.get(recipient) is None
            or processor.world_state.get_location(recipient) != event.metadata['location_id']):
        raise PermissionError('Dialogue recipient location changed')
    if not all(processor.world_state.verify_state_slot_record(read,event_history=processor.event_history)
               for read in record['location_reads']):
        raise PermissionError('Dialogue location provenance changed')
    if record['kind']=='AUTHENTICATED_PLAYER_INPUT':
        s,r=record['service'],record['request']
        import json
        session=c.player_session
        if (not record['active'] or session != record['session']
                or r.request_id!=record['request_id']
                or s.reply_handler._input_requests.get(record['request_key']) is not record
                or s._sender()!=event.metadata['sender_id']
                or s._results.get(r.request_id) is not None
                or json.dumps((session.session_id,session.player_id,s._sender(),r.recipient_id,
                    r.utterance,r.in_reply_to),ensure_ascii=False)!=record['fingerprint']):
            raise PermissionError('authenticated player request expired or changed')
    elif record['kind']=='NPC_SELECTED_UTTERANCE':
        if (processor.action_expectations is not record['issuer']
                or record['issuer']._dialogue_bindings.get(record['binding'].record_id) is not record['receipt']):
            raise PermissionError('NPC Dialogue issuer changed')
        from cognitive_world.resolution.causal import ActionInterpreter
        proposal,binding=record['proposal'],record['binding']
        if (ActionInterpreter().proposal_fingerprint(proposal)!=binding.proposal_digest
                or type(proposal.metadata.get('decision_schema_version')) is not int
                or proposal.metadata['decision_schema_version']!=1
                or proposal._selection_context.canonical_json.decode('utf-8')!=binding.selection_context_json):
            raise PermissionError('NPC Dialogue selection changed after verification')
    elif record['kind']=='TRUSTED_SYSTEM_DIALOGUE':
        record['principal']._current()
    else:
        raise PermissionError('unknown Dialogue source class')


def validate_input(processor,event):
    record=_record(processor,event)
    _lifecycle(processor,event,record)
    if record['kind']=='NPC_SELECTED_UTTERANCE':
        from cognitive_world.cognition.action_expectation_source import require_current_selection
        if require_current_selection(record['proposal'],issuer=record['issuer'])!=record['binding']:
            raise PermissionError('selected NPC source changed')
    return record


@contextmanager
def handling_input(processor,event):
    record=_record(processor,event)
    _lifecycle(processor,event,record)
    token=_HANDLING.set((processor,event,record))
    try:
        yield
    finally:
        _HANDLING.reset(token)


def require_input_context(event,world=None):
    value=_HANDLING.get()
    if value is None or value[1] is not event or (world is not None and value[0].world_state is not world):
        raise PermissionError('Dialogue handler requires verified Processor context')
    processor,_,record=value
    if _record(processor,event) is not record:
        raise PermissionError('Dialogue processing source changed')
    _lifecycle(processor,event,record)
    return record['kind']


def validate_input_effects(event,update,drafts):
    """Input authority covers delivery only, never arbitrary world writes."""
    from cognitive_world.observation.observable import ObservableFactDraft
    if (update.target_id!='facts' or update.operation!='update' or update.payload!={} or update.metadata):
        raise PermissionError('Dialogue input cannot write world state')
    notification=event.type=='system_notification'
    expected=ObservableFactDraft('system_notification' if notification else 'social_input',
        'system_notification_delivered' if notification else 'utterance_delivered',
        event.changes[0]['text' if notification else 'utterance'],
        subject_ref=event.metadata['recipient_id'],location_id=event.metadata['location_id'])
    if drafts!=(expected,):
        raise PermissionError('Dialogue fact differs from the authorized input')


class SystemDialoguePrincipal:
    """v1 application principal: no Entity, Agent, physical position or B3."""
    schema_version=1

    def __init__(self,runtime,recipients,notification_kinds,*,installation):
        if installation is not _SYSTEM_INSTALLATION:
            raise PermissionError('trusted application system Dialogue installation required')
        if (not recipients or not notification_kinds
                or any(type(x) is not str or not x for x in (*recipients,*notification_kinds))):
            raise ValueError('explicit recipient and notification scope required')
        self._runtime=runtime
        self._processor=runtime.event_processor
        self._fence=runtime.write_fence
        self._session=self._fence.session_id
        self._generation=self._fence.restore_generation
        self._timeline=runtime.context.event_history.timeline_id
        c=runtime.context
        self._binding=(c.world_state,c.event_history,c.clock,c.agent_registry,c.observation_store)
        self._recipients=frozenset(recipients)
        self._kinds=frozenset(notification_kinds)

    def _current(self):
        r,p,f=self._runtime,self._processor,self._fence
        if (getattr(p,'system_dialogue_principal',None) is not self
                or type(self.schema_version) is not int or self.schema_version!=1
                or r.event_processor is not p or r.write_fence is not f or p.write_fence is not f
                or p.world_state is not r.context.world_state or p.event_history is not r.context.event_history
                or any(a is not b for a,b in zip(self._binding,
                    (r.context.world_state,r.context.event_history,r.context.clock,r.context.agent_registry,r.context.observation_store)))
                or f.session_id!=self._session or f.restore_generation!=self._generation
                or p.event_history.timeline_id!=self._timeline):
            raise PermissionError('system Dialogue installation is stale or foreign')

    def create_notification(self,recipient,text,*,notification_kind,event_id):
        from cognitive_world.safety.governance import SafetyInput
        self._current()
        p,c=self._processor,self._runtime.context
        with self._fence.commit_scope():
            self._fence.require_current_permit(self._fence.current_permit())
            if (recipient not in self._recipients or p.agent_registry.get(recipient) is None
                    or notification_kind not in self._kinds or type(text) is not str
                    or not text.strip() or len(text)>1200):
                raise PermissionError('outside system notification scope')
            location=c.world_state.get_location(recipient)
            if type(location) is not str or not location:
                raise PermissionError('system notification requires recipient location')
            c.safety_governance.require_action_allowed(SafetyInput(
                actor_id='SystemDialoguePrincipal/v1',source='system_notification',intent=text,
                target_refs=(f'agent:{recipient}',)))
            event=SystemEventFactory().create(event_id=event_id,event_type='system_notification',
                timestamp=str(c.clock.current_time),simulation_tick=c.clock.current_time,
                participants=[recipient],changes=[{'text':text}],metadata={'recipient_id':recipient,
                    'location_id':location,'principal_contract':'SystemDialoguePrincipal/v1',
                    'notification_kind':notification_kind})
            _register(p,event,'TRUSTED_SYSTEM_DIALOGUE',c,principal=self)
            return event
