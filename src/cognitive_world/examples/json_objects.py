"""Run any supported v2 content file through installed object/door/observation paths.

This developer host initializes lit observation rooms explicitly. It is not a new
player-input API, visual geometry model or general interaction coordinator.
"""
import argparse
from pathlib import Path
from cognitive_world.content import ContentRegistry, ContentValidator, ContentInstantiator, parse_generation_proposal
from cognitive_world.core.world_state import WorldState
from cognitive_world.cognition.container import CognitionContainer
from cognitive_world.agent.registry import AgentRegistry
from cognitive_world.core.persistence import HmacPersistenceTrust
from cognitive_world.event import EventProcessor, EventHistory, SystemEventFactory
from cognitive_world.observation.store import ObservationStore
from cognitive_world.runtime.clock import SimulationClock
from cognitive_world.runtime.context import RuntimeContext
from cognitive_world.presentation import PresentationPipeline, InMemoryChatOutputGateway
from cognitive_world.decision import ActionPipeline, ActionProposal
from cognitive_world.resolution.action_flow import ActionResolutionFlow
from cognitive_world.resolution.causal import MethodBasedResolutionEngine


def run(path, scenario_id, *, observer_key=None, approach=False,
        host_physical_policy=None, host_physical_scope=(), host_physical_actor_keys=()):
    from cognitive_world.safety.governance import UniversalSafetyGovernance
    registry = ContentRegistry(ContentValidator(UniversalSafetyGovernance()))
    proposal = parse_generation_proposal(Path(path).read_text(encoding="utf-8"))
    registry.register(proposal)
    template = registry.scenario(scenario_id)
    world, cognition, agents = WorldState(), CognitionContainer(), AgentRegistry()
    instance = ContentInstantiator(registry).instantiate(scenario_id, "demo", "local",
        world=world, cognition=cognition, agents=agents)
    for location in instance.locations:
        world.load_environment_data(location.instance_id, {"light_on": True})
    keys = [key for key, _, _ in template.characters]
    index = keys.index(observer_key) if observer_key is not None else 0
    actor = instance.characters[index].agent_id
    history, clock, observations = EventHistory(timeline_id="json-demo"), SimulationClock(), ObservationStore()
    # Ephemeral process-local demo signing; no trust material is written to disk.
    import secrets
    processor = EventProcessor(world_state=world, event_history=history, simulation_clock=clock,
        agent_registry=agents, observation_store=observations,
        persistence_trust=HmacPersistenceTrust(secrets.token_bytes(32)))
    context = RuntimeContext(clock, world, history, agent_registry=agents, observation_store=observations)
    from anchor_desktop.host import _assemble_player_runtime
    from cognitive_world.player import PlayerActionService, PlayerActionRequest
    runtime = _assemble_player_runtime(context, player_id="player", actor_id=actor,
        event_processor=processor, allow_environment_provider_discovery=False)
    player = PlayerActionService(context, processor, ActionPipeline(),
        ActionResolutionFlow(MethodBasedResolutionEngine(world_state=world), world_state=world),
        InMemoryChatOutputGateway(context), world_id="local")
    physical = None
    if host_physical_policy is not None:
        from anchor_desktop.host import _install_host_physical
        # Caller explicitly chooses automation, scope and policy. Rules alone
        # never install authorization; local object keys resolve at composition.
        scope = tuple((f'local:demo:object:{key}', op, rule) for key, op, rule in host_physical_scope)
        if not host_physical_actor_keys or any(key not in keys for key in host_physical_actor_keys):
            raise PermissionError('explicit canonical host physical Actor keys required')
        physical = _install_host_physical(runtime, host_physical_policy,
            tuple(instance.characters[keys.index(key)].agent_id for key in host_physical_actor_keys),scope)
    elif host_physical_scope or host_physical_actor_keys:
        raise PermissionError('physical scope requires an explicit application policy')

    def player_action(request_id, target, method, tools=()):
        prior = len(history.get_events())
        with runtime.write_fence.operation():
            observed = SystemEventFactory().create(event_id='known:' + request_id,
                event_type='environment_state_observed', timestamp='', simulation_tick=clock.current_time,
                changes=[{'environment_id':target}])
            processor.dispatch_with_evidence(observed)
            outcome = player.submit(PlayerActionRequest(request_id, context.player_session.session_id,
                'local', method, method, target, tools=tools))
        events = tuple(e for e in history.get_events()[prior:] if e.type=='resolution')
        if len(events)>1:
            raise RuntimeError('one example request produced multiple action records')
        return outcome, events[0] if events else None

    presentation = PresentationPipeline.for_runtime(context, InMemoryChatOutputGateway(context))
    for key, _, _, _ in template.objects:
        for precision in ("coarse", "detail"):
            event = SystemEventFactory().create(event_id=f"view:{key}:{precision}",
                event_type="object_observed", timestamp="", simulation_tick=clock.current_time,
                participants=[actor], changes=[{"entity_id":f"local:demo:object:{key}",
                    "observer_id":actor,"precision":precision}])
            processor.dispatch_with_evidence(event)
            for message in presentation.publish_event(event.id).messages:
                print(message.content)
    if approach:
        # One explicitly requested existing passage step, never a generated move.
        from cognitive_world.core.passage import PassageState
        route = next((state for state in world.environment.values() if isinstance(state, PassageState)
                      and state.source_location_id == world.locations.get(actor)), None)
        if route is None:
            raise ValueError("no installed passage supports this approach")
        outcome,event = player_action('approach', route.passage_id, 'walk through the passage')
        for message in outcome.messages:
            print(message)
        if event is not None and event.changes[0]['success']:
            for key, _, _, _ in template.objects:
                query = SystemEventFactory().create(event_id=f"view:{key}:after-approach",
                    event_type="object_observed", timestamp="", simulation_tick=clock.current_time,
                    participants=[actor], changes=[{"entity_id":f"local:demo:object:{key}",
                        "observer_id":actor,"precision":"detail"}])
                processor.dispatch_with_evidence(query)
                for message in presentation.publish_event(query.id).messages:
                    print(message.content)
    # Offer the existing installed method, not a narrative assertion of success.
    for target, state in world.environment.items():
        from cognitive_world.core.door import DoorState
        if not isinstance(state, DoorState):
            continue
        outcome,event = player_action('try:' + target, target, 'use key to unlock and open the door',
            () if state.key_id is None else (state.key_id,))
        for message in outcome.messages:
            print(message)
        print("Committed door result:", event.changes[0]['success'] if event is not None else 'unresolved')
    # Developer diagnostics only: these are not authorized player observations.
    # The same content-defined operation can use a different compatible engine.
    for entity in world.entities.values():
        for rule in entity.attributes.get("physical_rules", ()):
            if physical is None or (entity.id, rule.operation, rule.rule_id) not in physical.operations:
                print('Physical transition not authorized:', rule.operation)
                continue
            attempt = ActionPipeline().create_attempt(ActionProposal("physical:"+rule.rule_id,
                actor, "Interact", ["object:"+entity.id],
                {"method":"operate the installed control", "physical_operation":rule.operation}))
            with runtime.write_fence.operation():
                result, event = physical.prepare(attempt)
                if event is not None:
                    processor.dispatch_with_evidence(event)
            print("Committed physical transition:", result.success if event is not None else "unresolved")
    return context


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("content", type=Path)
    parser.add_argument("--scenario", required=True)
    parser.add_argument("--observer")
    parser.add_argument("--approach", action="store_true")
    args = parser.parse_args()
    run(args.content, args.scenario, observer_key=args.observer, approach=args.approach)

if __name__ == "__main__":
    main()
