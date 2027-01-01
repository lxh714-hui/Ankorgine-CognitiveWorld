"""Three finite Dialogue origins, exercised through production consumers."""
from copy import deepcopy
from dataclasses import replace
from contextvars import Context
import pytest
from cognitive_world.cognition.runtime import CognitionState
from cognitive_world.event import SystemEventFactory
from cognitive_world.dialogue.source import SystemDialoguePrincipal
from test_npc_social_interaction import _world
from anchor_desktop.host import _install_system_dialogue


def notification_app():
    rt,c,o,h,_=_world(communication=True)
    principal=_install_system_dialogue(rt,('npc-b',),('notice',))
    return rt,c,o,h,principal


def state(rt):
    return Context().run(_state,rt)


def _state(rt):
    w=rt.context.world_state
    memories=tuple((a.agent_id,rt.cognition_context_provider(a).memory_store.get_all_memories())
                   for a in rt.context.agent_registry.all_agents())
    cognition=rt.cognition_context_provider(rt.context.agent_registry.get('npc-b')).cognition_container
    return deepcopy((dict(w.entities),dict(w.locations),dict(w.relationships),dict(w.environment),dict(w.facts),
        rt.context.event_history.get_events(),rt.context.observation_store.all(),memories,dict(cognition.beliefs)))


def notify(principal,ident='notification'):
    return principal.create_notification('npc-b','A system notice.',notification_kind='notice',event_id=ident)


def assert_rejected(rt,event):
    before=state(rt)
    handler=rt.event_processor._handlers[event.type]
    handle=handler.handle_with_world_state
    calls=[]
    def observed(*args):
        calls.append(True)
        return handle(*args)
    handler.handle_with_world_state=observed
    try:
        with pytest.raises((PermissionError,ValueError)):
            rt.event_processor.dispatch_with_evidence(event)
    finally:
        handler.handle_with_world_state=handle
    assert state(rt)==before
    assert rt.context.event_history.get_event(event.id) is None
    assert not calls


def test_system_notification_is_not_an_actor_or_speech_and_is_private_idempotent():
    rt,c,o,h,principal=notification_app()
    assert not hasattr(principal,'agent_id') and not hasattr(principal,'location')
    assert principal not in rt.context.world_state.entities
    assert principal not in rt.context.world_state.locations
    assert principal not in tuple(rt.context.agent_registry.all_agents())
    before=state(rt)
    with rt.write_fence.operation():
        event=notify(principal)
        evidence=rt.event_processor.dispatch_with_evidence(event)
        after=state(rt)
        assert rt.event_processor.dispatch_with_evidence(event)==evidence
        assert state(rt)==after
    assert evidence.observable_facts[0].predicate=='system_notification_delivered'
    assert evidence.observable_facts[0].fact_type=='system_notification'
    delivered=[x for x in o.all() if x.source_event_id==event.id]
    assert len(delivered)==1 and delivered[0].observer_id=='npc-b'
    assert delivered[0].has_trusted_provenance()
    assert delivered[0].content.predicate!='utterance_delivered'
    assert before[:5]==after[:5] and before[7:]==after[7:]
    assert event.metadata['principal_contract']=='SystemDialoguePrincipal/v1'
    assert not rt.event_processor.action_expectations._source_permits


@pytest.mark.parametrize('category',['npc','player','system','sender_system'])
def test_generic_system_factory_cannot_grant_dialogue(category):
    rt,_,_,_,_=notification_app()
    if category=='system':
        event=SystemEventFactory().create(event_id='forged-system',event_type='system_notification',timestamp='0',
            simulation_tick=0,participants=['npc-b'],changes=[{'text':'forged'}],metadata={'recipient_id':'npc-b',
                'location_id':'room','principal_contract':'SystemDialoguePrincipal/v1','notification_kind':'notice'})
    else:
        sender='system' if category=='sender_system' else 'npc-a'
        event=SystemEventFactory().create(event_id='forged-input',event_type='dialogue_input',timestamp='0',
            simulation_tick=0,participants=[sender,'npc-b'],changes=[{'utterance':'forged'}],
            metadata={'sender_id':sender,'recipient_id':'npc-b','location_id':'room'})
    assert_rejected(rt,event)
    assert not rt.event_processor._dialogue_inputs
    assert event._runtime_write_permit is None


@pytest.mark.parametrize('attack',['text','recipient','location','type','id','cause','receipt','class','tick','session','generation','timeline','principal'])
def test_notification_exact_binding_and_lifetime(attack):
    rt,_,_,_,principal=notification_app()
    with rt.write_fence.operation():
        event=notify(principal)
        if attack in {'text','recipient','location','type','id','cause','class'}:
            values=dict(event_id=event.id,event_type=event.type,timestamp=event.timestamp,
                simulation_tick=event.simulation_tick,participants=event.participants,
                changes=event.changes,metadata=event.metadata,cause=event.cause)
            if attack=='text': values['changes']=[{'text':'changed'}]
            elif attack=='recipient': values['metadata']['recipient_id']='npc-a';values['participants']=['npc-a']
            elif attack=='location': values['metadata']['location_id']='elsewhere'
            elif attack=='type':
                values['event_type']='dialogue_input';values['participants']=['npc-a','npc-b']
                values['metadata']={'sender_id':'npc-a','recipient_id':'npc-b','location_id':'room'}
                values['changes']=[{'utterance':'changed'}]
            elif attack=='id': values['event_id']='different'
            elif attack=='cause': values['cause']='different'
            else: values['metadata']['source_class']='NPC_SELECTED_UTTERANCE'
            changed=SystemEventFactory().create(**values)
            changed._dialogue_input_receipt=event._dialogue_input_receipt
            event=changed
        elif attack=='receipt': event._dialogue_input_receipt=object()
        elif attack=='tick': rt.context.clock.advance(1)
        elif attack=='session': rt.write_fence.session_id='foreign'
        elif attack=='generation': rt.write_fence.freeze_and_advance();rt.write_fence.unfreeze()
        elif attack=='timeline': rt.context.event_history.timeline_id='sibling'
        else: rt.event_processor.system_dialogue_principal=None
        assert_rejected(rt,event)


@pytest.mark.parametrize('attack',['recipient','location','scope','constructor','other_runtime'])
def test_system_installation_and_notification_scope(attack):
    rt,_,_,_,principal=notification_app()
    before=state(rt)
    with rt.write_fence.operation():
        with pytest.raises((PermissionError,ValueError)):
            if attack=='constructor': SystemDialoguePrincipal(rt,('npc-b',),('notice',),installation=object())
            elif attack=='other_runtime':
                other=notification_app()[0]
                other.event_processor.system_dialogue_principal=principal
                with other.write_fence.operation(): notify(principal)
            elif attack=='scope': principal.create_notification('npc-b','text',notification_kind='other',event_id='bad')
            elif attack=='recipient': principal.create_notification('npc-a','text',notification_kind='notice',event_id='bad')
            else:
                # A canonical missing position, not an injected caller location.
                rt.context.world_state._locations.pop('npc-b')
                before=state(rt)
                notify(principal)
    assert state(rt)==before and not rt.event_processor._dialogue_inputs


@pytest.mark.parametrize('kind',['speech','notification'])
def test_direct_handler_requires_processor_context(kind):
    rt,_,_,_,principal=notification_app()
    with rt.write_fence.operation():
        event=notify(principal)
        handler=rt.event_processor._handlers['dialogue_input' if kind=='speech' else 'system_notification']
        before=state(rt)
        with pytest.raises(PermissionError): handler.handle_with_world_state(event,rt.context.world_state)
        with pytest.raises(PermissionError): handler.handle(event)
        assert state(rt)==before


@pytest.mark.parametrize('attack',['marker_missing','marker_forged','receipt_missing','receipt_forged','utterance',
    'sender','recipient','proposal','candidate','owner','tick','session','generation','timeline','event_id'])
def test_npc_final_consumer_rejects_substitution(attack,monkeypatch):
    rt,_,_,_,_=notification_app()
    processor=rt.event_processor
    dispatch=processor.dispatch_with_evidence
    checked=[]
    delayed=[]
    def intercept(event):
        if event.type!='dialogue_input': return dispatch(event)
        record=processor._dialogue_inputs[event.id]
        proposal=record['proposal']
        if attack=='generation':
            delayed.append(event)
            raise PermissionError('deferred probe')
        if attack=='marker_missing': proposal._metadata.pop('decision_schema_version')
        elif attack=='marker_forged': proposal._metadata['decision_schema_version']=True
        elif attack=='receipt_missing': del event._dialogue_input_receipt
        elif attack=='receipt_forged': event._dialogue_input_receipt=object()
        elif attack in {'utterance','sender','recipient','event_id'}:
            values=dict(event_id=event.id,event_type=event.type,timestamp=event.timestamp,
                simulation_tick=event.simulation_tick,participants=event.participants,
                changes=event.changes,metadata=event.metadata,cause=event.cause)
            if attack=='utterance': values['changes']=[{'utterance':'not selected'}]
            elif attack=='sender': values['participants']=['npc-b','npc-a'];values['metadata']['sender_id']='npc-b'
            elif attack=='recipient': values['metadata']['recipient_id']='npc-a'
            else: values['event_id']='replacement'
            changed=SystemEventFactory().create(**values)
            changed._dialogue_input_receipt=event._dialogue_input_receipt
            event=changed
        elif attack=='proposal': proposal.proposal_id='different'
        elif attack=='candidate': proposal._metadata['selected_candidate_id']='different'
        elif attack=='owner': proposal.agent_id='npc-b'
        elif attack=='tick': rt.context.clock.advance(1)
        elif attack=='session': rt.write_fence.session_id='different'
        else: rt.context.event_history.timeline_id='sibling'
        before=state(rt)
        handler=processor._handlers['dialogue_input']
        original=handler.handle_with_world_state
        calls=[]
        def handled(*args): calls.append(True);return original(*args)
        handler.handle_with_world_state=handled
        try:
            with pytest.raises((PermissionError,ValueError)): dispatch(event)
        finally: handler.handle_with_world_state=original
        assert state(rt)==before and not calls
        assert rt.context.event_history.get_event(event.id) is None
        checked.append(True)
        raise PermissionError('probe rejected')
    monkeypatch.setattr(processor,'dispatch_with_evidence',intercept)
    # Only the sender turn: the test does not conflate receiver cognition work
    # with the rejected formal publication.
    rt.step()
    if attack=='generation':
        rt.write_fence.freeze_and_advance();rt.write_fence.unfreeze()
        with rt.write_fence.operation(): assert_rejected(rt,delayed[0])
        checked.append(True)
    assert checked==[True]


@pytest.mark.parametrize('attack',['session','request','recipient','text','missing_auth','foreign_receipt'])
def test_player_authenticated_request_binding(attack,monkeypatch):
    from test_dialogue_runtime import make_dialogue
    from cognitive_world.dialogue import DialogueRequest
    service,c,p,o,h,_=make_dialogue()
    request=DialogueRequest('source-test','listener','A player statement.')
    dispatch=p.dispatch_with_evidence
    checked=[]
    def snapshot():
        return deepcopy((dict(c.world_state.entities),dict(c.world_state.locations),dict(c.world_state.facts),
            h.get_events(),o.all()))
    def intercepted(event):
        if event.type!='dialogue_input': return dispatch(event)
        if attack in {'session','missing_auth'}:
            c.player_session=None if attack=='missing_auth' else replace(c.player_session,session_id='foreign')
        elif attack=='request': object.__setattr__(request,'request_id','replaced')
        elif attack=='foreign_receipt': event._dialogue_input_receipt=object()
        else:
            args=dict(event_id=event.id,event_type=event.type,timestamp=event.timestamp,
                simulation_tick=event.simulation_tick,participants=event.participants,
                changes=event.changes,metadata=event.metadata,cause=event.cause)
            if attack=='text': args['changes']=[{'utterance':'changed'}]
            else: args['metadata']['recipient_id']='speaker'
            changed=SystemEventFactory().create(**args)
            changed._dialogue_input_receipt=event._dialogue_input_receipt
            event=changed
        before=snapshot()
        with pytest.raises((PermissionError,ValueError)): dispatch(event)
        assert snapshot()==before and h.get_event(event.id) is None
        checked.append(True)
        raise PermissionError('probe rejected')
    monkeypatch.setattr(p,'dispatch_with_evidence',intercepted)
    with pytest.raises(PermissionError): service.submit(request)
    assert checked==[True]


def test_player_input_does_not_require_npc_b3_and_deduplicates():
    from test_dialogue_runtime import make_dialogue
    from cognitive_world.dialogue import DialogueRequest
    service,c,p,o,h,_=make_dialogue()
    p.action_expectations=None
    request=DialogueRequest('independent-player','listener','Player message.')
    result=service.submit(request)
    before=(h.get_events(),o.all())
    assert result.status=='delivered_no_action'
    assert service.submit(request)==result and (h.get_events(),o.all())==before


@pytest.mark.parametrize('aba',[False,True])
def test_notification_rejects_location_change_and_aba(aba):
    from cognitive_world.event.handler import EventHandler
    from cognitive_world.core.update import WorldUpdate
    rt,_,_,_,principal=notification_app()
    class Move(EventHandler):
        def handle(self,event): return WorldUpdate('locations','update',{'npc-b':event.changes[0]})
    rt.event_processor.register_handler('location-test',Move())
    with rt.write_fence.operation():
        event=notify(principal)
        for i,location in enumerate(('elsewhere','room') if aba else ('elsewhere',)):
            rt.event_processor.dispatch_with_evidence(SystemEventFactory().create(event_id='move-'+str(i),
                event_type='location-test',timestamp='0',simulation_tick=0,changes=[location]))
        assert_rejected(rt,event)


def test_unbound_npc_proposal_cannot_obtain_a_dialogue_receipt():
    from cognitive_world.decision import ActionProposal
    rt,_,_,_,_=notification_app()
    with rt.write_fence.operation():
        before=state(rt)
        proposal=ActionProposal('unbound','npc-a','Speak',['agent:npc-b'],{'method':'not selected'})
        with pytest.raises(PermissionError):
            rt.npc_dialogue_service.deliver_selected(rt.context.agent_registry.get('npc-a'),proposal,
                rt.cognition_context_provider(rt.context.agent_registry.get('npc-a')),rt.context.clock.capture())
        assert state(rt)==before and not rt.event_processor._dialogue_inputs


def test_real_application_cold_restore_and_sibling_do_not_reactivate_sources(tmp_path):
    from pathlib import Path
    from anchor_desktop.host import start_new_world,resume_saved_world,_DesktopColdAssembler,_desktop_dependencies
    from anchor_desktop.world_packages import WorldPackageCatalog
    from cognitive_world.core.persistence import HmacPersistenceTrust
    from cognitive_world.content.persistence import scenario_snapshot_codec
    from cognitive_world.runtime.save_manager import SaveManager
    from cognitive_world.runtime.recovery import RestoreCoordinator,ActiveRuntimeSlot
    package=WorldPackageCatalog(Path(__file__).parents[1]/'src'/'anchor_desktop'/'worlds').package('rain-harbor')
    trust=HmacPersistenceTrust(b'ep03-production-restore-key'*2)
    session=start_new_world(package,trust=trust,
        system_notification_recipient_keys=(package.player_character_key,),system_notification_kinds=('notice',))
    rt=session.runtime
    principal=rt.event_processor.system_dialogue_principal
    recipient=rt.context.player_session.controlled_agent_id
    with rt.write_fence.operation():
        event=principal.create_notification(recipient,'Recorded system notice.',notification_kind='notice',event_id='recorded')
        rt.event_processor.dispatch_with_evidence(event)
        pending=principal.create_notification(recipient,'Pending system notice.',notification_kind='notice',event_id='pending')
    manager=SaveManager(tmp_path/'saves',trust=trust,codec=scenario_snapshot_codec())
    saved=manager.create_manual_save(runtime=rt,cognition=session.cognition,memory_store=session.memory_store,
        agent_contexts=session.agent_contexts)
    signed=rt.context.event_history.get_persistence_record(event.id).to_json_record()
    session.close()
    resumed=resume_saved_world(package,manager=manager,save_id=saved.save_id,timeline_id=saved.timeline_id,trust=trust)
    try:
        restored=resumed.runtime
        p=restored.event_processor
        assert p.system_dialogue_principal is None and not p._dialogue_inputs
        with restored.write_fence.operation(),pytest.raises(PermissionError):
            principal.create_notification(recipient,'Old principal.',notification_kind='notice',event_id='old-principal')
        assert p.event_history.get_persistence_record(event.id).to_json_record()==signed
        historical=p.event_history.get_event(event.id)
        with restored.write_fence.operation():
            p.dispatch_with_evidence(historical)
            before=(p.event_history.get_events(),p.observation_store.all())
            p.dispatch_with_evidence(historical)
            assert (p.event_history.get_events(),p.observation_store.all())==before
            with pytest.raises(PermissionError): p.dispatch_with_evidence(pending)
            repackaged=SystemEventFactory().create(event_id='repackaged',event_type=historical.type,
                timestamp=historical.timestamp,simulation_tick=historical.simulation_tick,
                participants=historical.participants,changes=historical.changes,metadata=historical.metadata)
            with pytest.raises(PermissionError): p.dispatch_with_evidence(repackaged)
            assert (p.event_history.get_events(),p.observation_store.all())==before
        child=RestoreCoordinator(ActiveRuntimeSlot(restored)).activate(manager.stage_restore(saved.save_id,
            timeline_id=saved.timeline_id,active_runtime=restored,
            assembler=_DesktopColdAssembler(package,trust),dependencies=_desktop_dependencies(),new_timeline_id='ep03-child'))
        assert child.event_processor.system_dialogue_principal is None
        with child.write_fence.operation(),pytest.raises(PermissionError): child.event_processor.dispatch_with_evidence(pending)
        assert child.context.event_history.get_event('pending') is None
    finally: resumed.close()


def test_receipt_cannot_cross_runtime_or_become_another_source():
    first,_,_,_,principal=notification_app()
    second,_,_,_,_=notification_app()
    with first.write_fence.operation(): event=notify(principal)
    with second.write_fence.operation():
        assert_rejected(second,event)
    # The receipt cannot be transplanted into speech, even with an intact
    # generic system seal and the same participants' world identities.
    speech=SystemEventFactory().create(event_id='speech-from-system',event_type='dialogue_input',timestamp='0',
        simulation_tick=0,participants=['npc-a','npc-b'],changes=[{'utterance':'forged'}],
        metadata={'sender_id':'npc-a','recipient_id':'npc-b','location_id':'room'})
    speech._dialogue_input_receipt=event._dialogue_input_receipt
    with first.write_fence.operation(): assert_rejected(first,speech)


def test_npc_and_player_receipts_cannot_substitute_for_other_origins(monkeypatch):
    from test_dialogue_runtime import make_dialogue
    from cognitive_world.dialogue import DialogueRequest
    rt,_,_,history,_=_world(communication=True)
    rt.step()
    npc_event=next(e for e in history.get_events() if e.type=='dialogue_input')
    service,c,p,o,h,_=make_dialogue()
    original=p.dispatch_with_evidence
    checked=[]
    def intercept(event):
        event._dialogue_input_receipt=npc_event._dialogue_input_receipt
        before=(h.get_events(),o.all(),dict(c.world_state.facts))
        with pytest.raises(PermissionError): original(event)
        assert (h.get_events(),o.all(),dict(c.world_state.facts))==before
        checked.append(True)
        raise PermissionError('foreign source')
    monkeypatch.setattr(p,'dispatch_with_evidence',intercept)
    with pytest.raises(PermissionError): service.submit(DialogueRequest('cross','listener','Player input.'))
    assert checked==[True]


def test_pending_npc_dialogue_is_not_restored_as_current_authorization(tmp_path,monkeypatch):
    from cognitive_world.cognition.memory_store import MemoryStore
    from cognitive_world.runtime.save_manager import SaveManager
    from cognitive_world.runtime.cold_restore import ColdRuntimePublisher
    from test_runtime_reconstruction import LocalRuntimeAssembler,_dependency_manifest
    memory=MemoryStore()
    rt,c,o,h,_=_world(communication=True,shared_memory_store=memory)
    original=rt.event_processor.dispatch_with_evidence
    captured=[]
    def defer(event):
        if event.type=='dialogue_input':
            captured.append(event)
            raise PermissionError('pending input')
        return original(event)
    with monkeypatch.context() as patch:
        patch.setattr(rt.event_processor,'dispatch_with_evidence',defer)
        rt.step()
    assert len(captured)==1 and h.get_event(captured[0].id) is None
    contexts=tuple(rt.cognition_context_provider(a) for a in rt.context.agent_registry.all_agents())
    for context in contexts: context.bind_write_fence(rt.write_fence)
    trust=rt.event_processor.persistence_trust
    manager=SaveManager(tmp_path/'npc',trust=trust)
    saved=manager.create_manual_save(runtime=rt,cognition=c,memory_store=memory,agent_contexts=contexts)
    restored=ColdRuntimePublisher().activate(manager.stage_cold_resume(saved.save_id,
        timeline_id=saved.timeline_id,assembler=LocalRuntimeAssembler(trust),dependencies=_dependency_manifest())).current
    assert not restored.event_processor._dialogue_inputs
    assert not restored.event_processor.action_expectations._dialogue_bindings
    before=(restored.context.event_history.get_events(),restored.context.observation_store.all())
    with restored.write_fence.operation(),pytest.raises(PermissionError):
        restored.event_processor.dispatch_with_evidence(captured[0])
    assert (restored.context.event_history.get_events(),restored.context.observation_store.all())==before


def test_concurrent_player_request_cannot_publish_two_inputs(monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    from test_dialogue_runtime import make_dialogue
    from cognitive_world.dialogue import DialogueRequest
    service,c,p,o,h,_=make_dialogue()
    barrier=Barrier(2)
    original=c.safety_governance.require_action_allowed
    def synchronized(item):
        if item.source=='player_dialogue': barrier.wait(timeout=10)
        return original(item)
    monkeypatch.setattr(c.safety_governance,'require_action_allowed',synchronized)
    def submit():
        try:
            return service.submit(DialogueRequest('concurrent','listener','An authenticated player statement.')).status
        except PermissionError: return 'duplicate_rejected'
    with ThreadPoolExecutor(max_workers=2) as pool:
        results=list(pool.map(lambda _:submit(),range(2)))
    assert sorted(results)==['delivered_no_action','duplicate_rejected']
    assert len(h.get_events())==1 and len(o.get_by_observer('listener'))==1
    assert len(p._dialogue_inputs)==1 and len(service.reply_handler._input_requests)==1


def test_changed_recorded_event_is_not_a_new_delivery():
    rt,_,o,h,principal=notification_app()
    with rt.write_fence.operation():
        event=notify(principal)
        rt.event_processor.dispatch_with_evidence(event)
        before=state(rt)
        changed=SystemEventFactory().create(event_id=event.id,event_type=event.type,timestamp=event.timestamp,
            simulation_tick=event.simulation_tick,participants=event.participants,
            changes=[{'text':'different content'}],metadata=event.metadata)
        with pytest.raises((PermissionError,ValueError)): rt.event_processor.dispatch_with_evidence(changed)
        assert state(rt)==before and h.get_event(event.id)==event


@pytest.mark.parametrize('defect',['write','fact','missing_fact'])
def test_input_capability_does_not_authorize_extra_world_or_fact_effects(defect):
    from cognitive_world.core.update import WorldUpdate
    from cognitive_world.observation.observable import ObservableFactDraft
    rt,_,_,h,principal=notification_app()
    handler=rt.event_processor._handlers['system_notification']
    if defect=='write':
        handler.handle_with_world_state=lambda *args: WorldUpdate('facts','update',{'unauthorized':True})
    else:
        handler.observable_facts=lambda *args: (() if defect=='missing_fact' else (
            ObservableFactDraft('system_notification','system_notification_delivered','not authorized',
                subject_ref='npc-b',location_id='room'),))
    with rt.write_fence.operation():
        event=notify(principal)
        before=state(rt)
        with pytest.raises(PermissionError): rt.event_processor.dispatch_with_evidence(event)
        assert state(rt)==before and h.get_event(event.id) is None
