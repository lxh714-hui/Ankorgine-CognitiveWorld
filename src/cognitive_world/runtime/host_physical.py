"""Finite application-installed source for existing Boolean transition rules.

This authorizes initiation, not adjudication. No rules, policies or permissions
are installed by this domain module, and no live capability is serialized.
"""
from contextlib import contextmanager
from contextvars import ContextVar
from copy import deepcopy
from dataclasses import dataclass

from cognitive_world.core.interaction import InteractionReference
from cognitive_world.core.physical import PhysicalTransitionRule
from cognitive_world.decision.attempt import Attempt
from cognitive_world.physics.adapter import capture, StateTransitionResolutionEngine
from cognitive_world.physics.engine import InteractionRequest

_INSTALLATION = object()
_ACTIVE = ContextVar('host_boolean_execution', default=None)


@dataclass(frozen=True)
class _PhysicalReceipt:
    service: object
    token: object
    result: object
    snapshot: tuple

    def __deepcopy__(self, memo):
        return self


class HostPhysicalService:
    """One Runtime, explicit Actors and exact (target, operation, rule) scopes."""

    def __init__(self, runtime, policy, actors, operations, *, installation):
        if installation is not _INSTALLATION:
            raise PermissionError('trusted application physical installation required')
        from cognitive_world.runtime.runtime import SimulationRuntime
        if type(runtime) is not SimulationRuntime:
            raise TypeError('canonical SimulationRuntime required')
        p, c = runtime.event_processor, runtime.context
        if (not callable(getattr(policy, 'authorize_physical', None))
                or not actors or not operations
                or any(type(a) is not str or c.agent_registry.get(a) is None for a in actors)):
            raise PermissionError('explicit physical policy, Actors and operation scope required')
        for entry in operations:
            if (type(entry) is not tuple or len(entry) != 3
                    or any(type(v) is not str or not v for v in entry)):
                raise PermissionError('exact target/operation/rule scope required')
            target, operation, rule_id = entry
            if len(operation) > 160:
                raise PermissionError('operation exceeds the installed Boolean adapter contract')
            entity = c.world_state.get_entity(target)
            rules = () if entity is None else entity.attributes.get('physical_rules', ())
            matches = tuple(r for r in rules if type(r) is PhysicalTransitionRule
                            and r.operation == operation)
            if len(matches) != 1 or matches[0].rule_id != rule_id:
                raise PermissionError('scope must identify one installed Boolean rule')
            matches[0].__post_init__()
        self.runtime, self.processor = runtime, p
        self.policy, self.actors, self.operations = policy, frozenset(actors), frozenset(operations)
        self._installed = (policy, self.actors, self.operations)
        self._binding = (c, c.world_state, c.event_history, c.clock, c.agent_registry,
                         runtime.write_fence, c.observation_store)
        self._session = runtime.write_fence.session_id
        self._generation = runtime.write_fence.restore_generation
        self._timeline = c.event_history.timeline_id
        self._requests, self._entries = {}, {}

    def _current(self):
        r, p = self.runtime, self.processor
        c, world, history, clock, registry, fence, observations = self._binding
        if (getattr(p, 'host_physical_service', None) is not self
                or r.context is not c or r.event_processor is not p or r.write_fence is not fence
                or (self.policy is not self._installed[0] or self.actors is not self._installed[1]
                    or self.operations is not self._installed[2])
                or any(a is not b for a, b in zip(
                    (p.world_state, p.event_history, p.simulation_clock, p.agent_registry,
                     p.write_fence, p.observation_store),
                    (world, history, clock, registry, fence, observations)))
                or any(a is not b for a, b in zip(
                    (c.world_state, c.event_history, c.clock, c.agent_registry, c.observation_store),
                    (world, history, clock, registry, observations)))
                or fence.session_id != self._session or fence.restore_generation != self._generation
                or history.timeline_id != self._timeline):
            raise PermissionError('physical installation is stale or foreign')
        permit = fence.current_permit()
        fence.require_current_permit(permit)
        return permit

    def _capture(self, snapshot):
        if (type(snapshot) is not tuple or len(snapshot) != 9 or snapshot[1] not in self.actors
                or snapshot[3] != 'Interact'
                or len(snapshot[4]) != 1 or type(snapshot[5]) is not dict
                or set(snapshot[5]) != {'method', 'physical_operation'}
                or any(k in snapshot[6] for k in ('decision_schema_version', 'action_expectation_source'))):
            raise PermissionError('outside physical request scope')
        address = InteractionReference.parse(snapshot[4][0])
        if address.namespace != 'object':
            raise PermissionError('physical request requires one object')
        agent = self.processor.agent_registry.get(snapshot[1])
        if agent is None or agent.agent_id != snapshot[1]:
            raise PermissionError('physical Actor is no longer canonically registered')
        request = InteractionRequest(snapshot[1], address.identifier, snapshot[5]['physical_operation'])
        request.__post_init__()
        captured = capture(self.processor.world_state, self.processor.event_history, request)
        if captured is None or (request.target_id, request.operation, captured[0].rule.rule_id) not in self.operations:
            raise PermissionError('physical rule is unavailable or outside installed scope')
        return request, captured

    @contextmanager
    def authorize_request(self, attempt):
        if type(attempt) is not Attempt:
            raise TypeError('canonical Attempt required')
        p = self.processor
        with p.write_fence.commit_scope(), p.agent_registry.snapshot_scope() as (revision, _):
            permit = self._current()
            snapshot = attempt._resolution_snapshot()
            request, captured = self._capture(snapshot)
            if attempt.id in self._requests:
                raise PermissionError('physical request already used; retry its exact recorded Event')
            frame = dict(attempt=deepcopy(snapshot), captured=deepcopy(captured),
                         permit=permit, tick=p.simulation_clock.current_time,
                         token=object(), result=None, event=None)
            agent=p.agent_registry.get(snapshot[1])
            frame['actor_binding']=(revision,agent.character_id)
            # Reserve before calling external policy, including reentrant calls.
            self._requests[attempt.id] = frame
            if self.policy.authorize_physical(deepcopy(request), deepcopy(snapshot), deepcopy(captured)) is not True:
                raise PermissionError('physical request declined')
            self._validate_frame(frame)
            self._entries[frame['token']] = frame
            token = _ACTIVE.set((self, frame))
            try:
                yield
            finally:
                _ACTIVE.reset(token)

    def _validate_frame(self, frame):
        self._current()
        p = self.processor
        p.write_fence.require_candidate_origin(frame['permit'])
        p.write_fence.require_current_permit(frame['permit'])
        with p.agent_registry.snapshot_scope() as (revision, agents):
            agent=next((a for a in agents if a.agent_id==frame['attempt'][1]),None)
            if agent is None or (revision,agent.character_id) != frame['actor_binding']:
                raise PermissionError('physical Actor registration changed')
        if (p.simulation_clock.current_time != frame['tick']
                or self._capture(frame['attempt'])[1] != frame['captured']):
            raise PermissionError('stale physical read: state-slot reads are stale or tick changed')

    def prepare(self, attempt, *, engine=None):
        from cognitive_world.resolution.action_flow import ActionResolutionFlow
        p = self.processor
        with self.authorize_request(attempt):
            return ActionResolutionFlow(
                StateTransitionResolutionEngine(p.world_state, p.event_history, engine),
                world_state=p.world_state, event_history=p.event_history,
            ).execute_with_result(attempt, simulation_tick=p.simulation_clock.capture())

    def validate(self, event, receipt, processor=None):
        if type(receipt) is not _PhysicalReceipt or receipt.service is not self:
            raise PermissionError('invalid physical receipt')
        frame = self._entries.get(receipt.token)
        if (frame is None or processor is not None and processor is not self.processor
                or self._requests.get(frame['attempt'][0]) is not frame
                or frame['result'] is not receipt.result
                or frame['event'] != event._source_snapshot() or receipt.snapshot != frame['event']
                or receipt.result._attempt_snapshot != frame['attempt']
                or not receipt.result._has_valid_confirmation()
                or event.cause != frame['attempt'][0] or event.id != 'event:' + receipt.result.resolution_id):
            raise PermissionError('physical execution is substituted or unknown')
        self._validate_frame(frame)
        request, captured = self._capture(frame['attempt'])
        effects = receipt.result.world_effects
        if not effects:
            if receipt.result.success is not False:
                raise PermissionError('Boolean host source requires a physical result or formal failure')
        elif (len(effects) != 1 or receipt.result.success is not True
                or type(effects[0]) is not dict
                or effects[0].get('effect_type') != 'physical_state_transition_v1'
                or effects[0].get('actor_id') != request.actor_id
                or effects[0].get('target_id') != request.target_id
                or effects[0].get('operation') != request.operation
                or effects[0].get('rule_id') != captured[0].rule.rule_id
                or effects[0].get('tick') != frame['tick']
                or effects[0].get('reads') != captured[1]):
            raise PermissionError('physical result exceeds the authorized Boolean write scope')


def capture_host_physical_event(result, event, prior_receipt=None):
    active = _ACTIVE.get()
    if active is None:
        return None
    if prior_receipt is not None:
        raise PermissionError('physical host request cannot substitute another execution source')
    service, frame = active
    service._validate_frame(frame)
    if (frame['result'] is not None or result._attempt_snapshot != frame['attempt']
            or not result._has_valid_confirmation() or event.simulation_tick != frame['tick']):
        raise PermissionError('physical result differs from the authorized request')
    frame['result'], frame['event'] = result, event._source_snapshot()
    receipt = _PhysicalReceipt(service, frame['token'], result, frame['event'])
    service.validate(event, receipt)
    return receipt


@contextmanager
def physical_application_scope(processor, event):
    """Keep the existing registry membership lock through a new application.

    Runtime write fencing does not itself serialize AgentRegistry mutation.
    Exact historical duplicates use History, not a renewed source capability.
    """
    receipt=getattr(event,'_action_execution_receipt',None)
    if type(receipt) is not _PhysicalReceipt or processor.event_history.get_event(event.id) is not None:
        yield
        return
    if type(receipt.service) is not HostPhysicalService or receipt.service.processor is not processor:
        raise PermissionError('physical source belongs to another Processor')
    with processor.agent_registry.snapshot_scope():
        receipt.service.validate(event,receipt,processor)
        yield
