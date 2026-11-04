"""Deferred structure demand, separate from attribute lookup and installation."""
from dataclasses import dataclass
from enum import Enum
from cognitive_world.core.physical import identity


class StructureKnowledge(Enum):
    DETERMINED = "existence_determined_unmaterialized"
    PARTIAL = "existence_determined_structure_partial"
    UNKNOWN = "existence_undetermined"


@dataclass(frozen=True)
class StructureRequest:
    request_id: str
    target_id: str
    timeline_id: str
    knowledge: StructureKnowledge

    def __post_init__(self):
        for value in (self.request_id, self.target_id, self.timeline_id):
            identity(value)
        if type(self.knowledge) is not StructureKnowledge:
            raise TypeError("explicit structure knowledge required")


def request_structure(request):
    """Pure and repeatable: no allocation, installation, knowledge or movement."""
    if type(request) is not StructureRequest:
        raise TypeError("typed structure request required")
    request.__post_init__()
    return (request, "deferred")
