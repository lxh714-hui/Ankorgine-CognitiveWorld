import pytest
from cognitive_world.core.physical import PhysicalPropertyDefinition, PhysicalValue, PhysicalStateSet
from cognitive_world.physics.attribute_expansion import AttributeRequest, read_property
from cognitive_world.content.structure_request import StructureKnowledge, StructureRequest, request_structure


def test_minimal_existing_projection_preserves_unknown_and_false():
    value = PhysicalValue(PhysicalPropertyDefinition(1, "open", "boolean", None), False)
    state = PhysicalStateSet(1, "item", (value,))
    assert read_property(state, AttributeRequest("item", "open")).value == value
    assert read_property(state, AttributeRequest("item", "missing")).status == "unresolved"
    assert read_property(None, AttributeRequest("item", "open")).status == "unresolved"
    assert state.properties == (value,)
    with pytest.raises(PermissionError):
        read_property(state, AttributeRequest("other", "open"))


@pytest.mark.parametrize("knowledge", list(StructureKnowledge))
def test_structure_request_is_repeatable_and_timeline_field_affects_equality(knowledge):
    request = StructureRequest("request", "target", "child", knowledge)
    assert request_structure(request) == request_structure(request) == (request, "deferred")
    assert request != StructureRequest("request", "target", "sibling", knowledge)


def test_no_implicit_cluster_or_structure_authority():
    with pytest.raises(TypeError):
        AttributeRequest("item", "open", cluster=True)
    with pytest.raises(TypeError):
        StructureRequest("request", "target", "timeline", "unknown")


def test_visual_fidelity_respects_supplied_detail_flag_and_requested_precision():
    from cognitive_world.observation.fidelity import visual_fidelity
    assert visual_fidelity("detail", detail_authorized=False) == "shape"
    assert visual_fidelity("detail", detail_authorized=True) == "detail"
    assert visual_fidelity("coarse", detail_authorized=True) == "shape"
    with pytest.raises(ValueError):
        visual_fidelity("ultra", detail_authorized=True)


@pytest.mark.parametrize("status,value", [("accepted", None), ("existing", None),
    ("existing", False), ("existing", 0), ("unresolved", False), ("unresolved", 0)])
def test_attribute_result_rejects_invalid_status_value_combinations(status, value):
    from cognitive_world.physics.attribute_expansion import AttributeResult
    with pytest.raises((TypeError, ValueError)):
        AttributeResult(status, value)


def test_existing_numeric_zero_is_not_unresolved():
    from cognitive_world.physics.attribute_expansion import AttributeResult
    value = PhysicalValue(PhysicalPropertyDefinition(1, "mass", "number", "kg", 0), 0)
    result = AttributeResult("existing", value)
    assert result.status == "existing" and result.value.value == 0
    assert AttributeResult("unresolved").value is None


def test_unresolved_read_does_not_become_failure_event_or_world_change(monkeypatch):
    from test_pluggable_physics import Host
    from cognitive_world.physics.attribute_expansion import AttributeResult
    import cognitive_world.physics.engine as engine
    host = Host()
    world = host.runtime.context.world_state
    history = host.runtime.context.event_history
    before = (world.entities, world.relationships, world.locations, history.get_events())
    monkeypatch.setattr(engine, "read_property", lambda *args: AttributeResult("unresolved"))
    result, event = host.run()
    assert not result.confirmed and event is None
    assert (world.entities, world.relationships, world.locations, history.get_events()) == before


def test_missing_typed_property_and_unsupported_operation_are_distinct():
    from dataclasses import replace
    from test_pluggable_physics import Host
    from cognitive_world.physics.adapter import capture
    from cognitive_world.physics.engine import InteractionRequest, BooleanTransitionEngine
    host = Host()
    request = InteractionRequest(host.owner, host.target, "operate")
    context, _ = capture(host.runtime.context.world_state, host.runtime.context.event_history, request)
    missing = replace(context, states=tuple(replace(s, properties=()) for s in context.states))
    outcome = BooleanTransitionEngine().evaluate(request, missing)
    assert outcome.status == "unresolved" and outcome.delta is None
    unsupported = BooleanTransitionEngine().evaluate(replace(request, operation="not-installed"), context)
    assert unsupported.status == "unsupported" and unsupported.delta is None
