"""Existing door/passage domain validation and exact update calculation.

Pure read/validate/project functions; no Handler registration or world apply.
"""
from collections.abc import Mapping
from cognitive_world.core.update import WorldUpdate
from cognitive_world.core.door import DoorState
from cognitive_world.core.passage import PassageState
from cognitive_world.event.environment import (
    _validate_resolution_summary, _validate_physical_effect_provenance,
)

def door_update(event, world_state):
    if not event.has_trusted_source("resolution"):
        raise PermissionError("door effects require a controlled Resolution Event")
    _validate_resolution_summary(event, effect_present=len(event.changes) > 1)
    raw_effects = event.changes[1:]
    if not raw_effects:
        return WorldUpdate("environment", "update", {})
    if any(
        not isinstance(change, Mapping)
        or change.get("effect_type") != "door_state_changed"
        for change in raw_effects
    ):
        raise LookupError("no installed EventHandler supports this Resolution effect")
    effects = raw_effects
    if len(effects) != 1 or len(event.changes) != 2:
        raise ValueError("door Resolution Event must contain one effect")
    effect = effects[0]
    if set(effect) != {"effect_type", "door_id", "expected", "state", "actor_id", "actor_location", "key_id"}:
        raise ValueError("door effect has unsupported fields")
    door_id, expected, state = effect["door_id"], effect["expected"], effect["state"]
    if not isinstance(door_id, str) or not isinstance(expected, DoorState) or not isinstance(state, DoorState):
        raise TypeError("door effect must contain typed door snapshots")
    if expected.door_id != door_id or state.door_id != door_id:
        raise ValueError("door effect identity mismatch")
    _validate_physical_effect_provenance(event, effect, target_id=door_id)
    if expected.is_open:
        from cognitive_world.content.models import KeepClosed
        duties = [d for d in world_state.facts.values() if type(d) is KeepClosed and d.door_id == door_id]
        if (len(duties) != 1 or duties[0].agent_id != effect["actor_id"]
                or duties[0].evidence_tag not in event.metadata["physical_effect_provenance"][0]["verified_conditions"]
                or not event.metadata.get("action_expectation_id") or expected.is_locked):
            raise PermissionError("unbound door maintenance effect")
    if (
        expected.is_open == state.is_open
        or state.is_locked
        or (state.interaction_location_id, state.hand_operable, state.key_id)
        != (expected.interaction_location_id, expected.hand_operable, expected.key_id)
    ):
        raise ValueError("door effect is not a supported door transition")
    current = world_state.environment.get(door_id)
    if current != expected:
        raise ValueError("door state changed after causal assessment")
    actor_id, actor_location, key_id = effect["actor_id"], effect["actor_location"], effect["key_id"]
    from cognitive_world.resolution.interaction_range import capture_reach
    reach = capture_reach(world_state, actor_id, expected.door_id, expected.interaction_location_id)
    if not isinstance(actor_id, str) or world_state.locations.get(actor_id) != actor_location or reach.status != "reachable":
        raise ValueError("actor is no longer at the confirmed door interaction location")
    actor = world_state.get_entity(actor_id)
    if actor is None:
        raise ValueError("actor entity is no longer available")
    if not expected.hand_operable or actor.physical_capabilities is None or "manual_manipulation" not in actor.physical_capabilities:
        raise ValueError("required manual capability is no longer confirmed")
    if key_id is not None and key_id != expected.key_id:
        raise ValueError("required key does not match the confirmed door lock")
    if expected.is_locked and key_id != expected.key_id:
        raise ValueError("locked door transition requires its confirmed key")
    if not expected.is_locked and key_id is not None:
        raise ValueError("unlocked door transition must not claim a key use")
    if key_id is not None and ((key := world_state.get_entity(key_id)) is None or key.type != "tool" or key.owner_id != actor_id
            or world_state.locations.get(key_id, actor_id) != actor_id):
        raise ValueError("required key is not an authoritative tool entity")
    return WorldUpdate("environment", "update", {door_id: state})

def passage_update(event, world_state):
    if not event.has_trusted_source("resolution"):
        raise PermissionError("passage traversal requires a controlled Resolution Event")
    _validate_resolution_summary(event, effect_present=True)
    if len(event.changes) != 2 or not isinstance(event.changes[1], Mapping):
        raise ValueError("passage Event must contain exactly one typed effect")
    effect = event.changes[1]
    required = {
        "effect_type", "passage_id", "expected", "actor_id",
        "expected_location", "destination_location",
    }
    if set(effect) != required or effect.get("effect_type") != "actor_location_changed":
        raise ValueError("unsupported passage effect fields")
    expected = effect["expected"]
    actor_id = effect["actor_id"]
    source = effect["expected_location"]
    destination = effect["destination_location"]
    passage_id = effect["passage_id"]
    if not isinstance(expected, PassageState) or expected.passage_id != passage_id:
        raise TypeError("passage effect must contain its typed expected snapshot")
    _validate_physical_effect_provenance(event, effect, target_id=passage_id)
    if (source, destination) != (expected.source_location_id, expected.destination_location_id):
        raise ValueError("passage effect locations do not match the trusted snapshot")
    if not expected.traversable:
        raise ValueError("passage effect cannot traverse a confirmed blocked passage")
    if world_state.environment.get(passage_id) != expected:
        raise ValueError("passage changed after causal assessment")
    if world_state.locations.get(actor_id) != source:
        raise ValueError("actor location changed after causal assessment")
    actor = world_state.get_entity(actor_id)
    if actor is None or actor.physical_capabilities is None or not any(
        cap in actor.physical_capabilities for cap in ("locomotion", "movement")
    ):
        raise ValueError("locomotion capability is not currently confirmed")
    return WorldUpdate("locations", "update", {actor_id: destination})
