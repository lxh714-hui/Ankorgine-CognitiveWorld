"""Visual fidelity selection only; neither simulation precision nor permission."""
from typing import Protocol


class AuditoryFidelityPolicy(Protocol):
    """Future channel-local policy; no attenuation model is installed here."""
    def select(self, evidence: object, requested: str) -> str | None: ...


def visual_fidelity(requested, *, detail_authorized):
    if requested not in ("coarse", "detail") or type(detail_authorized) is not bool:
        raise ValueError("closed visual fidelity inputs required")
    return "detail" if requested == "detail" and detail_authorized else "shape"
