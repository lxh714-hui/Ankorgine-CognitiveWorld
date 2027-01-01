"""Take-only application capability. Nothing in this module installs itself."""
from copy import deepcopy
from dataclasses import dataclass
from contextvars import ContextVar
from contextlib import contextmanager

from cognitive_world.decision.attempt import Attempt
from cognitive_world.items.take import TakeRequest, capture, ItemTakeResolutionEngine

_ACTIVE = ContextVar('host_take_request', default=None)
_INSTALLATION_AUTHORITY = object()


@dataclass(frozen=True)
class _TakeReceipt:
    service: object
    request: object
    result: object
    event_snapshot: tuple

    def __deepcopy__(self, memo):
        return self


class HostTakeService:
    """An installed capability, not a public constructor for host permission."""

    def __init__(self, processor, policy, actors, *, installation):
        if installation is not _INSTALLATION_AUTHORITY:
            raise PermissionError('trusted application Take installation required')
        if (not callable(getattr(policy, 'authorize_take', None))
                or type(actors) is not frozenset or not actors
                or any(type(a) is not str or not a or processor.agent_registry.get(a) is None for a in actors)
                or processor.write_fence is None or not processor.event_history.timeline_id):
            raise PermissionError('explicit Take scope and canonical Runtime required')
        self.processor, self.policy, self.actors = processor, policy, actors
        self._installed_policy, self._installed_actors = policy, actors
        self._requests = {}
        self._entries = {}
        self._binding = (processor.world_state, processor.event_history, processor.simulation_clock,
                         processor.write_fence, processor.agent_registry)

    def _current(self):
        p = self.processor
        if (getattr(p, 'host_take_service', None) is not self
                or self.policy is not self._installed_policy or self.actors is not self._installed_actors
                or any(a is not b for a, b in zip(
                    (p.world_state, p.event_history, p.simulation_clock, p.write_fence, p.agent_registry), self._binding))):
            raise PermissionError('Take installation removed or Runtime replaced')
        permit = p.write_fence.current_permit()
        p.write_fence.require_current_permit(permit)
        return permit

    def prepare(self, attempt, *, model=None):
        """Authorize and adjudicate once under the caller's current operation."""
        from cognitive_world.event.factory import EventFactory
        from cognitive_world.resolution.action_flow import ActionResolutionFlow
        p = self.processor
        with self.authorize_request(attempt):
            return ActionResolutionFlow(
                ItemTakeResolutionEngine(p.world_state, p.event_history, p.agent_registry, p.take_policy, model),
                EventFactory(), world_state=p.world_state, event_history=p.event_history,
            ).execute_with_result(attempt, simulation_tick=p.simulation_clock.capture())

    @contextmanager
    def authorize_request(self, attempt):
        """Scope one exact Take through existing alternative Resolution adapters."""
        p = self.processor
        with p.write_fence.commit_scope():
            permit = self._current()
            if (type(attempt) is not Attempt or attempt.action_type != 'take'
                    or attempt.parameters.get('item_operation') != 'take'
                    or 'action_expectation_source' in attempt.metadata
                    or 'decision_schema_version' in attempt.metadata
                    or attempt.agent_id not in self.actors or len(attempt.target_refs) != 1):
                raise PermissionError('outside installed Take scope')
            from cognitive_world.core.interaction import InteractionReference
            ref = InteractionReference.parse(attempt.target_refs[0])
            if ref.namespace != 'object':
                raise PermissionError('Take requires an exact item')
            snapshot = attempt._resolution_snapshot()
            if attempt.attempt_id in self._requests:
                raise PermissionError('Take request already issued; retry the exact Event')
            request = TakeRequest(attempt.agent_id, ref.identifier)
            captured = capture(p.world_state, p.event_history, p.agent_registry, request, p.take_policy)
            frame = dict(attempt=snapshot, captured=deepcopy(captured), permit=permit,
                         timeline=p.event_history.timeline_id, tick=p.simulation_clock.current_time,
                         policy=self.policy, domain_policy=p.take_policy, result=None, event=None, token=object())
            # The policy sees values, never the issuer's capability or mutable frame.
            if self.policy.authorize_take(deepcopy(request), deepcopy(snapshot), deepcopy(captured)) is not True:
                raise PermissionError('host Take request declined')
            self._validate_frame(frame)
            self._requests[attempt.attempt_id] = frame
            self._entries[frame['token']] = frame
            token = _ACTIVE.set((self, frame))
            try:
                yield
            finally:
                _ACTIVE.reset(token)

    def _validate_frame(self, frame):
        from cognitive_world.core.interaction import InteractionReference
        p = self.processor
        self._current()
        p.write_fence.require_candidate_origin(frame['permit'])
        p.write_fence.require_current_permit(frame['permit'])
        s = frame['attempt']
        ref = InteractionReference.parse(s[4][0])
        if frame['domain_policy'] != p.take_policy:
            raise PermissionError('take policy changed or is not installed')
        if (frame['policy'] is not self.policy
                or frame['timeline'] != p.event_history.timeline_id
                or frame['tick'] != p.simulation_clock.current_time
                or s[1] not in self.actors
                or capture(p.world_state, p.event_history, p.agent_registry,
                           TakeRequest(s[1], ref.identifier), p.take_policy) != frame['captured']):
            raise PermissionError('stale Take request authorization')

    def validate(self, event, receipt, processor=None):
        if type(receipt) is not _TakeReceipt or receipt.service is not self:
            raise PermissionError('invalid Take receipt')
        frame = self._entries.get(receipt.request)
        if frame is None:
            raise PermissionError('unknown Take request')
        s = frame['attempt']
        if (processor is not None and processor is not self.processor
                or self._requests.get(s[0]) is not frame
                or frame['result'] is not receipt.result
                or frame['event'] != event._source_snapshot()
                or receipt.event_snapshot != event._source_snapshot()
                or receipt.result._attempt_snapshot != s
                or not receipt.result._has_valid_confirmation()
                or event.cause != s[0] or event.id != 'event:' + receipt.result.resolution_id):
            raise PermissionError('substituted Take execution')
        self._validate_frame(frame)


def capture_host_take_event(result, event):
    active = _ACTIVE.get()
    if active is None:
        return None
    service, frame = active
    service._validate_frame(frame)
    if (frame['result'] is not None or result._attempt_snapshot != frame['attempt']
            or not result._has_valid_confirmation()
            or event.simulation_tick != frame['tick']):
        raise PermissionError('Take result does not match the approved request')
    frame['result'], frame['event'] = result, event._source_snapshot()
    receipt = _TakeReceipt(service, frame['token'], result, event._source_snapshot())
    service.validate(event, receipt)
    return receipt
