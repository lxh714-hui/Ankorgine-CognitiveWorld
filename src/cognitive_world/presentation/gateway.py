"""The sole player-chat output interface and in-memory implementation."""

from copy import deepcopy
from dataclasses import dataclass, field, replace
from threading import RLock
from typing import NamedTuple, Protocol
from weakref import ReferenceType, ref

from cognitive_world.presentation.contracts import (
    NoResultNarrativeMessage, PlayerActionFeedbackMessage, PlayerClarificationMessage, ReadOnlyObservationResult,
    ValidatedMessageBatch,
)
from cognitive_world.presentation.perspective import PerspectiveResolver
from cognitive_world.runtime.context import RuntimeContext
from cognitive_world.runtime.write_fence import RuntimeWriteFence


class ChatOutputGateway(Protocol):
    """Accept fact-backed batches and a separately typed no-result aside."""

    def send(self, batch: ValidatedMessageBatch) -> None:
        """Deliver a validated batch to its bound active player session."""
        ...

    def send_narrative_fallback(self, message: NoResultNarrativeMessage) -> None:
        """Deliver display-only no-result wording, never an Event or fact."""
        ...

    def send_clarification(self, message: PlayerClarificationMessage) -> None:
        """Deliver a typed clarification question without fact provenance."""
        ...

    def send_observation_result(self, result: ReadOnlyObservationResult) -> None:
        """Deliver a read-only query of already authorized facts, without a new Event."""
        ...

    def send_action_feedback(self, message: PlayerActionFeedbackMessage) -> None:
        """Deliver a typed summary of a completed Resolution, not a fact."""
        ...


@dataclass(frozen=True)
class OutputReceipt:
    """Process-local evidence for one send. Matching sends share the original acceptance."""
    output: object
    acceptance: object | None
    channel: str
    session_id: str | None
    recipient_id: str | None
    request_id: str | None
    event_ids: tuple[str, ...]
    count: int
    outcome: str
    failure: tuple | None = field(default=None, repr=False)
    runtime_session_id: str | None = None
    generation: int | None = None


class _ReceiptFailure(NamedTuple):
    channel: str
    outcome: str
    stored_id: int
    error: Exception
    traceback: object
    original_failure: tuple | None
    empty_result: OutputReceipt | None
    stored_ref: ReferenceType | None
    runtime_session_id: str | None
    generation: int | None


@dataclass
class InMemoryChatOutputGateway:
    """Production-callable prototype sink; a future UI can replace its storage."""

    runtime_context: RuntimeContext
    _batches: list[ValidatedMessageBatch] = field(default_factory=list, repr=False)
    _narrative_fallbacks: list[NoResultNarrativeMessage] = field(default_factory=list, repr=False)
    _clarifications: list[PlayerClarificationMessage] = field(default_factory=list, repr=False)
    _observation_results: list[ReadOnlyObservationResult] = field(default_factory=list, repr=False)
    _action_feedback: list[PlayerActionFeedbackMessage] = field(default_factory=list, repr=False)
    _last_error_code: str | None = field(default=None, init=False, repr=False)
    _output_id: object = field(default_factory=object, init=False, repr=False, compare=False)
    _delivery_lock: object = field(default_factory=RLock, init=False, repr=False, compare=False)
    _receipts: list[OutputReceipt] = field(default_factory=list, init=False, repr=False, compare=False)
    _accepted: dict = field(default_factory=dict, init=False, repr=False, compare=False)
    _receipt_failures: list[_ReceiptFailure] = field(default_factory=list, init=False, repr=False, compare=False)

    def _delivery_version(self):
        with self._delivery_lock:
            return len(self._receipts), len(self._receipt_failures)

    def delivery_evidence(self):
        """Read-only local acceptance history, including zero-message batches."""
        with self._delivery_lock:
            return tuple(self._receipts), tuple(self._receipt_failures)

    def _receipt_origin(self, outcome, stored):
        """Resolve the producer's permit before attempting to publish evidence."""
        if outcome == "ACCEPTED" or (stored is None and outcome != "MATCHED"):
            permit = RuntimeWriteFence.current_permit()
            if permit is not None:
                return permit.session_id, permit.restore_generation
        elif stored is not None:
            previous = self._accepted.get(id(stored))
            if previous is not None and previous[0] is stored:
                return previous[1].runtime_session_id, previous[1].generation
            for failure in self._receipt_failures:
                if (failure.outcome == "ACCEPTED" and failure.stored_ref is not None
                        and failure.stored_ref() is stored):
                    return failure.runtime_session_id, failure.generation
        return None, None

    def _record_receipt(self, channel, value, outcome, stored, failure, origin):
        batch = value.batch if isinstance(value, ReadOnlyObservationResult) else value
        messages = batch.messages if isinstance(batch, ValidatedMessageBatch) else (() if value is None else (value,))
        event_ids = tuple(event for message in messages for event in getattr(message, "source_event_ids", ()))
        if isinstance(value, PlayerActionFeedbackMessage):
            event_ids = (value.source_event_id,)
        previous = self._accepted.get(id(stored))
        acceptance = None
        if outcome == "ACCEPTED":
            acceptance = object()
        elif previous is not None and previous[0] is stored:
            acceptance = previous[1].acceptance
        elif outcome == "MATCHED":
            outcome = "UNKNOWN"
        runtime_session_id, generation = origin
        receipt = OutputReceipt(
            self._output_id, acceptance, channel, getattr(batch, "session_id", None),
            getattr(batch, "recipient_id", None), getattr(value, "request_id", None),
            event_ids, len(messages), outcome, failure, runtime_session_id, generation,
        )
        if outcome == "ACCEPTED":
            self._accepted[id(stored)] = (stored, receipt)
        self._receipts.append(receipt)

    def _publish_receipt(self, channel, value, outcome, stored=None, failure=None):
        # A failed evidence write must leave the original send outcome intact.
        with self._delivery_lock:
            position = len(self._receipts)
            origin = self._receipt_origin(outcome, stored)
            try:
                self._record_receipt(channel, value, outcome, stored, failure, origin)
            except Exception as error:
                # A zero-message result has no individual message to carry its identity.
                # Keep the failed observation's exact storage association independently.
                empty = None
                if (outcome == "ACCEPTED" and isinstance(stored, ReadOnlyObservationResult)
                        and not stored.batch.messages):
                    empty = OutputReceipt(
                        self._output_id, None, channel, stored.batch.session_id, stored.batch.recipient_id,
                        stored.request_id, (), 0, "UNKNOWN", (error, error.__traceback__), *origin,
                    )
                self._receipt_failures.append(_ReceiptFailure(
                    channel, outcome, id(stored), error, error.__traceback__, failure, empty,
                    ref(stored) if stored is not None else None, *origin,
                ))
                if stored is not None and outcome == "ACCEPTED":
                    self._accepted.pop(id(stored), None)
                if len(self._receipts) > position:
                    self._receipts[position] = replace(self._receipts[position], outcome="UNKNOWN")

    def _reject_type(self, channel, message):
        try:
            raise TypeError(message)
        except TypeError as error:
            self._publish_receipt(channel, None, "REJECTED", failure=(error, error.__traceback__))
            raise

    def _accept(self, channel, values, value, key, conflict, code):
        # Copy outside the owner lock. Recheck the original deduplication key at append.
        stored = None
        match = None
        failure_outcome = "UNKNOWN"
        try:
            while True:
                with self._delivery_lock:
                    match = next((item for item in values if key(item) == key(value)), None)
                    if match is not None:
                        if match._snapshot() != value._snapshot():
                            if code:
                                self._last_error_code = code
                            failure_outcome = "CONFLICT"
                            raise PermissionError(conflict)
                        outcome = "MATCHED"
                    elif stored is not None:
                        values.append(stored)
                        match = stored
                        outcome = "ACCEPTED"
                    else:
                        outcome = None
                    if outcome is not None:
                        if code:
                            self._last_error_code = None
                        self._publish_receipt(channel, value, outcome, match)
                        return
                stored = deepcopy(value)
        except BaseException as error:
            self._publish_receipt(channel, value, failure_outcome, match, (error, error.__traceback__))
            raise

    def _display_snapshot(self, recipient_id):
        """Pair each projection with its receipt and any original storage evidence failure."""
        with self._delivery_lock:
            failed_storage = {failure.stored_id: failure for failure in self._receipt_failures
                              if failure.outcome == "ACCEPTED" and failure.stored_ref is not None}
            channels = tuple(
                tuple((value, self._accepted.get(id(value))) for value in values)
                for values in (self._batches, self._narrative_fallbacks, self._clarifications,
                               self._observation_results, self._action_feedback)
            )

        def project(channel):
            for value, record in channel:
                target = value.batch if isinstance(value, ReadOnlyObservationResult) else value
                if target.recipient_id == recipient_id:
                    receipt = record[1] if record is not None and record[0] is value else None
                    failure = failed_storage.get(id(value)) if receipt is None else None
                    if failure is not None and failure.stored_ref() is not value:
                        failure = None
                    if failure is not None:
                        receipt = failure.empty_result
                    yield deepcopy(value), receipt, failure
        return tuple(tuple(project(channel)) for channel in channels)

    def send(self, batch: ValidatedMessageBatch) -> None:
        if not isinstance(batch, ValidatedMessageBatch):
            self._last_error_code = "invalid_batch_type"
            self._reject_type("event", "ChatOutputGateway accepts only ValidatedMessageBatch")
        try:
            perspective = PerspectiveResolver(self.runtime_context).resolve()
            if not batch.has_validator_receipt(perspective):
                raise PermissionError("message batch is not validator-issued or was modified")
            if (
                batch.session_id != perspective.session_id
                or batch.recipient_id != perspective.recipient_id
                or batch.observer_id != perspective.observer_id
                or any(
                    message.session_id != perspective.session_id
                    or message.recipient_id != perspective.recipient_id
                    or message.observer_id != perspective.observer_id
                    or not message.has_composition_receipt(perspective)
                    for message in batch.messages
                )
            ):
                raise PermissionError("output target does not match the active session")
        except BaseException as error:
            if isinstance(error, Exception):
                self._last_error_code = "authorization_rejected"
            self._publish_receipt("event", batch, "REJECTED", failure=(error, error.__traceback__))
            raise

        def key(item):
            return (item.session_id, item.recipient_id, tuple(
                event_id for message in item.messages for event_id in message.source_event_ids
            ))

        self._accept("event", self._batches, batch, key,
                     "an Event was already delivered with different content", "conflicting_delivery")

    def messages_for(self, recipient_id: str) -> tuple:
        """Return isolated messages delivered to the given recipient."""
        return tuple(
            deepcopy(message)
            for batch in self._batches
            if batch.recipient_id == recipient_id
            for message in batch.messages
        )

    def send_narrative_fallback(self, message: NoResultNarrativeMessage) -> None:
        """Store a distinct display-only channel, isolated from Event messages."""
        if not isinstance(message, NoResultNarrativeMessage):
            self._last_error_code = "invalid_narrative_type"
            self._reject_type("narrative", "narrative channel accepts only NoResultNarrativeMessage")
        try:
            perspective = PerspectiveResolver(self.runtime_context).resolve()
            if (not message.has_narrative_receipt(perspective)
                    or message.session_id != perspective.session_id
                    or message.recipient_id != perspective.recipient_id
                    or message.observer_id != perspective.observer_id):
                raise PermissionError("narrative fallback is not issued for the active session")
        except BaseException as error:
            if isinstance(error, Exception):
                self._last_error_code = "narrative_authorization_rejected"
            self._publish_receipt("narrative", message, "REJECTED", failure=(error, error.__traceback__))
            raise
        self._accept("narrative", self._narrative_fallbacks, message,
                     lambda item: (item.session_id, item.request_id),
                     "request already has different narrative fallback content", "conflicting_narrative_delivery")

    def narrative_fallbacks_for(self, recipient_id: str) -> tuple[NoResultNarrativeMessage, ...]:
        """Return isolated no-result asides; never mix them into Event messages."""
        return tuple(
            deepcopy(message) for message in self._narrative_fallbacks
            if message.recipient_id == recipient_id
        )

    def send_clarification(self, message: PlayerClarificationMessage) -> None:
        if not isinstance(message, PlayerClarificationMessage):
            self._last_error_code = "invalid_clarification_type"
            self._reject_type("clarification", "clarification channel accepts only PlayerClarificationMessage")
        try:
            perspective = PerspectiveResolver(self.runtime_context).resolve()
            if (not message.has_clarification_receipt(perspective)
                    or message.session_id != perspective.session_id
                    or message.recipient_id != perspective.recipient_id
                    or message.observer_id != perspective.observer_id):
                raise PermissionError("clarification is not issued for the active session")
        except BaseException as error:
            if isinstance(error, Exception):
                self._last_error_code = "clarification_authorization_rejected"
            self._publish_receipt("clarification", message, "REJECTED", failure=(error, error.__traceback__))
            raise
        self._accept("clarification", self._clarifications, message,
                     lambda item: (item.session_id, item.request_id),
                     "request already has different clarification content", "conflicting_clarification_delivery")

    def clarifications_for(self, recipient_id: str) -> tuple[PlayerClarificationMessage, ...]:
        return tuple(
            deepcopy(message) for message in self._clarifications
            if message.recipient_id == recipient_id
        )

    def send_observation_result(self, result: ReadOnlyObservationResult) -> None:
        try:
            perspective = PerspectiveResolver(self.runtime_context).resolve()
            if (not isinstance(result, ReadOnlyObservationResult)
                    or not result.has_result_receipt(perspective)):
                raise PermissionError("read-only observation requires a validated result")
            batch = result.batch
            if (batch.session_id != perspective.session_id or batch.recipient_id != perspective.recipient_id
                    or batch.observer_id != perspective.observer_id
                    or any(not message.has_composition_receipt(perspective)
                           for message in batch.messages)):
                raise PermissionError("observation result belongs to another session")
        except BaseException as error:
            self._publish_receipt("observation", result, "REJECTED", failure=(error, error.__traceback__))
            raise
        self._accept("observation", self._observation_results, result, lambda item: item.request_id,
                     "observation result identity reused with changed facts", None)

    def observation_results_for(self, recipient_id: str) -> tuple[ReadOnlyObservationResult, ...]:
        return tuple(deepcopy(result) for result in self._observation_results
                     if result.batch.recipient_id == recipient_id)

    def send_action_feedback(self, message: PlayerActionFeedbackMessage) -> None:
        if not isinstance(message, PlayerActionFeedbackMessage):
            self._last_error_code = "invalid_action_feedback_type"
            self._reject_type("action_feedback", "action feedback channel accepts only PlayerActionFeedbackMessage")
        try:
            perspective = PerspectiveResolver(self.runtime_context).resolve()
            if (not message.has_feedback_receipt(perspective)
                    or message.session_id != perspective.session_id
                    or message.recipient_id != perspective.recipient_id
                    or message.observer_id != perspective.observer_id):
                raise PermissionError("action feedback is not issued for the active session")
        except BaseException as error:
            if isinstance(error, Exception):
                self._last_error_code = "action_feedback_authorization_rejected"
            self._publish_receipt("action_feedback", message, "REJECTED", failure=(error, error.__traceback__))
            raise
        self._accept("action_feedback", self._action_feedback, message,
                     lambda item: (item.session_id, item.request_id),
                     "request already has different action feedback", "conflicting_action_feedback_delivery")

    def action_feedback_for(self, recipient_id: str) -> tuple[PlayerActionFeedbackMessage, ...]:
        return tuple(deepcopy(message) for message in self._action_feedback
                     if message.recipient_id == recipient_id)

    @property
    def last_error_code(self) -> str | None:
        """Expose only a non-sensitive status label for host diagnostics."""
        return self._last_error_code
