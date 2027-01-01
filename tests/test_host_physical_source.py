"""Production-boundary attacks against the finite Boolean host source."""
from copy import deepcopy
from dataclasses import replace
from concurrent.futures import ThreadPoolExecutor
import pytest

from test_pluggable_physics import Host, document
from cognitive_world.decision import ActionPipeline, ActionProposal
from cognitive_world.event import EventFactory
from cognitive_world.resolution.action_flow import ActionResolutionFlow
from cognitive_world.physics.adapter import StateTransitionResolutionEngine
from cognitive_world.runtime.host_physical import HostPhysicalService


def attempt(h, ident='physical-request', operation='operate', target=None, actor=None):
    return ActionPipeline().create_attempt(ActionProposal(ident,actor or h.owner,'Interact',
        ['object:'+(target or h.target)],{'method':'operate the installed control','physical_operation':operation}))


def state(h):
    p=h.runtime.event_processor;w=p.world_state
    return deepcopy((dict(w.entities),dict(w.locations),dict(w.relationships),dict(w.facts),
                     p.event_history.get_events(),p.observation_store.all()))


def test_valid_host_operation_and_exact_completed_duplicate():
    h=Host();s=h.physical_source;p=h.runtime.event_processor;a=attempt(h)
    with h.runtime.write_fence.operation():
        result,event=s.prepare(a)
        assert result.success and not h.value()
        evidence=p.dispatch_with_evidence(event);after=state(h)
        assert p.dispatch_with_evidence(event)==evidence and state(h)==after
        with pytest.raises(PermissionError):s.prepare(a)
    assert h.value() and len(p.event_history.get_events())==3


@pytest.mark.parametrize('defect',['absent','scope','actor','denial','exception','constructor','no_authorization'])
def test_issuance_fails_closed(defect):
    h=Host();s=h.physical_source;p=h.runtime.event_processor;a=attempt(h);before=state(h)
    with h.runtime.write_fence.operation():
        with pytest.raises(PermissionError if defect!='exception' else RuntimeError):
            if defect=='constructor':HostPhysicalService(h.runtime,s.policy,s.actors,s.operations,installation=object())
            elif defect=='absent':
                p.host_physical_service=None;s.prepare(a)
            elif defect=='scope':s.prepare(attempt(h,operation='unknown'))
            elif defect=='actor':s.prepare(attempt(h,actor='other'))
            elif defect in {'denial','exception'}:
                def policy(*args):
                    if defect=='exception':raise RuntimeError('policy unavailable')
                    return False
                s.policy.authorize_physical=policy
                s.prepare(a)
            else:
                ActionResolutionFlow(StateTransitionResolutionEngine(p.world_state,p.event_history),
                    world_state=p.world_state,event_history=p.event_history).execute_with_result(
                        a,simulation_tick=p.simulation_clock.capture())
    assert state(h)==before and not s._entries


@pytest.mark.parametrize('defect',['event','receipt','category','processor','runtime','timeline',
    'generation','session','tick','permit','state','provenance','actor_removed','actor_replaced'])
def test_final_processor_rejects_stale_or_substituted_source(defect):
    h=Host();s=h.physical_source;p=h.runtime.event_processor;rt=h.runtime
    with rt.write_fence.operation():
        a=attempt(h);_,event=s.prepare(a)
        if defect=='event':event.changes[0]['outcome']='substitution'
        elif defect=='receipt':event._action_execution_receipt=object()
        elif defect=='category':
            from cognitive_world.dialogue.source import _InputReceipt
            event._action_execution_receipt=_InputReceipt(object(),p,object())
        elif defect=='processor':
            foreign=Host().runtime.event_processor
            before=state(h)
            with pytest.raises(PermissionError):foreign.dispatch_with_evidence(event)
            assert state(h)==before
            return
        elif defect=='runtime':rt.event_processor=Host().runtime.event_processor
        elif defect=='timeline':p.event_history.timeline_id='sibling'
        elif defect=='session':rt.write_fence.session_id='other'
        elif defect=='tick':rt.context.clock.advance(1)
        elif defect in {'actor_removed','actor_replaced'}:
            p.agent_registry.remove(h.owner)
            if defect=='actor_replaced':
                from cognitive_world.agent.runtime_agent import RuntimeAgent
                p.agent_registry.register(RuntimeAgent(h.owner))
        elif defect in {'state','provenance'}:
            # A real formal transition changes both the value and its origin.
            _,other=s.prepare(attempt(h,ident='intervening'))
            p.dispatch_with_evidence(other)
        if defect in {'generation','permit'}:
            pending=event
        else:
            before=state(h)
            with pytest.raises((PermissionError,ValueError)):p.dispatch_with_evidence(event)
            assert state(h)==before
            return
    if defect=='generation':
        rt.write_fence.freeze_and_advance();rt.write_fence.unfreeze()
    before=state(h)
    with rt.write_fence.operation(),pytest.raises(PermissionError):p.dispatch_with_evidence(pending)
    assert state(h)==before


@pytest.mark.parametrize('defect',['actor','target','operation','method','attempt','release','transfer'])
def test_factory_cannot_substitute_the_authorized_attempt(defect):
    h=Host();s=h.physical_source;p=h.runtime.event_processor;a=attempt(h);before=state(h)
    with h.runtime.write_fence.operation(),s.authorize_request(a):
        values=list(a._resolution_snapshot())
        if defect=='actor':values[1]='other'
        elif defect=='target':values[4]=['object:'+h.panel]
        elif defect=='operation':values[5]['physical_operation']='reverse'
        elif defect=='method':values[5]['method']='another method'
        elif defect=='attempt':values[0]='another-attempt'
        else:values[3]=defect
        from cognitive_world.decision.attempt import Attempt
        changed=Attempt(values[0],values[1],values[2],values[3],values[4],values[5],values[6],
            intent_id=values[7],initiator_id=values[8])
        # A controlled result is not permission, even when it claims success.
        from _trusted_event_support import FixedResolutionEngine
        from cognitive_world.resolution.engine import ResolutionDecision
        result=FixedResolutionEngine(ResolutionDecision(True,'test')).resolve(changed)
        with pytest.raises(PermissionError):EventFactory().create_from_resolution(result)
    assert state(h)==before


def test_concurrent_duplicate_request_has_one_effect():
    h=Host();s=h.physical_source;a=attempt(h);p=h.runtime.event_processor
    def run():
        with h.runtime.write_fence.operation():
            try:
                _,event=s.prepare(a);p.dispatch_with_evidence(event);return 'applied'
            except PermissionError:return 'rejected'
    with ThreadPoolExecutor(max_workers=2) as pool:
        results=list(pool.map(lambda _:run(),range(2)))
    assert sorted(results)==['applied','rejected']
    assert h.value() and len(p.event_history.get_events())==3
    assert len(p.observation_store.all())==1


def test_domain_failure_does_not_gain_success_from_host_approval():
    data=document();data['objects'][1]['physical_state']['properties'][0]['value']=False
    h=Host(data)
    result,event=h.run()
    assert result.confirmed and not result.success and not h.value()
    assert event.changes==[{'success':False,'outcome':'physical preconditions not met'}]
    assert h.runtime.event_processor.observation_store.all()==()


def player_app():
    from cognitive_world.runtime.context import PlayerSessionBinding,PlayerMode
    from cognitive_world.player import PlayerActionService,PlayerActionRequest
    from cognitive_world.presentation import InMemoryChatOutputGateway
    from cognitive_world.event import SystemEventFactory
    from cognitive_world.resolution.causal import MethodBasedResolutionEngine
    # Independent player application: bootstrap lights before first processing,
    # with no NPC issuer and no host physical capability at all.
    from cognitive_world.content import ContentRegistry,ContentValidator,ContentInstantiator,parse_generation_proposal
    from cognitive_world.core.world_state import WorldState
    from cognitive_world.cognition import CognitionContainer
    from cognitive_world.agent.registry import AgentRegistry
    from cognitive_world.observation.store import ObservationStore
    from cognitive_world.event import EventProcessor,EventHistory
    from cognitive_world.runtime.clock import SimulationClock
    from cognitive_world.runtime.context import RuntimeContext
    from cognitive_world.runtime.runtime import SimulationRuntime
    from cognitive_world.safety.governance import UniversalSafetyGovernance
    from types import SimpleNamespace
    import json
    registry=ContentRegistry(ContentValidator(UniversalSafetyGovernance()))
    registry.register(parse_generation_proposal(json.dumps(document())))
    world,cognition,agents=WorldState(),CognitionContainer(),AgentRegistry()
    ContentInstantiator(registry).instantiate('visit','one','physical',world=world,cognition=cognition,agents=agents)
    world.load_environment_data('physical:one:location:far',{'light_on':True})
    c=RuntimeContext(SimulationClock(),world,EventHistory(timeline_id='player-boolean'),
        agent_registry=agents,observation_store=ObservationStore())
    p=EventProcessor(world_state=world,event_history=c.event_history,simulation_clock=c.clock,
        agent_registry=agents,observation_store=c.observation_store)
    rt=SimulationRuntime(c,event_processor=p,allow_environment_provider_discovery=False)
    h=SimpleNamespace(runtime=rt,owner='physical:one:agent:worker',target='physical:one:object:handle',
        value=lambda:world.get_entity('physical:one:object:panel').state['physical'].get('open').value)
    c.player_session=PlayerSessionBinding('boolean-player','player',PlayerMode.ROLEPLAY,controlled_agent_id=h.owner)
    with rt.write_fence.operation():
        p.dispatch_with_evidence(SystemEventFactory().create(event_id='know-control',event_type='object_observed',
            timestamp='',simulation_tick=c.clock.current_time,participants=[h.owner],
            changes=[{'entity_id':h.target,'observer_id':h.owner,'precision':'detail'}]))
    service=PlayerActionService(c,p,ActionPipeline(),ActionResolutionFlow(MethodBasedResolutionEngine(c.world_state)),
        InMemoryChatOutputGateway(c),world_id='physical')
    request=PlayerActionRequest('operate','boolean-player','physical','Interact','operate the control',
        'object:'+h.target,physical_operation='operate')
    return service,h,request


def test_player_boolean_uses_independent_authenticated_source():
    service,h,request=player_app();c=h.runtime.context
    result=service.submit(request)
    assert result.status in {'resolved','resolved_no_visible_change'} and h.value()
    count=len(c.event_history.get_events());assert service.submit(request)==result
    assert len(c.event_history.get_events())==count
    with pytest.raises(PermissionError):service.submit(replace(request,physical_operation='other'))


@pytest.mark.parametrize('field,value',[('physical_operation','other'),('target_ref','object:unknown'),
    ('session_id','other'),('method','substituted')])
def test_player_boolean_request_cannot_change_after_issuance(field,value,monkeypatch):
    service,h,request=player_app();p=service.processor
    before=state(h);dispatch=p.dispatch_with_evidence
    def changed(event):
        if event.type=='resolution':object.__setattr__(request,field,value)
        return dispatch(event)
    monkeypatch.setattr(p,'dispatch_with_evidence',changed)
    with pytest.raises(PermissionError):service.submit(request)
    assert state(h)==before and not h.value()


def test_legacy_player_digest_is_unchanged():
    import json
    from hashlib import sha256
    from cognitive_world.player import PlayerActionRequest,PlayerActionService
    req=PlayerActionRequest('r','s','w','i','m','object:x')
    legacy=sha256(json.dumps(('s','w','i','m','object:x'),ensure_ascii=False).encode('utf-8')).hexdigest()
    assert PlayerActionService._digest(req)==legacy
    assert PlayerActionService._digest(replace(req,physical_operation='operate'))!=legacy


def test_restore_and_real_siblings_do_not_inherit_pending_physical_permission(tmp_path):
    from test_item_take import save
    from test_runtime_reconstruction import _dependency_manifest
    from cognitive_world.runtime.cold_restore import ColdRuntimePublisher
    from cognitive_world.runtime.recovery import ActiveRuntimeSlot,RestoreCoordinator
    h=Host();p=h.runtime.event_processor
    manager,saved=save(h,tmp_path/'save')
    with h.runtime.write_fence.operation():_,pending=h.physical_source.prepare(attempt(h))
    class Assembler:
        def assemble(self,inputs):
            self.host=Host(inputs=inputs,trust=h.trust)
            return self.host.runtime
    cold=Assembler()
    ColdRuntimePublisher().activate(manager.stage_cold_resume(saved.save_id,timeline_id=saved.timeline_id,
        assembler=cold,dependencies=_dependency_manifest()))
    assert getattr(cold.host.runtime.event_processor,'host_physical_service',None) is None
    cold_before=state(cold.host)
    with cold.host.runtime.write_fence.operation(),pytest.raises(PermissionError):
        cold.host.runtime.event_processor.dispatch_with_evidence(pending)
    assert state(cold.host)==cold_before
    a,b=Assembler(),Assembler()
    for name,assembler,parent in (('physical-a',a,h.runtime),('physical-b',b,cold.host.runtime)):
        active=ActiveRuntimeSlot(parent)
        RestoreCoordinator(active).activate(manager.stage_restore(saved.save_id,timeline_id=saved.timeline_id,
            active_runtime=active.current,assembler=assembler,dependencies=_dependency_manifest(),new_timeline_id=name))
    for restored in (a.host,b.host):
        assert getattr(restored.runtime.event_processor,'host_physical_service',None) is None
        before=state(restored)
        with restored.runtime.write_fence.operation(),pytest.raises(PermissionError):
            restored.runtime.event_processor.dispatch_with_evidence(pending)
        assert state(restored)==before
    # Fresh explicit application policy can operate independently in each
    # restored branch; shared structure identity does not share a live receipt.
    assert a.host.run()[0].success and a.host.value()
    assert not b.host.value() and not cold.host.value()
    assert b.host.run()[0].success and b.host.value()
    assert a.host.runtime.context.event_history.get_events()[-1].id != b.host.runtime.context.event_history.get_events()[-1].id


def test_aba_equal_values_do_not_restore_old_physical_authorization():
    data=document()
    data['scenarios'][0]['physical_rules'][0]['conditions']=[]
    data['scenarios'][0]['physical_rules'][0]['relations']=[]
    rule=deepcopy(data['scenarios'][0]['physical_rules'][0])
    rule.update(rule_id='explicit-reverse',operation='reverse',expected=True,replacement=False)
    data['scenarios'][0]['physical_rules'].append(rule)
    h=Host(data);p=h.runtime.event_processor
    with h.runtime.write_fence.operation():
        _,pending=h.prepare();original=h.runtime.context.world_state.entities
        _,first=h.prepare();p.dispatch_with_evidence(first)
        _,reverse=h.prepare(operation='reverse');p.dispatch_with_evidence(reverse)
        assert not h.value() and h.runtime.context.world_state.entities==original
        before=state(h)
        with pytest.raises(PermissionError,match='stale physical read'):p.dispatch_with_evidence(pending)
        assert state(h)==before


def test_policy_receives_detached_values_not_authorization_frame():
    h=Host();s=h.physical_source
    def policy(request,snapshot,captured):
        snapshot[5]['method']='policy tried to modify input'
        return True
    s.policy.authorize_physical=policy
    with h.runtime.write_fence.operation():
        result,event=s.prepare(attempt(h));h.runtime.event_processor.dispatch_with_evidence(event)
    assert result.success and h.value()


def test_player_unobserved_target_has_no_boolean_execution():
    service,h,request=player_app()
    before=state(h)
    with pytest.raises(PermissionError):service.submit(replace(request,target_ref='object:unknown'))
    assert state(h)==before and not h.value()


def test_json_default_does_not_authorize_automation(capsys):
    from pathlib import Path
    from cognitive_world.examples.json_objects import run
    c=run(Path(__file__).parents[1]/'examples/data/physical_assembly.json','visit')
    assert c.world_state.get_entity('local:demo:object:panel').state['physical'].get('open').value is False
    assert not any(e.type=='resolution' for e in c.event_history.get_events())
    assert 'Physical transition not authorized' in capsys.readouterr().out


def test_installation_cannot_infer_or_expand_operation_scope():
    from anchor_desktop.host import _install_host_physical
    h=Host();p=h.runtime.event_processor;p.host_physical_service=None
    with pytest.raises(PermissionError):_install_host_physical(h.runtime,h.physical_policy,(h.owner,),())
    with pytest.raises(PermissionError):_install_host_physical(h.runtime,h.physical_policy,(h.owner,),
        ((h.target,'invented','invented'),))
    assert getattr(p,'host_physical_service',None) is None


@pytest.mark.parametrize('after_write',[False,True])
def test_physical_apply_fault_requires_recovery_not_authorization_replay(after_write,monkeypatch):
    h=Host();rt=h.runtime;p=rt.event_processor;world=rt.context.world_state
    apply=world.apply_event
    with rt.write_fence.operation():
        _,event=h.prepare()
        def fail(event,update):
            if after_write:apply(event,update)
            raise OSError('injected uncertain physical publication')
        monkeypatch.setattr(world,'apply_event',fail)
        with pytest.raises(OSError):p.dispatch_with_evidence(event)
        assert p.event_history.requires_recovery() and rt.write_fence.recovery_required
        assert p.event_history.get_event(event.id) is None and p.observation_store.all()==()
        assert h.value() is after_write
        before=state(h)
        with pytest.raises((PermissionError,RuntimeError)):p.dispatch_with_evidence(event)
        assert state(h)==before


@pytest.mark.parametrize('mismatch',['actor','target','operation','rule_id'])
def test_real_json_root_rejects_mismatched_automation_scope(mismatch,tmp_path,monkeypatch):
    import json
    import anchor_desktop.host as root
    from cognitive_world.examples.json_objects import run
    data=document()
    rule=data['scenarios'][0]['physical_rules'][0]
    rule['conditions']=[];rule['relations']=[]
    data['scenarios'][0]['characters'].append(['watcher','worker','far'])
    path=tmp_path/'authored.json';path.write_text(json.dumps(data),encoding='utf-8')
    captured=[];install=root._install_host_physical
    def observe(runtime,policy,actors,scope):
        captured.append((runtime,deepcopy(dict(runtime.context.world_state.entities))))
        return install(runtime,policy,actors,scope)
    monkeypatch.setattr(root,'_install_host_physical',observe)
    class ExplicitTestPolicy:
        def authorize_physical(self,*args):pytest.fail('out-of-scope request reached policy')
    target=rule['target_ref'].split(':',1)[1]
    scope=(target if mismatch!='target' else 'panel',
        rule['operation'] if mismatch!='operation' else 'uninstalled',
        rule['rule_id'] if mismatch!='rule_id' else 'different-rule')
    with pytest.raises(PermissionError):
        run(path,'visit',host_physical_policy=ExplicitTestPolicy(),host_physical_scope=(scope,),
            host_physical_actor_keys=('watcher' if mismatch=='actor' else 'worker',))
    rt,before=captured[0]
    assert rt.context.world_state.entities==before
    assert not any(e.type=='resolution' for e in rt.context.event_history.get_events())
    assert not any(o.content.predicate=='boolean_transition_applied' for o in rt.context.observation_store.all())
    service=getattr(rt.event_processor,'host_physical_service',None)
    assert service is None or not service._entries


def test_factory_second_call_cannot_issue_another_physical_event():
    h=Host();s=h.physical_source;p=h.runtime.event_processor;a=attempt(h);before=state(h)
    with h.runtime.write_fence.operation(),s.authorize_request(a):
        engine=StateTransitionResolutionEngine(p.world_state,p.event_history)
        engine.simulation_time=p.simulation_clock.capture()
        result=engine.resolve(a)
        event=EventFactory().create_from_resolution(result)
        with pytest.raises(PermissionError):EventFactory().create_from_resolution(result)
        assert state(h)==before
        p.dispatch_with_evidence(event)
        assert h.value() and len(p.event_history.get_events())==3


@pytest.mark.parametrize('defect',['extra_entity','wrong_target','metadata','failure_write'])
def test_boolean_source_does_not_authorize_a_handlers_extra_writes(defect):
    from cognitive_world.event.environment import ResolutionEffectsHandler
    from cognitive_world.core.update import WorldUpdate
    data=document()
    if defect=='failure_write':data['objects'][1]['physical_state']['properties'][0]['value']=False
    h=Host(data);p=h.runtime.event_processor
    class WrongWrite(ResolutionEffectsHandler):
        def handle_with_world_state(self,event,world):
            update=super().handle_with_world_state(event,world)
            if defect=='extra_entity':update.payload[h.target]=world.get_entity(h.target)
            elif defect=='wrong_target':return WorldUpdate('facts','update',{'unrelated':'effect'})
            elif defect=='metadata':update.metadata['authorized']=True
            else:return WorldUpdate('facts','update',{'unauthorized':'failure effect'})
            return update
    wrong=WrongWrite();wrong.processor=p
    p.register_handler('resolution',wrong)
    with h.runtime.write_fence.operation():
        _,event=h.prepare();before=state(h)
        with pytest.raises(PermissionError,match='complete exact update'):p.dispatch_with_evidence(event)
        assert state(h)==before and not h.value()
        assert not p.event_history.requires_recovery() and not h.runtime.write_fence.recovery_required


def test_registry_membership_is_held_through_formal_boolean_application(monkeypatch):
    from threading import Thread,Event
    h=Host();p=h.runtime.event_processor;registry=p.agent_registry
    started,finished=Event(),Event();world=p.world_state;apply=world.apply_event
    def remove():
        started.set();registry.remove(h.owner);finished.set()
    worker=Thread(target=remove)
    def checked(event,update):
        worker.start();assert started.wait(2)
        assert not finished.wait(.05)
        return apply(event,update)
    monkeypatch.setattr(world,'apply_event',checked)
    with h.runtime.write_fence.operation():
        _,event=h.prepare();p.dispatch_with_evidence(event)
    worker.join(3)
    assert finished.is_set() and not worker.is_alive()
    assert h.value() and registry.get(h.owner) is None
    assert p.event_history.get_event(event.id)==event and len(p.observation_store.all())==1
