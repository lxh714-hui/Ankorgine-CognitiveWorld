"""ResolutionWriteSet/v1: finite existing domain projections, never authority."""
from dataclasses import dataclass

from cognitive_world.core.persistence import PersistedValueCodec
from cognitive_world.core.update import WorldUpdate


@dataclass(frozen=True)
class _WriteIdentity:
    record: object


@dataclass(frozen=True)
class _ExpectedWrite:
    processor: object
    world: object
    history: object
    timeline: object
    tick: object
    permit: object
    encoded: bytes
    version: int = 1
    identity: object = None

    def __deepcopy__(self, memo):
        # Preserve canonical runtime identities, never copy locks or Stores.
        return self


def encode(update):
    if type(update) is not WorldUpdate:
        raise PermissionError('exact WorldUpdate required')
    return PersistedValueCodec().dumps(('ResolutionWriteSet/v1', update.target_id, update.operation,
                                       update.payload, update.metadata))


def project(event, world, history, *, life_authority=None, relationship_authority=None):
    """Read and validate the sealed result; never call a registered Handler."""
    if type(event._trusted_live_resolution_success()) is not bool:
        raise PermissionError('live confirmed Resolution required')
    if not event.changes[1:]:
        return WorldUpdate('environment', 'update', {})
    if event._trusted_live_resolution_success() is not True or len(event.changes) != 2:
        raise PermissionError('one authorized successful domain effect required')
    effect = event.changes[1]
    if type(effect) is not dict:
        raise PermissionError('typed domain effect required')
    kind = effect.get('effect_type')
    if kind in {'door_state_changed', 'actor_location_changed'}:
        from .effect_updates import door_update, passage_update
        update = (door_update if kind == 'door_state_changed' else passage_update)(event, world)
        # Domain validation above closes the single provenance record shape.
        # Recheck slot origins as well as values at Factory and final scope.
        reads = event.metadata['physical_effect_provenance'][0]['state_slot_reads']
        if any(not world.verify_state_slot_record(r, event_history=history) for r in reads):
            raise PermissionError('physical effect state-slot reads are stale or lack authoritative lineage')
        return update
    if kind == 'physical_state_transition_v1':
        from cognitive_world.physics.adapter import current_update
        return current_update(event, world, history)
    if kind == 'item_take_v1':
        from cognitive_world.items.take import validate_event
        _, transition, _ = validate_event(event)
        world.prepare_possession_transition(transition)
        return WorldUpdate('item_possession', 'take', transition)
    if kind == 'governed_object_relation_v1':
        from cognitive_world.items.relationship import RelationshipAuthority
        if type(relationship_authority) is not RelationshipAuthority:
            raise PermissionError('independent relationship authority required')
        relationship_authority.validate(event)
        return WorldUpdate('object_relationship', 'apply', effect)
    if kind in {'life_transition_v1', 'life_transition_v2'}:
        from .life import current_update
        return current_update(event, world, life_authority)
    raise PermissionError('no installed Resolution write-set mapping for effect')


def bind(event, factory):
    """Called by Factory after independent live-source validation."""
    from cognitive_world.cognition.action_expectation import _ActionExecutionReceipt
    from cognitive_world.player.action_source import _PlayerActionReceipt
    from cognitive_world.runtime.host_take import _TakeReceipt
    from cognitive_world.runtime.host_physical import _PhysicalReceipt
    receipt = getattr(event, '_action_execution_receipt', None)
    if type(receipt) is _ActionExecutionReceipt:
        processor = receipt.issuer.processor
    elif type(receipt) is _PlayerActionReceipt:
        processor = receipt.scope.service.processor
    elif type(receipt) in {_TakeReceipt, _PhysicalReceipt}:
        processor = receipt.service.processor
    elif factory.life_authority is not None:
        processor = factory.life_authority.processor
    elif factory.relationship_authority is not None:
        processor = factory.relationship_authority.processor
    else:
        processor = None
    if processor is None:
        raise PermissionError('canonical application Processor required for write-set binding')
    from cognitive_world.event.factory import validate_live_resolution_entry
    validate_live_resolution_entry(event, factory.life_authority,
                                  factory.relationship_authority, processor=processor)
    world, history = processor.world_state, processor.event_history
    update = project(event, world, history, life_authority=factory.life_authority,
                     relationship_authority=factory.relationship_authority)
    record = _ExpectedWrite(processor, world, history, history.timeline_id,
                            event.simulation_tick, event._runtime_write_permit, encode(update))
    # Issuance-only self binding detects even equal-valued record replacement.
    # This is integrity, not execution authority; source checks remain separate.
    object.__setattr__(record, 'identity', _WriteIdentity(record))
    return record


def validate(event, world, processor, actual):
    binding = event._source_receipt.expected_write
    if (type(binding) is not _ExpectedWrite or type(binding.version) is not int or binding.version != 1
            or type(binding.identity) is not _WriteIdentity or binding.identity.record is not binding
            or type(binding.encoded) is not bytes
            or binding.processor is not processor or binding.world is not world
            or binding.history is not processor.event_history
            or binding.timeline != processor.event_history.timeline_id
            or binding.tick != event.simulation_tick
            or binding.permit is not event._runtime_write_permit):
        raise PermissionError('substituted or foreign Resolution write-set binding')
    expected = project(event, world, processor.event_history,
        life_authority=processor.life_authority, relationship_authority=processor.relationship_authority)
    if binding.encoded != encode(expected) or binding.encoded != encode(actual):
        raise PermissionError('Resolution authorization requires its complete exact update')
