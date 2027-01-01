"""Process-local capability used only by EventProcessor's commit path.

This guards ordinary application call paths. Python code executing in the same
process is not a security sandbox and can still introspect private modules.
"""

from contextlib import contextmanager
from contextvars import ContextVar
from copy import deepcopy
from dataclasses import dataclass
from typing import Iterator

from cognitive_world.core.event import Event
from cognitive_world.core.update import WorldUpdate


@dataclass(frozen=True)
class _ProcessorPermit:
    seal: object
    world_id: int
    event: Event
    event_snapshot: tuple[object, ...]
    update: WorldUpdate
    update_snapshot: tuple[object, ...]
    relationship_state: object = None
    life_write: bool = False
    take_write: bool = False
    source_receipt: object = None


_SEAL = object()
_CURRENT: ContextVar[_ProcessorPermit | None] = ContextVar(
    "cognitive_world_processor_write_permit", default=None
)


def permit_matches(world: object, event: Event, update: WorldUpdate) -> bool:
    permit = _CURRENT.get()
    return (
        isinstance(permit, _ProcessorPermit)
        and permit.seal is _SEAL
        and permit.world_id == id(world)
        and permit.event is event
        and event.has_trusted_source()
        and permit.event_snapshot == event._source_snapshot()
        and permit.update is update
        and permit.update_snapshot == _update_snapshot(update)
        and permit.source_receipt is event._source_receipt
    )


def _update_snapshot(update: WorldUpdate) -> tuple[object, ...]:
    return (
        update.target_id,
        update.operation,
        deepcopy(update.payload),
        deepcopy(update.metadata),
    )


def relationship_state(world, event, update):
    if not permit_matches(world, event, update):
        raise PermissionError("matching Processor scope required")
    state = _CURRENT.get().relationship_state
    if state is None:
        raise PermissionError("validated relationship write required")
    return deepcopy(state)


def protected_writes(world, update, *, life_write=False):
    """Inspect effective protected writes without publishing state."""
    from cognitive_world.core.physical import PhysicalRelation
    if update.target_id == "entities" and update.operation in {"set", "update"}:
        from collections.abc import Mapping
        if not isinstance(update.payload, Mapping):
            raise TypeError("entity update must be a mapping")
        before = world.entities
        after = {} if update.operation == "set" else dict(before)
        after.update(update.payload)
        for key, entity in before.items():
            old = getattr(entity, "state", {})
            new = getattr(after.get(key), "state", {})
            if "life" in new:
                from cognitive_world.core.life import LifeState
                try:
                    if type(new["life"]) is not LifeState:
                        raise ValueError("typed life required")
                    new["life"].__post_init__()
                except (ValueError, TypeError) as error:
                    raise PermissionError("invalid protected life representation") from error
            if ("life" in old) != ("life" in new) or old.get("life") != new.get("life"):
                if not life_write:
                    raise PermissionError("LifeState mutation requires exact LifeTransition")
    if update.target_id == "relationships" and update.operation in {"set", "update"}:
        before = world.relationships
        after = {} if update.operation == "set" else dict(before)
        after.update(update.payload)
        for key in before.keys() | after.keys():
            old, new = before.get(key), after.get(key)
            if type(new) is PhysicalRelation and set(new.kinds) & {"held_by", "attached_to"}:
                try:
                    new.__post_init__()
                except (ValueError, TypeError) as error:
                    raise PermissionError("invalid protected relationship representation") from error
            if any(type(r) is PhysicalRelation and set(r.kinds) & {"held_by", "attached_to"}
                   for r in (old, new)) and old != new:
                raise PermissionError("custody/attachment mutation requires exact domain operation")
    if update.target_id == "runtime_content":
        for relation in update.metadata.get("physical_relations", ()):
            if (type(relation) is PhysicalRelation and relation.source in world.entities
                    and set(relation.kinds) & {"held_by", "attached_to"}):
                raise PermissionError("installation cannot mutate existing protected relationships")


def validate_submission(world, event, update, processor=None):
    """Finite existing domain validators, bound to the complete submitted update."""
    if event.has_trusted_source("resolution"):
        if processor is None or processor.world_state is not world:
            raise PermissionError("canonical Resolution processor required")
        from cognitive_world.event.factory import validate_live_resolution_entry
        # Recheck the independent live source after Handler execution as well
        # as at entry. A missing/replaced receipt cannot remove this check.
        validate_live_resolution_entry(event, processor.life_authority,
                                       processor.relationship_authority, processor=processor)
        success = event._trusted_live_resolution_success()
        if type(success) is not bool:
            raise PermissionError("Factory-sealed live Resolution result required")
        if success is False and _update_snapshot(update) != _update_snapshot(
                WorldUpdate("environment", "update", {})):
            raise PermissionError("confirmed failure requires its complete exact update: empty world write set")
        from cognitive_world.resolution.write_set import validate as validate_write_set
        validate_write_set(event, world, processor, update)
    life = any(type(c) is dict and c.get("effect_type") in {"life_transition_v1", "life_transition_v2"}
               for c in event.changes[1:])
    take = update.target_id == "item_possession" or any(
        type(c) is dict and c.get("effect_type") == "item_take_v1" for c in event.changes[1:])
    # The Factory-sealed operation detects removal/replacement of the source
    # after the Processor's entry gate. It triggers verification, never grants
    # permission by itself (and is neither metadata nor a declared effect).
    origin = event._trusted_live_resolution_origin()
    from cognitive_world.items.take import is_registered_take_operation
    if origin is not None and is_registered_take_operation(origin[3], origin[4]):
        if processor is None or processor.world_state is not world:
            raise PermissionError("canonical Take processor required")
        from cognitive_world.event.factory import validate_live_resolution_entry
        validate_live_resolution_entry(event, processor.life_authority,
                                       processor.relationship_authority, processor=processor)
    from cognitive_world.runtime.host_take import HostTakeService, _TakeReceipt
    receipt = getattr(event, "_action_execution_receipt", None)
    if type(receipt) is _TakeReceipt:
        if (processor is None or processor.world_state is not world
                or type(getattr(processor, "host_take_service", None)) is not HostTakeService
                or receipt.service is not processor.host_take_service):
            raise PermissionError("canonical HostTake processor and installation required")
        # A failed Take has no effect discriminator. Its live source must still
        # constrain the complete Handler submission, not just declared effects.
        receipt.service.validate(event, receipt, processor)
        from cognitive_world.items.take import current_update as take_update, validate_current_adjudication
        validate_current_adjudication(event, processor, world)
        if receipt.result.success is True:
            expected = take_update(event, world, processor)
        elif receipt.result.success is False:
            expected = WorldUpdate("environment", "update", {})
        else:
            raise PermissionError("HostTake requires a confirmed success or failure")
        if _update_snapshot(expected) != _update_snapshot(update):
            raise PermissionError("HostTake authorization requires its complete exact update")
    from cognitive_world.runtime.host_physical import _PhysicalReceipt
    physical = any(type(c) is dict and c.get('effect_type')=='physical_state_transition_v1'
                   for c in event.changes[1:])
    if physical or type(getattr(event,'_action_execution_receipt',None)) is _PhysicalReceipt:
        if processor is None or processor.world_state is not world:
            raise PermissionError('canonical Boolean processor required')
        if physical:
            from cognitive_world.physics.adapter import current_update as physical_update
            expected=physical_update(event, world, processor.event_history)
        else:
            expected=WorldUpdate('environment','update',{})
        if _update_snapshot(expected) != _update_snapshot(update):
            raise PermissionError('Boolean authorization requires its complete exact update')
    from cognitive_world.items.relationship import EFFECT, current_update as relation_update
    relation = update.target_id == "object_relationship" or any(
        type(c) is dict and c.get("effect_type") == EFFECT for c in event.changes[1:])
    if relation:
        if processor is None or processor.world_state is not world:
            raise PermissionError("canonical relationship processor required")
        expected = relation_update(event, processor)
        if _update_snapshot(expected) != _update_snapshot(update):
            raise PermissionError("relationship authorization requires its complete exact update")
    if life or take:
        if processor is None or processor.world_state is not world:
            raise PermissionError("canonical domain processor required")
        if life:
            from cognitive_world.resolution.life import current_update
            expected = current_update(event, world, processor.life_authority)
        else:
            from cognitive_world.items.take import current_update as take_update, validate_current_adjudication
            validate_current_adjudication(event, processor, world)
            expected = take_update(event, world, processor)
        if _update_snapshot(expected) != _update_snapshot(update):
            raise PermissionError("domain authorization does not match complete submitted write set")
    protected_writes(world, update, life_write=life)
    return life, take


def require_domain_write(world, event, update, kind):
    if not permit_matches(world, event, update) or not getattr(_CURRENT.get(), kind + "_write", False):
        raise PermissionError("exact domain scope required")


@contextmanager
def processor_write_scope(
    world: object, event: Event, update: WorldUpdate, *, relationship_authority=None, processor=None
) -> Iterator[None]:
    """Grant one synchronous, content-bound write to the processor boundary."""
    if not isinstance(event, Event) or not event.has_trusted_source():
        raise PermissionError("world writes require an intact trusted Event")
    if not isinstance(update, WorldUpdate):
        raise TypeError("update must be a WorldUpdate")
    state = None
    life, take = validate_submission(world, event, update, processor)
    if update.target_id == "object_relationship":
        from cognitive_world.items.relationship import RelationshipAuthority
        if (type(relationship_authority) is not RelationshipAuthority
                or relationship_authority.processor.world_state is not world
                or update.operation != "apply" or update.metadata
                or update.payload != event.changes[1]):
            raise PermissionError("exact governed relationship update required")
        state = relationship_authority.validate(event)
    permit = _ProcessorPermit(
        _SEAL,
        id(world),
        event,
        event._source_snapshot(),
        update,
        _update_snapshot(update),
        state,
        life,
        take,
        event._source_receipt,
    )
    token = _CURRENT.set(permit)
    try:
        yield
    finally:
        _CURRENT.reset(token)
