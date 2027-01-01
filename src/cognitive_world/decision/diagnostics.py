"""DecisionDiagnostics/v1 admission. Explanations confer no execution authority."""

from dataclasses import dataclass
from hashlib import sha256
import json
import math
import re

import rfc8785

SAFE_INTEGER = 2**53 - 1
# Derived from the closed schema: maximal JSON escapes, 25-byte binary64
# spelling, all six candidates at every structural maximum. Not an execution budget.
MAX_CANONICAL_BYTES = 1_039_759


class MissingDiagnostics(ValueError):
    code = 'missing_diagnostics'


class EmptyDiagnostics(ValueError):
    code = 'empty_diagnostics'


class MalformedDiagnostics(ValueError):
    code = 'malformed_diagnostics'


class DiagnosticsBudgetExceeded(ValueError):
    code = 'diagnostics_budget_exceeded'


def text(value, maximum, *, required=False):
    if type(value) is not str or (required and not value):
        raise MalformedDiagnostics("invalid raw diagnostic text")
    if len(value) > maximum:
        raise DiagnosticsBudgetExceeded("raw diagnostic text budget exceeded")
    if any(0xD800 <= ord(c) <= 0xDFFF for c in value):
        raise MalformedDiagnostics("invalid Unicode scalar value")
    return value


def number(value):
    if (type(value) not in (int, float)
            or (type(value) is int and abs(value) > SAFE_INTEGER)
            or (type(value) is float and not math.isfinite(value))):
        raise MalformedDiagnostics("finite binary64 or safe integer required")
    return value


def canonical(value):
    """New v1 encoding only; never used for legacy fingerprints."""
    return rfc8785.dumps(value)


def loads_canonical(value):
    # JCS can spell a binary64 as an integral token above the safe *Python int*
    # range. Decode those tokens as binary64, then require exact JCS round-trip.
    def integer(token):
        result = int(token)
        return result if abs(result) <= SAFE_INTEGER else float(token)
    result = json.loads(value, parse_int=integer)
    if canonical(result) != value:
        raise ValueError('noncanonical v1 JSON')
    return result


def digest(value):
    return sha256(canonical(value)).hexdigest()


def hex_digest(value):
    if type(value) is not str or re.fullmatch('[0-9a-f]{64}', value) is None:
        raise ValueError("invalid SHA-256 digest")


def shape(value, *, nodes=751, depth=5):
    pending = [(value, 0)]
    count = 0
    while pending:
        item, level = pending.pop()
        count += 1
        if count > nodes or level > depth:
            raise DiagnosticsBudgetExceeded("diagnostic structural budget exceeded")
        if type(item) is dict:
            pending.extend((v, level + 1) for v in item.values())
        elif type(item) in (list, tuple):
            pending.extend((v, level + 1) for v in item)
    return count


@dataclass(frozen=True)
class CandidateDiagnostic:
    candidate_id: str
    candidate_payload_digest: str
    score: int | float
    factors: tuple[tuple[str, int | float], ...]
    uncertainty: tuple[str, ...]

    def __post_init__(self):
        text(self.candidate_id, 128, required=True)
        hex_digest(self.candidate_payload_digest)
        number(self.score)
        if type(self.factors) is not tuple:
            raise MalformedDiagnostics("immutable factors required")
        if len(self.factors) > 22:
            raise DiagnosticsBudgetExceeded("factor budget exceeded")
        for pair in self.factors:
            if type(pair) is not tuple or len(pair) != 2:
                raise MalformedDiagnostics("flat immutable factor pair required")
            text(pair[0], 34, required=True)
            number(pair[1])
        if type(self.uncertainty) is not tuple:
            raise MalformedDiagnostics("immutable uncertainty required")
        if len(self.uncertainty) > 52:
            raise DiagnosticsBudgetExceeded("uncertainty budget exceeded")
        for value in self.uncertainty:
            text(value, 534)

    def projection(self):
        return {"candidate_id": self.candidate_id,
                "candidate_payload_digest": self.candidate_payload_digest,
                "score": self.score, "factors": self.factors,
                "uncertainty": self.uncertainty}


@dataclass(frozen=True)
class DecisionDiagnostics:
    schema_version: int
    proposal_id: str
    owner_id: str
    selected_candidate_id: str
    selection_context_digest: str
    candidates: tuple[CandidateDiagnostic, ...]

    def __post_init__(self):
        if type(self.schema_version) is not int or self.schema_version != 1:
            raise ValueError("unsupported DecisionDiagnostics schema")
        for value in (self.proposal_id, self.owner_id, self.selected_candidate_id):
            text(value, 128, required=True)
        hex_digest(self.selection_context_digest)
        if type(self.candidates) is not tuple or any(type(c) is not CandidateDiagnostic for c in self.candidates):
            raise MalformedDiagnostics("invalid diagnostic candidate set")
        if not self.candidates:
            raise EmptyDiagnostics("empty diagnostic candidate set")
        if len(self.candidates) > 6:
            raise DiagnosticsBudgetExceeded("diagnostic candidate budget exceeded")
        ids = [c.candidate_id for c in self.candidates]
        if len(set(ids)) != len(ids) or self.selected_candidate_id not in ids:
            raise ValueError("duplicate or missing selected diagnostic identity")
        for candidate in self.candidates:
            candidate.__post_init__()
        shape(self.projection())

    def projection(self):
        return {"schema_version": self.schema_version, "proposal_id": self.proposal_id,
                "owner_id": self.owner_id, "selected_candidate_id": self.selected_candidate_id,
                "selection_context_digest": self.selection_context_digest,
                "candidates": [c.projection() for c in self.candidates]}

    def canonical_bytes(self):
        self.__post_init__()
        encoded = canonical(self.projection())
        if len(encoded) > MAX_CANONICAL_BYTES:
            raise ValueError('diagnostic canonical byte budget exceeded')
        return encoded

    @property
    def sha256_hex(self):
        return sha256(self.canonical_bytes()).hexdigest()

    @classmethod
    def from_projection(cls, value):
        if value is None:
            raise MissingDiagnostics('missing DecisionDiagnostics/v1')
        expected = {"schema_version", "proposal_id", "owner_id", "selected_candidate_id",
                    "selection_context_digest", "candidates"}
        if type(value) is not dict or set(value) != expected or type(value['candidates']) is not list:
            raise ValueError("missing or malformed DecisionDiagnostics/v1")
        rows = []
        for row in value['candidates']:
            if (type(row) is not dict or set(row) != {"candidate_id", "candidate_payload_digest",
                    "score", "factors", "uncertainty"}
                    or type(row['factors']) is not list or type(row['uncertainty']) is not list
                    or any(type(p) is not list or len(p) != 2 for p in row['factors'])):
                raise ValueError("malformed candidate diagnostic")
            rows.append(CandidateDiagnostic(row['candidate_id'], row['candidate_payload_digest'],
                row['score'], tuple(tuple(p) for p in row['factors']), tuple(row['uncertainty'])))
        return cls(**{**value, 'candidates': tuple(rows)})
