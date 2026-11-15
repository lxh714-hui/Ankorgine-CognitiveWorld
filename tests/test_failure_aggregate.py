from contextlib import ExitStack
from dataclasses import FrozenInstanceError

import pytest

from cognitive_world.runtime.failure_aggregate import (
    FailureEntry, FailureAggregate, ControlFlowFailureAggregate, aggregate_failures,
)
from cognitive_world.runtime.write_fence import RuntimeWriteFence


@pytest.mark.parametrize('types', [
    (ValueError, RuntimeError), (ValueError, KeyboardInterrupt),
    (ValueError, SystemExit), (KeyboardInterrupt, ValueError),
    (KeyboardInterrupt, SystemExit), (ValueError, RuntimeError, SystemExit),
])
def test_categories_identity_order_and_catch(types):
    errors = tuple(t('failure') for t in types)
    entries = tuple(FailureEntry(str(i), e, None) for i, e in enumerate(errors))
    result = aggregate_failures(entries)
    ordinary = all(isinstance(e, Exception) for e in errors)
    assert type(result) is (FailureAggregate if ordinary else ControlFlowFailureAggregate)
    assert isinstance(result, Exception) is ordinary
    for entry, original, actual in zip(entries, errors, result.exceptions):
        assert actual is original and entry.exception is original
    try:
        raise result from None
    except ValueError:
        pytest.fail('member handler swallowed aggregate')
    except Exception as caught:
        assert ordinary and caught is result
    except BaseException as caught:
        assert not ordinary and caught is result
    assert result.__cause__ is None and result.__suppress_context__
    assert result.ordered_entries == entries
    assert str(result) == str(result)
    with pytest.raises(AttributeError):
        result.exceptions = ()


def test_traceback_duplicate_nested_and_chains():
    error = ValueError('same')
    cause, context = RuntimeError('cause'), LookupError('context')
    error.__cause__, error.__context__ = cause, context
    def capture():
        try:
            raise error
        except ValueError as caught:
            return FailureEntry('boundary', caught, caught.__traceback__)
    first, second = capture(), capture()
    assert first.traceback is not second.traceback
    pair = aggregate_failures((first, second))
    assert pair.exceptions[0] is error and pair.exceptions[1] is error
    old = first.traceback
    capture()
    assert first.traceback is old
    assert error.__cause__ is cause and error.__context__ is context
    nested = aggregate_failures((FailureEntry('nested', pair, None), first))
    assert nested.exceptions[0] is pair
    control = aggregate_failures((first, FailureEntry('control', SystemExit(), None)))
    outer = aggregate_failures((first, FailureEntry('nested', control, None)))
    assert type(outer) is ControlFlowFailureAggregate and outer.exceptions[1] is control
    assert aggregate_failures((first,)) is error
    with pytest.raises(FrozenInstanceError):
        first.role = 'changed'
    for category, entries in [(FailureAggregate, (first,)),
                              (ControlFlowFailureAggregate, (first, second))]:
        with pytest.raises((ValueError, TypeError)):
            category(entries)


@pytest.mark.parametrize('build', [lambda: aggregate_failures(()),
    lambda: aggregate_failures((object(),)),
    lambda: FailureEntry('bad', object(), None),
    lambda: FailureEntry('bad', ValueError(), object())])
def test_invalid(build):
    with pytest.raises((ValueError, TypeError)):
        build()


@pytest.mark.parametrize('scopes', [('commit_scope',), ('snapshot_scope',),
    ('commit_scope', 'snapshot_scope'), ('snapshot_scope', 'commit_scope')])
@pytest.mark.parametrize('et,ct', [(ValueError, RuntimeError),
    (ValueError, KeyboardInterrupt), (KeyboardInterrupt, ValueError),
    (KeyboardInterrupt, SystemExit), (None, ValueError), (None, SystemExit),
    (ValueError, None), (None, None)])
def test_fence_boundaries(scopes, et, ct):
    fence = RuntimeWriteFence()
    e, c = et('operation') if et else None, ct('invalidation') if ct else None
    captured = {}
    class Runtime:
        def _finalize_session_invalidation(self):
            if c is not None:
                try:
                    raise c
                except BaseException:
                    captured['c'] = c.__traceback__
                    raise
    fence.bind_session_runtime(Runtime())
    def execute():
        with fence.operation(), ExitStack() as stack:
            for name in scopes:
                stack.enter_context(getattr(fence, name)())
            if e is not None:
                try:
                    raise e
                except BaseException:
                    captured['e'] = e.__traceback__
                    raise
    if e is None and c is None:
        execute()
        assert not fence.recovery_required
        return
    with pytest.raises(BaseException) as caught:
        execute()
    result = caught.value
    assert fence.recovery_required is (c is not None)
    assert fence.frozen is (c is not None)
    assert fence.restore_generation == (1 if c is not None else 0)
    assert fence._commit_depth == 0 and fence._commit_thread is None
    if e is not None and c is not None:
        assert result.exceptions[0] is e and result.exceptions[1] is c
        assert isinstance(result, Exception) is (isinstance(e, Exception) and isinstance(c, Exception))
        for entry, key in zip(result.ordered_entries, ('e', 'c')):
            trace = entry.traceback
            while trace is not None and trace is not captured[key]:
                trace = trace.tb_next
            assert trace is captured[key]
        assert result.__cause__ is None and result.__suppress_context__
        assert result.__context__ is c
    else:
        assert result is (e if e is not None else c)
