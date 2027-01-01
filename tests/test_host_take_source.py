"""Application installation, request approval and formal Take boundaries."""
from copy import deepcopy
from dataclasses import replace
import pytest
from cognitive_world.cognition.runtime import CognitionState
from cognitive_world.decision.attempt import Attempt
from cognitive_world.runtime.host_take import HostTakeService, _TakeReceipt
from cognitive_world.event.factory import EventFactory
from test_item_take import make_host
from anchor_desktop.host import _install_host_take


class Policy:
    def __init__(self, actor, item): self.actor, self.item = actor, item
    def authorize_take(self, request, snapshot, captured):
        return request.actor_id == self.actor and request.item_id == self.item


def app(eligible=True):
    h = make_host(eligible=eligible)
    p = h.runtime.event_processor
    service = _install_host_take(p, Policy(h.owner, h.panel), (h.owner,))
    a = Attempt('host-take', h.owner, 'host-request', 'take', ['object:'+h.panel],
                {'item_operation':'take', 'method':'take the item'})
    return h, p, service, a


def snap(p):
    w=p.world_state
    return deepcopy((dict(w.entities),dict(w.locations),dict(w.relationships),p.event_history.get_events()))


def test_real_authorized_take_and_exact_committed_retry():
    h,p,s,a=app()
    with p.write_fence.operation():
        result,event=s.prepare(a)
        assert result.success
        old_owner=p.world_state.get_entity(h.panel).owner_id
        evidence=p.dispatch_with_evidence(event)
        after=snap(p)
        assert p.dispatch_with_evidence(event)==evidence and snap(p)==after
        assert p.world_state.get_location(h.panel)==h.owner
        assert p.world_state.get_entity(h.panel).owner_id==old_owner
        with pytest.raises(PermissionError): s.prepare(a)
        assert snap(p)==after


def test_host_approval_does_not_override_domain_rejection():
    h,p,s,a=app(False)
    with p.write_fence.operation():
        before=snap(p)
        result,event=s.prepare(a)
        assert result.confirmed and result.success is False
        p.dispatch_with_evidence(event)
        assert dict(p.world_state.locations)==before[1]
        assert dict(p.world_state.relationships)==before[2]
        assert p.event_history.get_event(event.id)==event


@pytest.mark.parametrize('attack',['actor','item','operation','release','transfer','no_permit','removed','policy','declined','exception','forged_installation'])
def test_issuance_fail_closed(attack):
    h,p,s,a=app()
    before=snap(p)
    if attack=='no_permit':
        with pytest.raises(PermissionError): s.prepare(a)
    else:
        with p.write_fence.operation():
            if attack=='actor': a=Attempt('other','foreign','p','take',a.target_refs,a.parameters)
            elif attack=='item': a=Attempt('other',h.owner,'p','take',['object:foreign'],a.parameters)
            elif attack in {'operation','release','transfer'}:
                a=Attempt('other',h.owner,'p',attack,a.target_refs,a.parameters)
            elif attack=='removed': p.host_take_service=None
            elif attack=='policy': s.policy=Policy(h.owner,h.panel)
            elif attack in {'declined','exception'}:
                def deny(*args):
                    if attack=='exception': raise RuntimeError('policy failure')
                    return False
                s.policy.authorize_take=deny
            with pytest.raises((PermissionError,RuntimeError)):
                if attack=='forged_installation':
                    HostTakeService(p,s.policy,frozenset((h.owner,)),installation=object())
                else: s.prepare(a)
    assert snap(p)==before and not s._requests


@pytest.mark.parametrize('attack',['missing','forged','event','resolution','tick','timeline','generation','session','policy','processor'])
def test_final_processor_rechecks_exact_receipt_and_lifecycle(attack):
    h,p,s,a=app()
    with p.write_fence.operation():
        result,event=s.prepare(a)
        if attack=='missing': del event._action_execution_receipt
        elif attack=='forged': event._action_execution_receipt={'authorized':True}
        elif attack=='event': event.metadata['unexpected']='changed'
        elif attack=='resolution': result._metadata['unexpected']='changed'
        elif attack=='tick': p.simulation_clock.advance(1)
        elif attack=='timeline': p.event_history.timeline_id='sibling'
        elif attack=='generation': p.write_fence.freeze_and_advance();p.write_fence.unfreeze()
        elif attack=='session': p.write_fence.session_id='foreign'
        elif attack=='policy': s.policy=Policy(h.owner,h.panel)
        else: p.host_take_service=object()
        before=snap(p)
        with pytest.raises((PermissionError, ValueError)): p.dispatch_with_evidence(event)
        assert snap(p)==before and p.event_history.get_event(event.id) is None


def test_direct_factory_cannot_issue_or_reuse_host_source():
    h,p,s,a=app()
    with p.write_fence.operation():
        result,event=s.prepare(a)
        before=snap(p)
        with pytest.raises(PermissionError): EventFactory().create_from_resolution(result)
        fake=replace(event._action_execution_receipt,request=object())
        event._action_execution_receipt=fake
        with pytest.raises(PermissionError): p.dispatch_with_evidence(event)
        assert snap(p)==before


def test_pending_source_does_not_enter_new_operation():
    h,p,s,a=app()
    with p.write_fence.operation(): _,event=s.prepare(a)
    with p.write_fence.operation():
        before=snap(p)
        with pytest.raises(PermissionError): p.dispatch_with_evidence(event)
        assert snap(p)==before


def test_concurrent_same_request_has_one_formal_effect():
    from contextvars import copy_context
    from concurrent.futures import ThreadPoolExecutor
    h,p,s,a=app()
    with p.write_fence.operation():
        before=len(p.event_history.get_events())
        def run():
            try:
                _,event=s.prepare(a)
                p.dispatch_with_evidence(event)
                return 'committed'
            except PermissionError:
                return 'rejected'
        contexts=[copy_context(),copy_context()]
        with ThreadPoolExecutor(max_workers=2) as pool:
            results=list(pool.map(lambda ctx:ctx.run(run),contexts))
        assert sorted(results)==['committed','rejected']
        assert len(p.event_history.get_events())==before+1
        assert p.world_state.get_location(h.panel)==h.owner


def test_cold_restore_and_child_do_not_restore_pending_permission(tmp_path):
    from test_item_take import save
    from test_pluggable_physics import Host
    from test_runtime_reconstruction import _dependency_manifest
    from cognitive_world.runtime.cold_restore import ColdRuntimePublisher
    from cognitive_world.runtime.recovery import RestoreCoordinator, ActiveRuntimeSlot
    h,p,s,a=app()
    manager,saved=save(h,tmp_path/'save')
    with p.write_fence.operation(): _,pending=s.prepare(a)
    class Assembler:
        def assemble(self,inputs):
            self.host=Host(inputs=inputs,trust=h.trust)
            return self.host.runtime
    cold=Assembler()
    ColdRuntimePublisher().activate(manager.stage_cold_resume(saved.save_id,
        timeline_id=saved.timeline_id,assembler=cold,dependencies=_dependency_manifest()))
    child=Assembler()
    RestoreCoordinator(ActiveRuntimeSlot(h.runtime)).activate(manager.stage_restore(saved.save_id,
        active_runtime=h.runtime, timeline_id=saved.timeline_id,assembler=child,dependencies=_dependency_manifest()))
    for restored in (cold.host.runtime,child.host.runtime):
        target=restored.event_processor
        assert getattr(target,'host_take_service',None) is None
        before=snap(target)
        with restored.write_fence.operation(),pytest.raises(PermissionError):
            target.dispatch_with_evidence(pending)
        assert snap(target)==before


@pytest.mark.parametrize('attack',['actor','item','method','payload','attempt','proposal','release','transfer'])
def test_authorized_scope_rejects_substituted_attempt(attack):
    from cognitive_world.items.take import ItemTakeResolutionEngine
    h,p,s,a=app()
    values=list(a._resolution_snapshot())
    if attack=='actor': values[1]='physical:one:agent:watcher'
    elif attack=='item': values[4]=['object:'+h.target]
    elif attack=='method': values[5]['method']='different'
    elif attack=='payload': values[5]['domain_payload']={'forged':True}
    elif attack=='attempt': values[0]='another-request'
    elif attack=='proposal': values[2]='another-proposal'
    else: values[3]=attack
    changed=Attempt(*values[:7],intent_id=values[7],initiator_id=values[8])
    before=snap(p)
    with p.write_fence.operation():
        with pytest.raises((PermissionError,ValueError)):
            with s.authorize_request(a):
                engine=ItemTakeResolutionEngine(p.world_state,p.event_history,p.agent_registry,p.take_policy)
                engine.simulation_time=p.simulation_clock.capture()
                result=engine.resolve(changed)
                EventFactory().create_from_resolution(result)
        assert snap(p)==before
    assert all(frame['result'] is None for frame in s._requests.values())


def test_real_application_composition_is_opt_in():
    from pathlib import Path
    from anchor_desktop.host import start_new_world
    from anchor_desktop.world_packages import WorldPackageCatalog
    from cognitive_world.core.persistence import HmacPersistenceTrust
    from cognitive_world.items.take import TakePolicy
    packages=Path(__file__).parents[1]/'src'/'anchor_desktop'/'worlds'
    package=WorldPackageCatalog(packages).package('rain-harbor')
    class Deny:
        def authorize_take(self,*args): return False
    ordinary=start_new_world(package,trust=HmacPersistenceTrust(b'ordinary-test'*3))
    try:
        assert ordinary.runtime.event_processor.host_take_service is None
    finally: ordinary.close()
    installed=start_new_world(package,trust=HmacPersistenceTrust(b'installed-test'*3),
        host_take_policy=Deny(),host_take_actor_keys=(package.player_character_key,),
        take_policy=TakePolicy(1,'takeable','manual_manipulation'))
    try:
        service=installed.runtime.event_processor.host_take_service
        assert type(service) is HostTakeService
        assert service.actors==frozenset((installed.runtime.context.player_session.controlled_agent_id,))
    finally: installed.close()
