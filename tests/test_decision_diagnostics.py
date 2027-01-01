"""v1 resource admission and RFC 8785 published interoperability samples."""
from dataclasses import FrozenInstanceError, replace
from hashlib import sha256
import json
import struct

import pytest
import rfc8785

from cognitive_world.decision.diagnostics import (
    CandidateDiagnostic, DecisionDiagnostics, canonical, number, shape,
)


# RFC 8785 Appendix B: binary64 bit patterns and required JSON spelling.
@pytest.mark.parametrize('bits,expected', [
    ('0000000000000000','0'), ('8000000000000000','0'),
    ('0000000000000001','5e-324'), ('8000000000000001','-5e-324'),
    ('7fefffffffffffff','1.7976931348623157e+308'),
    ('ffefffffffffffff','-1.7976931348623157e+308'),
    ('4340000000000000','9007199254740992'),
    ('c340000000000000','-9007199254740992'),
    ('4430000000000000','295147905179352830000'),
    ('44b52d02c7e14af5','9.999999999999997e+22'),
    ('44b52d02c7e14af6','1e+23'), ('44b52d02c7e14af7','1.0000000000000001e+23'),
    ('444b1ae4d6e2ef4e','999999999999999700000'),
    ('444b1ae4d6e2ef4f','999999999999999900000'),
    ('444b1ae4d6e2ef50','1e+21'), ('3eb0c6f7a0b5ed8c','9.999999999999997e-7'),
    ('3eb0c6f7a0b5ed8d','0.000001'), ('41b3de4355555553','333333333.3333332'),
    ('41b3de4355555554','333333333.33333325'),
    ('41b3de4355555555','333333333.3333333'),
    ('41b3de4355555556','333333333.3333334'),
    ('41b3de4355555557','333333333.33333343'),
    ('becbf647612f3696','-0.0000033333333333333333'),
    ('43143ff3c1cb0959','1424953923781206.2'),
])
def test_rfc8785_appendix_b(bits, expected):
    assert canonical(struct.unpack('>d', bytes.fromhex(bits))[0]) == expected.encode()


def test_rfc8785_unicode_order_and_bytes():
    # Section 3.2.3 ordering is UTF-16, not Python code-point ordering.
    keys = ['\u20ac', '\r', '\ufb33', '1', '\U0001f600', '\u0080', '\u00f6']
    encoded = canonical(dict.fromkeys(keys, 0))
    assert list(json.loads(encoded)) == ['\r', '1', '\u0080', '\u00f6', '\u20ac', '\U0001f600', '\ufb33']
    value = {'text': '\U0001f600\n\x00"\\é'}
    expected = '{"text":"😀\\n\\u0000\\"\\\\é"}'.encode('utf-8')
    assert canonical(value) == expected
    assert len(canonical(value)) == len(expected)
    assert sha256(canonical(value)).digest() == sha256(expected).digest()


@pytest.mark.parametrize('value', [float('nan'), float('inf'), -float('inf'), '\ud800', {'\udfff': 0}])
def test_jcs_invalid_values(value):
    with pytest.raises((ValueError, rfc8785.CanonicalizationError, UnicodeError)):
        canonical(value)


def row(identity='c'):
    return CandidateDiagnostic(identity, 'a'*64, 1.0, (('f', 0.5),), ('unknown',))


def diagnostic(rows=None):
    return DecisionDiagnostics(1, 'proposal', 'owner', 'c', 'b'*64, rows or (row(),))


@pytest.mark.parametrize('value', [True, False, float('nan'), float('inf'), -float('inf'), 2**53, -(2**53)])
def test_numeric_admission_rejects(value):
    with pytest.raises(ValueError):
        number(value)


@pytest.mark.parametrize('value', [2**53-1, -(2**53-1), 5e-324, -1.7976931348623157e308])
def test_numeric_admission_preserves(value):
    assert number(value) is value


def test_all_local_maxima_complete_and_immutable():
    rows = tuple(CandidateDiagnostic('c' if i == 0 else str(i), 'a'*64, 1,
        tuple(('x'*34, 1.0) for _ in range(22)), tuple('😀'*534 for _ in range(52))) for i in range(6))
    d = diagnostic(rows)
    assert shape(d.projection()) == 751
    assert len(d.candidates[5].factors) == 22
    assert d.candidates[5].uncertainty == rows[5].uncertainty
    assert DecisionDiagnostics.from_projection(json.loads(d.canonical_bytes())) == d
    with pytest.raises(FrozenInstanceError):
        d.owner_id = 'another'


@pytest.mark.parametrize('field,good,bad', [
    ('candidate_id', '😀'*128, '😀'*129),
    ('factors', tuple(('f', 1) for _ in range(22)), tuple(('f', 1) for _ in range(23))),
    ('factors', ((' '*34, 1),), ((' '*35, 1),)),
    ('uncertainty', (' '*534,), (' '*535,)),
    ('uncertainty', ('u',)*52, ('u',)*53),
])
def test_local_boundary(field, good, bad):
    assert getattr(replace(row(), **{field: good}), field) == good
    with pytest.raises(ValueError):
        replace(row(), **{field: bad})


def test_candidates_schema_and_shape():
    diagnostic((row(), *(row(str(i)) for i in range(5))))
    with pytest.raises(ValueError): diagnostic((row(), *(row(str(i)) for i in range(6))))
    with pytest.raises(ValueError): diagnostic((row(), row()))
    for kwargs in ({'candidates': ()}, {'schema_version': True}, {'owner_id': ' '*129}):
        with pytest.raises(ValueError): replace(diagnostic(), **kwargs)
    for kwargs in ({'factors': ((['nested'], 1),)}, {'uncertainty': (['nested'],)}, {'candidate_id': '\ud800'}):
        with pytest.raises(ValueError): replace(row(), **kwargs)
    with pytest.raises(ValueError): shape([0]*751)
    with pytest.raises(ValueError): shape([[[[[[0]]]]]])
    with pytest.raises(ValueError): DecisionDiagnostics.from_projection(None)
    with pytest.raises(ValueError): DecisionDiagnostics.from_projection({**json.loads(diagnostic().canonical_bytes()), 'extra': 1})


def test_execution_limit_remains_independent():
    from cognitive_world.resolution.causal import _attempt_value
    assert not _attempt_value([0]*17)
    assert len(replace(row(), factors=tuple(('f', 1) for _ in range(22))).factors) == 22


def test_exact_derived_canonical_maximum():
    from cognitive_world.decision.diagnostics import MAX_CANONICAL_BYTES
    value = -3.3333333333333333e-6
    assert len(canonical(value)) == 25
    rows = tuple(CandidateDiagnostic('\x00'*127+chr(i), 'a'*64, value,
        tuple(('\x00'*34, value) for _ in range(22)), ('\x00'*534,)*52) for i in range(6))
    d = DecisionDiagnostics(1, '\x00'*128, '\x00'*128, rows[0].candidate_id, 'b'*64, rows)
    assert len(d.canonical_bytes()) == MAX_CANONICAL_BYTES == 1_039_759
    # One additional 1-byte raw character exceeds the identity ceiling;
    # there is no structurally valid max+1 object under the closed schema.
    with pytest.raises(ValueError): replace(d, owner_id=d.owner_id+'x')


def test_missing_empty_malformed_and_overbudget_are_distinct():
    from cognitive_world.decision.diagnostics import (
        MissingDiagnostics, EmptyDiagnostics, MalformedDiagnostics, DiagnosticsBudgetExceeded,
    )
    with pytest.raises(MissingDiagnostics): DecisionDiagnostics.from_projection(None)
    with pytest.raises(EmptyDiagnostics): replace(diagnostic(), candidates=())
    with pytest.raises(MalformedDiagnostics): replace(row(), score=True)
    with pytest.raises(DiagnosticsBudgetExceeded): replace(row(), uncertainty=('u',)*53)
    assert replace(row(), factors=(), uncertainty=()).factors == ()
