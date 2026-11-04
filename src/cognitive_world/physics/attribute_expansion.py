"""Read-only, minimal projection of existing typed physical properties.

This boundary does not determine missing facts or authorize materialization.
There is deliberately no cache or structure-generation dependency.
"""
from dataclasses import dataclass

from cognitive_world.core.physical import PhysicalStateSet, PhysicalValue, identity


@dataclass(frozen=True)
class AttributeRequest:
    entity_id: str
    property_name: str

    def __post_init__(self):
        identity(self.entity_id)
        identity(self.property_name)


@dataclass(frozen=True)
class AttributeResult:
    status: str
    value: PhysicalValue | None = None

    def __post_init__(self):
        if type(self.status) is not str or self.status not in ("existing", "unresolved"):
            raise ValueError("unsupported attribute read status")
        if self.status == "existing":
            if type(self.value) is not PhysicalValue:
                raise TypeError("existing result requires a typed physical value")
            self.value.__post_init__()
        elif self.value is not None:
            raise ValueError("unresolved result cannot carry a value")


def read_property(state, request):
    """Project exactly one existing property; missing is unresolved, not absent."""
    if type(request) is not AttributeRequest:
        raise TypeError("typed attribute request required")
    request.__post_init__()
    if state is None:
        return AttributeResult("unresolved")
    if type(state) is not PhysicalStateSet:
        raise TypeError("typed physical state required")
    state.__post_init__()
    if state.entity_id != request.entity_id:
        raise PermissionError("attribute target identity mismatch")
    value = state.get(request.property_name)
    return AttributeResult("unresolved") if value is None else AttributeResult("existing", value)
