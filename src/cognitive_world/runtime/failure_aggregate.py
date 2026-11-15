"""Ordered diagnostic failures, without lifecycle authority or global hooks."""

from dataclasses import dataclass
from types import TracebackType


@dataclass(frozen=True)
class FailureEntry:
    role: str
    exception: BaseException
    traceback: TracebackType | None

    def __post_init__(self):
        if not isinstance(self.role, str):
            raise TypeError("failure role must be text")
        if not isinstance(self.exception, BaseException):
            raise TypeError("failure member must be a BaseException")
        if self.traceback is not None and not isinstance(self.traceback, TracebackType):
            raise TypeError("failure traceback must be a traceback or None")


class _AggregateView:
    @property
    def ordered_entries(self):
        return self._entries

    @property
    def exceptions(self):
        return tuple(entry.exception for entry in self._entries)

    def _initialize(self, entries, control):
        entries = tuple(entries)
        if len(entries) < 2:
            raise ValueError("an aggregate requires at least two failures")
        if any(not isinstance(entry, FailureEntry) for entry in entries):
            raise TypeError("aggregate members must be FailureEntry values")
        if any(not isinstance(entry.exception, Exception) for entry in entries) != control:
            raise TypeError("failure members do not match aggregate category")
        self._entries = entries
        self.args = (f"{len(entries)} failures",)


class FailureAggregate(_AggregateView, Exception):
    def __init__(self, entries):
        self._initialize(entries, False)


class ControlFlowFailureAggregate(_AggregateView, BaseException):
    def __init__(self, entries):
        self._initialize(entries, True)


def aggregate_failures(entries):
    """Return the original single failure or an ordered project aggregate."""
    entries = tuple(entries)
    if not entries:
        raise ValueError("at least one failure is required")
    if any(not isinstance(entry, FailureEntry) for entry in entries):
        raise TypeError("aggregate members must be FailureEntry values")
    if len(entries) == 1:
        return entries[0].exception
    category = (FailureAggregate if all(isinstance(e.exception, Exception) for e in entries)
                else ControlFlowFailureAggregate)
    return category(entries)
