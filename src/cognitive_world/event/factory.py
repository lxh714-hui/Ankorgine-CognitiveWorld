"""Create Event records from resolved outcomes."""

from copy import deepcopy
from dataclasses import dataclass, field
from typing import Any

from cognitive_world.core.event import Event
from cognitive_world.resolution.result import ResolutionResult
from cognitive_world.decision.attempt import Attempt
from cognitive_world.safety.governance import SafetyInput, UniversalSafetyGovernance


@dataclass
class EventFactory:
    """Build a factual Event record from a ResolutionResult."""

    safety_governance: UniversalSafetyGovernance = field(default_factory=UniversalSafetyGovernance)

    life_authority: object | None = field(default=None, repr=False, kw_only=True)
    relationship_authority: object | None = field(default=None, repr=False, kw_only=True)
    action_expectations: object | None = field(default=None, repr=False, kw_only=True)

    def __post_init__(self) -> None:
        if not isinstance(self.safety_governance, UniversalSafetyGovernance):
            raise TypeError("EventFactory requires UniversalSafetyGovernance")

    def bind_safety_governance(self, governance: UniversalSafetyGovernance) -> None:
        if not isinstance(governance, UniversalSafetyGovernance):
            raise TypeError("governance must be UniversalSafetyGovernance")
        self.safety_governance = governance

    def create_from_resolution(
        self,
        resolution_result: ResolutionResult,
        *,
        action_proposal_id: str | None = None,
        action_expectation_id: str | None = None,
    ) -> Event:
        """Create an Event retaining the resolution and Attempt provenance."""
        if not isinstance(resolution_result, ResolutionResult):
            raise TypeError("resolution_result must be a ResolutionResult")
        if not resolution_result._has_valid_confirmation():
            raise ValueError("ResolutionResult lacks a valid controlled confirmation")

        snapshot = resolution_result._attempt_snapshot
        if not isinstance(snapshot, tuple) or len(snapshot) != 9:
            raise PermissionError("Resolution confirmation lacks the complete bound Attempt snapshot")
        actor_id, action_type, targets, parameters = snapshot[1], snapshot[3], snapshot[4], snapshot[5]
        if not isinstance(actor_id, str) or not isinstance(action_type, str) or not isinstance(targets, (tuple, list)) or not isinstance(parameters, dict):
            raise PermissionError("Resolution confirmation has an invalid bound Attempt shape")
        method = parameters.get("method", "")
        raw_steps = parameters.get("steps", ())
        steps = tuple(
            item if isinstance(item, str) else str(item.get("method", ""))
            for item in raw_steps
        ) if isinstance(raw_steps, (tuple, list)) else ()
        self.safety_governance.require_action_allowed(SafetyInput(
            actor_id=actor_id,
            source="trusted_effect_commit",
            intent=action_type,
            target_refs=tuple(targets),
            method=method if isinstance(method, str) else "",
            context="effect authorization recheck; attempt fields remain untrusted claims",
            ordered_steps=steps,
        ))

        metadata = deepcopy(resolution_result.metadata)
        timestamp = metadata.pop("timestamp", "")
        simulation_tick = metadata.pop("simulation_tick", None)
        if simulation_tick is None:
            from cognitive_world.cognition.action_expectation import ActionExpectationIssuer
            from cognitive_world.player.action_source import current_player_tick
            simulation_tick = (self.action_expectations.clock.current_time
                if action_expectation_id is not None and type(self.action_expectations) is ActionExpectationIssuer
                else current_player_tick())
        if simulation_tick is not None and (
            isinstance(simulation_tick, bool)
            or not isinstance(simulation_tick, int)
            or simulation_tick < 0
        ):
            raise ValueError("trusted simulation_tick must be a non-negative integer")
        attempt_fingerprint = None
        if isinstance(resolution_result._attempt_snapshot, tuple):
            try:
                attempt_fingerprint = Attempt.fingerprint_snapshot(
                    resolution_result._attempt_snapshot
                )
            except ValueError:
                # The existing signed ResolutionResult remains authoritative;
                # only stepwise replay requires this additional JSON digest.
                attempt_fingerprint = None
        metadata.update(
            {
                "resolution_id": resolution_result.resolution_id,
                "attempt_id": resolution_result.attempt_id,
                "attempt_fingerprint": attempt_fingerprint,
            }
        )
        if resolution_result.result_kind is not None:
            metadata["action_result_kind"] = resolution_result.result_kind.value
        if resolution_result.success is False:
            from cognitive_world.event.attempt_source import attempt_failure_source

            if simulation_tick is not None:
                try:
                    metadata["confirmed_attempt_failure"] = attempt_failure_source(
                        snapshot, tick=simulation_tick,
                        failure_conditions=resolution_result.metadata.get(
                            "confirmed_failure_conditions"
                        ),
                    )
                except ValueError:
                    # A confirmed failure may still be recorded, but cannot
                    # drive behavior adaptation without the structured source.
                    pass
        initiator_id = snapshot[8]
        if initiator_id is not None:
            if not isinstance(initiator_id, str) or not initiator_id:
                raise PermissionError("Resolution confirmation has invalid initiator attribution")
            metadata["initiator_id"] = initiator_id
        if action_proposal_id is not None:
            metadata["action_proposal_id"] = action_proposal_id
        if action_expectation_id is not None:
            metadata["action_expectation_id"] = action_expectation_id
        event = Event(
            id=f"event:{resolution_result.resolution_id}",
            type="resolution",
            timestamp=timestamp,
            cause=resolution_result.attempt_id,
            changes=[
                {
                    "success": resolution_result.success,
                    "outcome": resolution_result.outcome,
                },
                *deepcopy(resolution_result.world_effects),
            ],
            metadata=metadata,
            simulation_tick=simulation_tick,
        )
        # Bind the confirmed Attempt's declared operation independently of
        # optional Event metadata. Only immutable primitive values are retained;
        # the source receipt remains process-local and is never serialized.
        operation = parameters.get("item_operation")
        from cognitive_world.items.take import is_registered_take_operation
        if is_registered_take_operation(action_type, operation) and (
            type(action_type) is not str or type(operation) is not str
        ):
            raise PermissionError("registered take identity requires canonical string values")
        origin = (1, snapshot[0], actor_id, action_type,
                  operation if type(operation) is str else None,
                  attempt_fingerprint, simulation_tick)
        event._issue_source_receipt("resolution", live_resolution_origin=origin,
                                    live_resolution_success=resolution_result.success)
        if action_expectation_id is not None:
            from cognitive_world.cognition.action_expectation import ActionExpectationIssuer
            if type(self.action_expectations) is not ActionExpectationIssuer:
                raise PermissionError('formal action requires its canonical B3 issuer')
            event._action_execution_receipt = self.action_expectations.authorize_resolution_event(
                resolution_result, event, action_expectation_id)
        else:
            from cognitive_world.player.action_source import capture_player_event
            receipt = capture_player_event(resolution_result, event)
            if receipt is None:
                from cognitive_world.runtime.host_take import capture_host_take_event
                receipt = capture_host_take_event(resolution_result, event)
            if receipt is not None:
                event._action_execution_receipt = receipt
        from cognitive_world.runtime.host_physical import capture_host_physical_event
        physical_receipt = capture_host_physical_event(
            resolution_result, event, getattr(event, '_action_execution_receipt', None))
        if physical_receipt is not None:
            event._action_execution_receipt = physical_receipt
        validate_live_resolution_entry(event, self.life_authority, self.relationship_authority)
        from dataclasses import replace
        from cognitive_world.resolution.write_set import bind
        event._source_receipt = replace(event._source_receipt, expected_write=bind(event, self))
        return event


def validate_live_resolution_entry(event: Event, life_authority=None, relationship_authority=None, *, processor=None) -> None:
    """Live source authority, distinct from verification of committed history."""
    from cognitive_world.resolution.life import validate_entry
    validate_entry(event, life_authority)
    from cognitive_world.items.relationship import EFFECT, RelationshipAuthority
    relation_effect = any(type(c) is dict and c.get("effect_type") == EFFECT for c in event.changes[1:])
    if relation_effect:
        if type(relationship_authority) is not RelationshipAuthority:
            raise PermissionError("installed relationship authority required")
        relationship_authority.validate(event)
    origin = event._trusted_live_resolution_origin()
    if origin is None:
        raise PermissionError("historical Resolution evidence cannot authorize a new apply")
    version, attempt_id, owner_id, action_type, operation, fingerprint, tick = origin
    if (version != 1 or attempt_id != event.cause
            or attempt_id != event.metadata.get("attempt_id")
            or fingerprint != event.metadata.get("attempt_fingerprint")
            or tick != event.simulation_tick):
        raise PermissionError("live Resolution origin binding mismatch")
    from cognitive_world.items.take import is_registered_take_operation, validate_adjudication_event
    if is_registered_take_operation(action_type, operation):
        try:
            context = validate_adjudication_event(event)
        except (KeyError, TypeError, ValueError) as exc:
            raise PermissionError("live take requires its supported adjudication context") from exc
        if context.attempt_snapshot[1] != owner_id:
            raise PermissionError("live take owner differs from the confirmed Attempt")
    elif "take_adjudication_context" in event.metadata:
        raise PermissionError("take context does not identify the confirmed live operation")
    receipt = getattr(event, '_action_execution_receipt', None)
    from cognitive_world.player.action_source import _PlayerActionReceipt, validate_player_event
    from cognitive_world.runtime.host_take import _TakeReceipt, HostTakeService
    from cognitive_world.runtime.host_physical import _PhysicalReceipt, HostPhysicalService
    if type(receipt) is _PlayerActionReceipt:
        validate_player_event(event, receipt, processor)
    elif type(receipt) is _TakeReceipt:
        if type(receipt.service) is not HostTakeService:
            raise PermissionError('invalid Take issuer')
        receipt.service.validate(event, receipt, processor)
    elif type(receipt) is _PhysicalReceipt:
        if type(receipt.service) is not HostPhysicalService:
            raise PermissionError('invalid physical issuer')
        receipt.service.validate(event, receipt, processor)
    elif receipt is not None:
        from cognitive_world.cognition.action_expectation import _ActionExecutionReceipt, ActionExpectationIssuer
        if type(receipt) is not _ActionExecutionReceipt or type(receipt.issuer) is not ActionExpectationIssuer:
            raise PermissionError('invalid formal action source proof')
        issuer = receipt.issuer
        if processor is not None and (issuer.processor is not processor
                or processor.action_expectations is not issuer
                or processor.write_fence is not issuer.fence
                or processor.world_state is not issuer.context.world_state
                or processor.event_history is not issuer.history
                or processor.simulation_clock is not issuer.clock):
            raise PermissionError('action source belongs to another canonical Processor')
        issuer.validate_resolution_event(event, receipt)
    elif origin[3] == 'life_transition' or relation_effect:
        # Only the exact independently signed host grants validated above qualify.
        # Their mere presence, operation name or effect name is never sufficient.
        pass
    else:
        raise PermissionError('formal action has no independently verified current execution source')


@dataclass
class SystemEventFactory:
    """Explicit ingress for trusted runtime/system events outside an Attempt.

    This boundary is intended for trusted application subsystems. It is not an
    authentication mechanism against malicious code in the same process.
    """

    def create(
        self,
        *,
        event_id: str,
        event_type: str,
        timestamp: str,
        participants: list[str] | None = None,
        cause: str = "",
        changes: list[object] | None = None,
        metadata: dict[str, Any] | None = None,
        simulation_tick: int | None = None,
        dialogue_payload: object | None = None,
    ) -> Event:
        event = Event(
            id=event_id,
            type=event_type,
            timestamp=timestamp,
            participants=deepcopy(participants or []),
            cause=cause,
            changes=deepcopy(changes or []),
            metadata=deepcopy(metadata or {}),
            simulation_tick=simulation_tick,
            dialogue_payload=deepcopy(dialogue_payload),
        )
        event._issue_source_receipt("system")
        return event
