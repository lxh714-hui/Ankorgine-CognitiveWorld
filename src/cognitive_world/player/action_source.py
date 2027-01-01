"""Live handoff of the existing authenticated PlayerActionService request.

No Store, new host permission, historical grant or NPC selection substitute.
"""
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, replace

from cognitive_world.cognition.action_expectation_source import _PLAYER_ENTRY_AUTHORITY
from cognitive_world.runtime.write_fence import RuntimeWriteFence

_CURRENT = ContextVar('player_action_execution_source', default=None)


@dataclass(frozen=True)
class _PlayerActionScope:
    authority: object
    service: object
    request: object
    digest: str
    session: object
    actor: str
    permit: object
    request_digest: str
    attempt: object = None
    tick: int | None = None


@dataclass(frozen=True)
class _PlayerActionReceipt:
    scope: _PlayerActionScope
    result: object
    event_snapshot: tuple

    def __deepcopy__(self, memo):
        return self


@contextmanager
def player_request_scope(service, request, digest):
    frame = _PlayerActionScope(_PLAYER_ENTRY_AUTHORITY, service, request, digest,
        service.context.player_session, service._actor(), RuntimeWriteFence.bind_current_permit(),
        service._digest(request))
    token = _CURRENT.set(frame)
    try:
        yield
    finally:
        _CURRENT.reset(token)


def bind_player_attempt(service, request, attempt, *, authority):
    frame = _CURRENT.get()
    parameters = {'method':request.method}
    if request.physical_operation is not None:
        parameters['physical_operation'] = request.physical_operation
    if request.tools:
        parameters['tools'] = list(request.tools)
    if (authority is not _PLAYER_ENTRY_AUTHORITY or type(frame) is not _PlayerActionScope
            or frame.service is not service or frame.request is not request or frame.attempt is not None
            or attempt.agent_id != frame.actor or attempt.action_type != request.intent
            or attempt.target_refs != ([] if request.target_ref is None else [request.target_ref])
            or attempt.parameters != parameters):
        raise PermissionError('player Attempt differs from the authenticated request')
    _CURRENT.set(replace(frame, attempt=attempt, tick=service.context.clock.current_time))


def _validate(frame, result, event, processor=None):
    from cognitive_world.player.service import PlayerActionService
    from cognitive_world.resolution.result import ResolutionResult
    if (type(frame) is not _PlayerActionScope or frame.authority is not _PLAYER_ENTRY_AUTHORITY
            or _CURRENT.get() is not frame or type(frame.service) is not PlayerActionService
            or frame.attempt is None or type(result) is not ResolutionResult
            or not result._has_valid_confirmation(frame.attempt)):
        raise PermissionError('player action has no current authenticated request')
    service, context = frame.service, frame.service.context
    service._check_task_binding()
    entry = service._requests.get(frame.request.request_id)
    if (context.player_session != frame.session or service._actor() != frame.actor
            or frame.request.session_id != frame.session.session_id
            or frame.request.world_id != service.world_id
            or entry is None or entry[0] != frame.digest or entry[2] is not None
            or service._digest(frame.request) != frame.request_digest
            or result.metadata.get('simulation_tick') not in (None, frame.tick)
            or context.clock.current_time != frame.tick
            or event.metadata.get('action_proposal_id') != frame.attempt.action_proposal_id
            or event.metadata.get('attempt_fingerprint') != frame.attempt.content_fingerprint()
            or event.cause != frame.attempt.attempt_id or event.id != 'event:' + result.resolution_id
            or event.simulation_tick != frame.tick):
        raise PermissionError('player execution source is stale or substituted')
    canonical = service.processor
    if (canonical.world_state is not context.world_state or canonical.event_history is not context.event_history
            or canonical.simulation_clock is not context.clock
            or processor is not None and processor is not canonical):
        raise PermissionError('player execution belongs to another Processor')
    if entry[1] is not None and entry[1]._source_snapshot() != event._source_snapshot():
        raise PermissionError('player request is bound to another Event')
    if canonical.write_fence is not None:
        canonical.write_fence.require_candidate_origin(frame.permit)
        canonical.write_fence.require_current_permit(frame.permit)


def capture_player_event(result, event):
    frame = _CURRENT.get()
    if frame is None:
        return None
    _validate(frame, result, event)
    return _PlayerActionReceipt(frame, result, event._source_snapshot())


def current_player_tick():
    frame = _CURRENT.get()
    return None if frame is None or frame.attempt is None else frame.tick


def validate_player_event(event, receipt, processor=None):
    if type(receipt) is not _PlayerActionReceipt or receipt.event_snapshot != event._source_snapshot():
        raise PermissionError('invalid player action source receipt')
    _validate(receipt.scope, receipt.result, event, processor)
