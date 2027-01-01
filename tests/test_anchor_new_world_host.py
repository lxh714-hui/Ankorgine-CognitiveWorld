"""A fresh package enters the real Core without a scene-specific Core branch."""

from pathlib import Path
import json
from threading import Event
from time import monotonic, sleep

import pytest

from anchor_desktop.host import start_new_world, resume_saved_world
from cognitive_world.content.persistence import scenario_snapshot_codec
from anchor_desktop.product_gateway import DesktopProductGateway
from anchor_desktop.world_packages import WorldPackageCatalog
from cognitive_world.core.persistence import HmacPersistenceTrust, sha256_hex
from cognitive_world.core.world_state import WorldState
from cognitive_world.player.async_coordinator import PlayerTaskExecutionState
from cognitive_world.player.service import PlayerActionRequest
from cognitive_world.player.input_understanding import (
    InputUnderstandingStatus, PlayerInputAssessment, PlayerInputRequest,
)
from cognitive_world.runtime.save_manager import SaveManager


PACKAGES = Path(__file__).parents[1] / "src" / "anchor_desktop" / "worlds"


@pytest.mark.parametrize("world_id", ("clockwork-library", "rain-harbor"))
def test_old_clarification_cannot_rebind_after_formal_travel(world_id):
    """Audit reproduction: the new room also offers candidate-1, a different entity."""
    from dataclasses import replace
    from cognitive_world.content.models import MechanismTemplate
    from cognitive_world.event.factory import SystemEventFactory

    package = WorldPackageCatalog(PACKAGES).package(world_id)
    locations = list(package.proposal.locations)
    locations[0] = replace(locations[0], mechanisms=locations[0].mechanisms + (
        MechanismTemplate("aux-door", "door"),
    ))
    locations[1] = replace(locations[1], mechanisms=(
        MechanismTemplate("replacement-door", "door"),
    ))
    package = replace(package, proposal=replace(package.proposal, locations=tuple(locations)))
    session = start_new_world(package, trust=HmacPersistenceTrust(b"rebind-test-key" * 4),
                              input_understanding_provider=CandidateInteractionInterpreter(clarify=True))
    try:
        service = session.player_service
        context = session.runtime.context
        binding = context.player_session
        original_pairs = service._request_candidates()
        original_target = original_pairs[0][1]
        first = session.player_tasks.submit_input(PlayerInputRequest(
            "old-choice", binding.session_id, world_id, "Operate the selected object.",
        ))
        assert session.player_tasks.completion(first).result(timeout=5).outcome_status == "clarification_required"
        passage = next(ref for candidate, ref in original_pairs if candidate.kind == "passage")
        old_location = context.world_state.locations[binding.controlled_agent_id]
        with session.runtime.write_fence.operation():
            service.submit(PlayerActionRequest(
                "formal-travel", binding.session_id, world_id, "travel",
                "walk through the passage", passage,
            ))
        new_location = context.world_state.locations[binding.controlled_agent_id]
        assert new_location != old_location
        assert any(event.has_trusted_source("resolution") for event in
                   context.event_history.get_events())
        target = next(ref for ref, value in context.world_state.environment.items()
                      if getattr(value, "interaction_location_id", None) == new_location)
        session.runtime.event_processor.dispatch_with_evidence(SystemEventFactory().create(
            event_id="observe-after-travel", event_type="environment_state_observed",
            timestamp="0", simulation_tick=context.clock.current_time,
            changes=[{"environment_id": target}],
        ))
        assert service._request_candidates()[0][1] != original_target
        before_events = context.event_history.get_events()
        before_state = dict(context.world_state.environment)
        answer = session.player_tasks.submit_input(PlayerInputRequest(
            "old-choice-answer", binding.session_id, world_id, "1",
            clarification_id="old-choice",
        ))
        assert session.player_tasks.completion(answer).result(timeout=5).outcome_status == "clarification_expired"
        assert context.event_history.get_events() == before_events
        assert context.world_state.environment == before_state
        assert not context.world_state.environment[original_target].is_open
        assert not context.world_state.environment[target].is_open
    finally:
        session.close()


def test_clarification_keeps_original_identity_when_candidate_order_and_handles_change(monkeypatch):
    from dataclasses import replace

    session = start_new_world(_without_duties(WorldPackageCatalog(PACKAGES).package("rain-harbor")),
                              trust=HmacPersistenceTrust(b"ordered-choice-key" * 4),
                              input_understanding_provider=CandidateInteractionInterpreter(clarify=True))
    try:
        service = session.player_service
        binding = session.runtime.context.player_session
        original = service._request_candidates
        selected = original()[0][1]
        first = session.player_tasks.submit_input(PlayerInputRequest(
            "ordered-choice", binding.session_id, "rain-harbor", "Operate this object.",
        ))
        assert session.player_tasks.completion(first).result(timeout=5).outcome_status == "clarification_required"
        monkeypatch.setattr(service, "_request_candidates", lambda: tuple(
            (replace(candidate, handle=f"candidate-{index}"), reference)
            for index, (candidate, reference) in enumerate(reversed(original()), 1)
        ))
        before = len(session.runtime.context.event_history.get_events())
        second = session.player_tasks.submit_input(PlayerInputRequest(
            "ordered-answer", binding.session_id, "rain-harbor", "1",
            clarification_id="ordered-choice",
        ))
        assert session.player_tasks.completion(second).result(timeout=5).outcome_status == "resolved"
        assert session.runtime.context.world_state.environment[selected].is_open
        assert len(session.runtime.context.event_history.get_events()) == before + 1
    finally:
        session.close()


def test_clarification_survives_unrelated_formal_world_change():
    from cognitive_world.core.update import WorldUpdate
    from cognitive_world.event.factory import SystemEventFactory
    from cognitive_world.event.handler import EventHandler

    session = start_new_world(_without_duties(WorldPackageCatalog(PACKAGES).package("rain-harbor")),
                              trust=HmacPersistenceTrust(b"unrelated-choice-key" * 4),
                              input_understanding_provider=CandidateInteractionInterpreter(clarify=True))
    try:
        context = session.runtime.context
        binding = context.player_session
        target = session.player_service._request_candidates()[0][1]
        first = session.player_tasks.submit_input(PlayerInputRequest(
            "unrelated-choice", binding.session_id, "rain-harbor", "Operate this object.",
        ))
        assert session.player_tasks.completion(first).result(timeout=5).outcome_status == "clarification_required"

        class RecordUnrelatedFact(EventHandler):
            def handle(self, event):
                return WorldUpdate("facts", "update", {"unrelated-audit-fact": True})

        session.runtime.event_processor.register_handler("test_unrelated_fact", RecordUnrelatedFact())
        session.runtime.event_processor.dispatch_with_evidence(SystemEventFactory().create(
            event_id="unrelated-formal-change", event_type="test_unrelated_fact", timestamp="0",
        ))
        assert context.world_state.facts["unrelated-audit-fact"] is True
        before = len(context.event_history.get_events())
        second = session.player_tasks.submit_input(PlayerInputRequest(
            "unrelated-answer", binding.session_id, "rain-harbor", "1",
            clarification_id="unrelated-choice",
        ))
        assert session.player_tasks.completion(second).result(timeout=5).outcome_status == "resolved"
        assert context.world_state.environment[target].is_open
        assert len(context.event_history.get_events()) == before + 1
    finally:
        session.close()


@pytest.mark.parametrize("wrong_selection", ("unlisted", "wrong_ordinal"))
def test_choice_rejects_authorized_candidate_outside_displayed_options(wrong_selection):
    from dataclasses import replace
    from cognitive_world.content.models import MechanismTemplate

    class WrongChoice(CandidateInteractionInterpreter):
        def understand_candidates(self, request, *, candidates):
            doors = tuple(item for item in candidates if item.kind == "door")
            assert len(doors) == 2
            return PlayerInputAssessment(
                InputUnderstandingStatus.CLARIFICATION_REQUIRED,
                "open a door", "push the door", None,
                ("target",), "Which door?", "choice",
                tuple(item.handle for item in doors),
            )

        def resolve_clarification(self, request, *, original, prior, candidates):
            selected = next(item for item in candidates if item.handle == (
                prior.option_handles[1] if wrong_selection == "wrong_ordinal" else
                next(item.handle for item in candidates if item.handle not in prior.option_handles)
            ))
            return PlayerInputAssessment(InputUnderstandingStatus.ACTION, prior.intent,
                                         selected.supported_methods[0], selected.handle)

    package = WorldPackageCatalog(PACKAGES).package("rain-harbor")
    locations = list(package.proposal.locations)
    locations[0] = replace(locations[0], mechanisms=locations[0].mechanisms + (
        MechanismTemplate("second-door", "door"),
    ))
    package = replace(package, proposal=replace(package.proposal, locations=tuple(locations)))
    session = start_new_world(package, trust=HmacPersistenceTrust(b"wrong-choice-key" * 4),
                              input_understanding_provider=WrongChoice())
    try:
        binding = session.runtime.context.player_session
        first = session.player_tasks.submit_input(PlayerInputRequest(
            "subset-question", binding.session_id, "rain-harbor", "Open a door.",
        ))
        assert session.player_tasks.completion(first).result(timeout=5).outcome_status == "clarification_required"
        before_events = session.runtime.context.event_history.get_events()
        before_state = dict(session.runtime.context.world_state.environment)
        second = session.player_tasks.submit_input(PlayerInputRequest(
            "subset-answer", binding.session_id, "rain-harbor", "1",
            clarification_id="subset-question",
        ))
        assert session.player_tasks.completion(second).result(timeout=5).outcome_status == "reasoning_unavailable"
        assert session.runtime.context.event_history.get_events() == before_events
        assert session.runtime.context.world_state.environment == before_state
        assert all(event.cause != "subset-answer" for event in before_events)
    finally:
        session.close()


def test_free_text_clarification_keeps_authorized_target_path():
    class FreeText(CandidateInteractionInterpreter):
        def understand_candidates(self, request, *, candidates):
            return PlayerInputAssessment(
                InputUnderstandingStatus.CLARIFICATION_REQUIRED,
                "open the observed door", "push the door", None,
                ("target",), "Which object?", "free_text",
            )

        def resolve_clarification(self, request, *, original, prior, candidates):
            door = next(item for item in candidates if item.kind == "door")
            return PlayerInputAssessment(InputUnderstandingStatus.ACTION, prior.intent,
                                         door.supported_methods[0], door.handle)

    session = start_new_world(_without_duties(WorldPackageCatalog(PACKAGES).package("rain-harbor")),
                              trust=HmacPersistenceTrust(b"free-text-choice-key" * 4),
                              input_understanding_provider=FreeText())
    try:
        binding = session.runtime.context.player_session
        first = session.player_tasks.submit_input(PlayerInputRequest(
            "free-text-question", binding.session_id, "rain-harbor", "Open that.",
        ))
        assert session.player_tasks.completion(first).result(timeout=5).outcome_status == "clarification_required"
        answer = session.player_tasks.submit_input(PlayerInputRequest(
            "free-text-answer", binding.session_id, "rain-harbor", "The door I can see.",
            clarification_id="free-text-question",
        ))
        assert session.player_tasks.completion(answer).result(timeout=5).outcome_status == "resolved"
        door = next(reference for candidate, reference in session.player_service._request_candidates()
                    if candidate.kind == "door")
        assert session.runtime.context.world_state.environment[door].is_open
    finally:
        session.close()


def test_late_reply_cannot_answer_a_newer_clarification():
    class TwoQuestions(CandidateInteractionInterpreter):
        def understand_candidates(self, request, *, candidates):
            selected = candidates[0] if request.text == "first question" else candidates[-1]
            return PlayerInputAssessment(
                InputUnderstandingStatus.CLARIFICATION_REQUIRED,
                "operate the selected object", "pending", None,
                ("target",), "Which object?", "choice", (selected.handle,),
            )

        def resolve_clarification(self, request, *, original, prior, candidates):
            if request.text == "second question":
                return PlayerInputAssessment(InputUnderstandingStatus.INDEPENDENT_REQUEST)
            selected = next(item for item in candidates if item.handle == prior.option_handles[0])
            return PlayerInputAssessment(InputUnderstandingStatus.ACTION, prior.intent,
                                         selected.supported_methods[0], selected.handle)

    session = start_new_world(WorldPackageCatalog(PACKAGES).package("rain-harbor"),
                              trust=HmacPersistenceTrust(b"two-questions-key" * 4),
                              input_understanding_provider=TwoQuestions())
    try:
        binding = session.runtime.context.player_session
        for request_id, text, clarification_id in (
            ("question-a", "first question", None),
            ("question-b", "second question", "question-a"),
        ):
            handle = session.player_tasks.submit_input(PlayerInputRequest(
                request_id, binding.session_id, "rain-harbor", text,
                clarification_id=clarification_id,
            ))
            assert session.player_tasks.completion(handle).result(timeout=5).outcome_status == "clarification_required"
        before_events = session.runtime.context.event_history.get_events()
        before_state = dict(session.runtime.context.world_state.environment)
        stale = session.player_tasks.submit_input(PlayerInputRequest(
            "late-a", binding.session_id, "rain-harbor", "1", clarification_id="question-a",
        ))
        assert session.player_tasks.completion(stale).result(timeout=5).outcome_status == "clarification_expired"
        missing = session.player_tasks.submit_input(PlayerInputRequest(
            "missing-id", binding.session_id, "rain-harbor", "1",
        ))
        assert session.player_tasks.completion(missing).result(timeout=5).outcome_status == "clarification_expired"
        assert session.runtime.context.event_history.get_events() == before_events
        assert session.runtime.context.world_state.environment == before_state
        current = session.player_tasks.submit_input(PlayerInputRequest(
            "answer-b", binding.session_id, "rain-harbor", "1", clarification_id="question-b",
        ))
        assert session.player_tasks.completion(current).result(timeout=5).outcome_status == "resolved"
        assert len(session.runtime.context.event_history.get_events()) == len(before_events) + 1
    finally:
        session.close()


def test_clarification_expires_after_formal_target_state_change():
    session = start_new_world(WorldPackageCatalog(PACKAGES).package("rain-harbor"),
                              trust=HmacPersistenceTrust(b"changed-choice-key" * 4),
                              input_understanding_provider=CandidateInteractionInterpreter(clarify=True))
    try:
        service = session.player_service
        binding = session.runtime.context.player_session
        candidate, target = service._request_candidates()[0]
        first = session.player_tasks.submit_input(PlayerInputRequest(
            "changed-choice", binding.session_id, "rain-harbor", "Operate this object.",
        ))
        assert session.player_tasks.completion(first).result(timeout=5).outcome_status == "clarification_required"
        with session.runtime.write_fence.operation():
            service.submit(PlayerActionRequest("independent-operation", binding.session_id,
                "rain-harbor", "operate", candidate.supported_methods[0], target))
        assert session.runtime.context.world_state.environment[target].is_open
        before = session.runtime.context.event_history.get_events()
        second = session.player_tasks.submit_input(PlayerInputRequest(
            "changed-answer", binding.session_id, "rain-harbor", "1",
            clarification_id="changed-choice",
        ))
        assert session.player_tasks.completion(second).result(timeout=5).outcome_status == "clarification_expired"
        assert session.runtime.context.event_history.get_events() == before
    finally:
        session.close()


@pytest.mark.parametrize("replacement", (False, True))
def test_clarification_rejects_removed_or_same_description_different_identity(replacement):
    from cognitive_world.event.factory import SystemEventFactory
    from cognitive_world.event.handler import EventHandler
    from cognitive_world.core.update import WorldUpdate

    session = start_new_world(WorldPackageCatalog(PACKAGES).package("rain-harbor"),
                              trust=HmacPersistenceTrust(b"identity-choice-key" * 4),
                              input_understanding_provider=CandidateInteractionInterpreter(clarify=True))
    try:
        service = session.player_service
        context = session.runtime.context
        binding = context.player_session
        candidate, target = service._request_candidates()[0]
        first = session.player_tasks.submit_input(PlayerInputRequest(
            "identity-choice", binding.session_id, "rain-harbor", "Operate this object.",
        ))
        assert session.player_tasks.completion(first).result(timeout=5).outcome_status == "clarification_required"
        # Trusted test host changes the collection through EventProcessor, not
        # by mutating WorldState. The replacement has exactly the old state.
        environment = dict(context.world_state.environment)
        old_value = environment.pop(target)
        new_target = target + "-replacement"
        if replacement:
            environment[new_target] = old_value

        class ReplaceEnvironment(EventHandler):
            def handle(self, event):
                return WorldUpdate("environment", "set", environment)

        session.runtime.event_processor.register_handler("test_environment_replaced", ReplaceEnvironment())
        session.runtime.event_processor.dispatch_with_evidence(SystemEventFactory().create(
            event_id="replace-original-target", event_type="test_environment_replaced", timestamp="0",
        ))
        if replacement:
            session.runtime.event_processor.dispatch_with_evidence(SystemEventFactory().create(
                event_id="observe-replacement", event_type="environment_state_observed", timestamp="0",
                simulation_tick=context.clock.current_time, changes=[{"environment_id": new_target}],
            ))
            assert any(item.description == candidate.description and ref != target
                       for item, ref in service._request_candidates())
        before_events = context.event_history.get_events()
        before_state = dict(context.world_state.environment)
        second = session.player_tasks.submit_input(PlayerInputRequest(
            "identity-answer", binding.session_id, "rain-harbor", "1",
            clarification_id="identity-choice",
        ))
        assert session.player_tasks.completion(second).result(timeout=5).outcome_status == "clarification_expired"
        assert context.event_history.get_events() == before_events
        assert context.world_state.environment == before_state
    finally:
        session.close()


def test_clarification_rechecks_context_at_final_dispatch_boundary(monkeypatch):
    session = start_new_world(WorldPackageCatalog(PACKAGES).package("rain-harbor"),
                              trust=HmacPersistenceTrust(b"final-check-key" * 4),
                              input_understanding_provider=CandidateInteractionInterpreter(clarify=True))
    try:
        service = session.player_service
        context = session.runtime.context
        binding = context.player_session
        pairs = service._request_candidates()
        target = pairs[0][1]
        passage = next(ref for candidate, ref in pairs if candidate.kind == "passage")
        first = session.player_tasks.submit_input(PlayerInputRequest(
            "final-choice", binding.session_id, "rain-harbor", "Operate this object.",
        ))
        assert session.player_tasks.completion(first).result(timeout=5).outcome_status == "clarification_required"
        execute = service.resolution_flow.execute_with_result
        moved = False

        def change_location_after_resolution(*args, **kwargs):
            nonlocal moved
            result = execute(*args, **kwargs)
            if not moved:
                moved = True
                service.submit(PlayerActionRequest("interleaved-travel", binding.session_id,
                    "rain-harbor", "travel", "walk through the passage", passage))
            return result

        monkeypatch.setattr(service.resolution_flow, "execute_with_result", change_location_after_resolution)
        before = len(context.event_history.get_events())
        second = session.player_tasks.submit_input(PlayerInputRequest(
            "final-answer", binding.session_id, "rain-harbor", "1",
            clarification_id="final-choice",
        ))
        assert session.player_tasks.completion(second).result(timeout=5).outcome_status == "clarification_expired"
        assert len(context.event_history.get_events()) == before + 1  # travel only
        assert not context.world_state.environment[target].is_open
    finally:
        session.close()


@pytest.mark.parametrize("world_id", ("clockwork-library", "rain-harbor"))
def test_ollama_readonly_null_method_uses_current_authorized_observations(monkeypatch, world_id):
    from copy import deepcopy
    from cognitive_world.player.input_understanding import OllamaPlayerInputUnderstandingProvider

    calls = []

    def transport(url, body, **kwargs):
        calls.append(json.loads(body))
        response = {"status": "observe", "intent": "inspect current surroundings",
                    "method": None, "target_ref": None}
        return json.dumps({"choices": [{"message": {"content": json.dumps(response)}}]}).encode()

    monkeypatch.setattr("cognitive_world.player.input_understanding._post_loopback_json", transport)
    session = start_new_world(
        WorldPackageCatalog(PACKAGES).package(world_id),
        trust=HmacPersistenceTrust(b"readonly-wire-test-key" * 4),
        input_understanding_provider=OllamaPlayerInputUnderstandingProvider(
            "http://127.0.0.1:11434/v1", "test-model"),
    )
    try:
        context = session.runtime.context
        binding = context.player_session
        before_events = context.event_history.get_events()
        def world_snapshot():
            return deepcopy(tuple(dict(getattr(context.world_state, name)) for name in (
                "entities", "locations", "relationships", "facts", "environment")))

        before_world = world_snapshot()
        visible = session.player_service._current_visible_environment()
        assert visible
        request = PlayerInputRequest("readonly-null-method", binding.session_id, world_id,
                                     "inspect the surroundings")
        handle = session.player_tasks.submit_input(request)
        result = session.player_tasks.completion(handle).result(timeout=5)
        assert result.outcome_status == "observed"
        delivered = session.output.observation_results_for(binding.player_id)
        assert len(delivered) == 1 and delivered[0].request_id == request.request_id
        messages = delivered[0].batch.messages
        assert messages
        assert {message.content for message in messages} == {
            session.player_service.presentation.composer._render(item) for item in visible
        }
        assert context.event_history.get_events() == before_events
        assert world_snapshot() == before_world
        assert session.player_tasks.submit_input(request) == handle
        assert len(calls) == 1
        assert len(session.output.observation_results_for(binding.player_id)) == 1
    finally:
        session.close()


class GroundedActionInterpreter:
    def understand(self, request, *, authorized_targets):
        assert authorized_targets
        return PlayerInputAssessment(
            InputUnderstandingStatus.ACTION,
            intent="open the observed door", method="push the closed door",
            target_ref=next(target for target in authorized_targets if "door" in target),
        )


class CandidateInteractionInterpreter:
    def __init__(self, *, clarify=False, observe=False):
        self.clarify, self.observe = clarify, observe
        self.calls = []

    def understand_candidates(self, request, *, candidates):
        self.calls.append((request.text, candidates))
        assert candidates and all(candidate.handle.startswith("candidate-") for candidate in candidates)
        assert all("instance:" not in candidate.description for candidate in candidates)
        if self.observe:
            return PlayerInputAssessment(InputUnderstandingStatus.OBSERVE,
                                         "inspect", "read current observation", None)
        if self.clarify:
            return PlayerInputAssessment(
                InputUnderstandingStatus.CLARIFICATION_REQUIRED,
                "operate the selected object", "operation pending target", None,
                ("target",), "请选择要操作的对象。", "choice",
                tuple(candidate.handle for candidate in candidates),
            )
        selected = next(candidate for candidate in candidates if candidate.kind == "door")
        return PlayerInputAssessment(InputUnderstandingStatus.ACTION,
                                     "open the observed object", selected.supported_methods[0],
                                     selected.handle)

    def resolve_clarification(self, request, *, original, prior, candidates):
        self.calls.append((request.text, candidates))
        if prior.answer_mode == "choice" and request.text.strip().isdecimal():
            index = int(request.text.strip()) - 1
            if 0 <= index < len(prior.option_handles):
                candidate = next(item for item in candidates
                                 if item.handle == prior.option_handles[index])
                if candidate.supported_methods:
                    return PlayerInputAssessment(
                        InputUnderstandingStatus.ACTION, prior.intent,
                        candidate.supported_methods[0], candidate.handle,
                    )
        if prior.answer_mode == "yes_no":
            if request.text.strip() in {"不是", "否", "no", "n"}:
                return PlayerInputAssessment(InputUnderstandingStatus.CANCELLED)
            if request.text.strip() in {"是", "yes", "y"}:
                candidate = next(item for item in candidates
                                 if item.handle == prior.resolved_target_handle)
                return PlayerInputAssessment(
                    InputUnderstandingStatus.ACTION, prior.intent,
                    candidate.supported_methods[0], candidate.handle,
                )
        return PlayerInputAssessment(InputUnderstandingStatus.INDEPENDENT_REQUEST)


@pytest.mark.parametrize("world_id", ("clockwork-library", "rain-harbor"))
def test_candidate_interaction_observation_and_choice_are_authorized_across_worlds(world_id):
    catalog = WorldPackageCatalog(PACKAGES)
    observer = CandidateInteractionInterpreter(observe=True)
    session = start_new_world(catalog.package(world_id),
                              trust=HmacPersistenceTrust(b"candidate-test-key" * 4),
                              input_understanding_provider=observer)
    try:
        binding = session.runtime.context.player_session
        before_events = session.runtime.context.event_history.get_events()
        before_state = dict(session.runtime.context.world_state.environment)
        request = PlayerInputRequest("inspect-one", binding.session_id, world_id, "查看周围")
        handle = session.player_tasks.submit_input(request)
        outcome = session.player_tasks.completion(handle).result(timeout=5)
        assert outcome.outcome_status == "observed"
        results = session.output.observation_results_for(binding.player_id)
        assert results and results[-1].request_id == request.request_id
        assert results[-1].batch.messages
        assert session.runtime.context.event_history.get_events() == before_events
        assert session.runtime.context.world_state.environment == before_state
        assert all(item.handle not in item.description for item in observer.calls[0][1])
    finally:
        session.close()


@pytest.mark.parametrize("world_id", ("clockwork-library", "rain-harbor"))
def test_choice_clarification_continues_original_action_once_across_worlds(world_id):
    catalog = WorldPackageCatalog(PACKAGES)
    interpreter = CandidateInteractionInterpreter(clarify=True)
    session = start_new_world(_without_duties(catalog.package(world_id)),
                              trust=HmacPersistenceTrust(b"choice-test-key" * 4),
                              input_understanding_provider=interpreter)
    try:
        binding = session.runtime.context.player_session
        history = session.runtime.context.event_history
        before = len(history.get_events())
        original = PlayerInputRequest("clarify-original", binding.session_id, world_id,
                                      "打开这个")
        first = session.player_tasks.submit_input(original)
        assert session.player_tasks.completion(first).result(timeout=5).outcome_status == "clarification_required"
        assert len(history.get_events()) == before
        answer = PlayerInputRequest("clarify-answer", binding.session_id, world_id, "1",
                                    clarification_id="clarify-original")
        second = session.player_tasks.submit_input(answer)
        outcome = session.player_tasks.completion(second).result(timeout=5)
        assert outcome.outcome_status == "resolved"
        assert len(history.get_events()) == before + 1
        assert history.get_events()[-1].has_trusted_source("resolution")
        assert session.player_tasks.submit_input(answer) == second
        assert len(history.get_events()) == before + 1
    finally:
        session.close()


@pytest.mark.parametrize("world_id", ("clockwork-library", "rain-harbor"))
def test_candidate_handle_maps_only_to_observed_target_before_formal_commit(world_id):
    catalog = WorldPackageCatalog(PACKAGES)
    session = start_new_world(_without_duties(catalog.package(world_id)),
                              trust=HmacPersistenceTrust(b"handle-test-key" * 4),
                              input_understanding_provider=CandidateInteractionInterpreter())
    try:
        binding = session.runtime.context.player_session
        before_events = session.runtime.context.event_history.get_events()
        before = len(before_events)
        before_environment = dict(session.runtime.context.world_state.environment)
        handle = session.player_tasks.submit_input(PlayerInputRequest(
            "candidate-action", binding.session_id, world_id, "打开看到的对象",
        ))
        result = session.player_tasks.completion(handle).result(timeout=5)
        assert result.outcome_status == "resolved"
        events = session.runtime.context.event_history.get_events()
        assert len(events) == before + 1
        assert events[-1].has_trusted_source("resolution")
        changed = [key for key, value in session.runtime.context.world_state.environment.items()
                   if getattr(value, "is_open", False)
                   and not getattr(before_environment.get(key), "is_open", False)]
        assert len(changed) == 1
        assert session.output.messages_for(binding.player_id)
    finally:
        session.close()


@pytest.mark.parametrize("world_id", ("clockwork-library", "rain-harbor"))
def test_unoffered_candidate_method_fails_closed_without_false_physical_result(world_id):
    class UnsupportedMethod(CandidateInteractionInterpreter):
        def understand_candidates(self, request, *, candidates):
            candidate = next(item for item in candidates if item.kind == "door")
            return PlayerInputAssessment(
                InputUnderstandingStatus.ACTION, "open", "open it differently",
                candidate.handle,
            )

    catalog = WorldPackageCatalog(PACKAGES)
    session = start_new_world(
        catalog.package(world_id), trust=HmacPersistenceTrust(b"unsupported-method-key" * 2),
        input_understanding_provider=UnsupportedMethod(),
    )
    try:
        binding = session.runtime.context.player_session
        before_events = session.runtime.context.event_history.get_events()
        before_environment = dict(session.runtime.context.world_state.environment)
        handle = session.player_tasks.submit_input(PlayerInputRequest(
            "unsupported-candidate-method", binding.session_id, world_id, "打开观察到的对象",
        ))
        outcome = session.player_tasks.completion(handle).result(timeout=5)
        assert outcome.outcome_status == "reasoning_unavailable"
        assert session.runtime.context.event_history.get_events() == before_events
        assert session.runtime.context.world_state.environment == before_environment
    finally:
        session.close()


def test_bare_model_method_reproduces_resolution_method_rule_gap_without_event():
    catalog = WorldPackageCatalog(PACKAGES)
    session = start_new_world(
        catalog.package("clockwork-library"),
        trust=HmacPersistenceTrust(b"method-gap-repro-key" * 3),
    )
    engine = session.player_service.resolution_flow.resolution_engine
    installed = engine.assessment_policy
    trace = {}

    class CapturePolicy:
        def supported_attempt_methods(self, kind):
            return installed.supported_attempt_methods(kind)

        def assess(self, attempt, context):
            result = installed.assess(attempt, context)
            trace.update(status=result.status.value, explanation=result.explanation,
                         missing_evidence=result.missing_evidence)
            return result

    engine.assessment_policy = CapturePolicy()
    try:
        binding = session.runtime.context.player_session
        door_ref = next(reference for reference in session.player_service.available_targets()
                        if "reading-door" in reference)
        before = session.runtime.context.event_history.get_events()
        outcome = session.player_service.submit(PlayerActionRequest(
            "bare-method-repro", binding.session_id, "clockwork-library",
            "open the door", "open", door_ref,
        ))
        assert outcome.status == "unresolved"
        assert trace == {
            "status": "insufficient_information",
            "explanation": "method is not covered by an installed causal rule",
            "missing_evidence": ("method_rule",),
        }
        assert session.runtime.context.event_history.get_events() == before
        assert not any(getattr(value, "is_open", False)
                       for value in session.runtime.context.world_state.environment.values())
    finally:
        session.close()


def test_expired_clarification_cannot_resume_a_world_action(monkeypatch):
    catalog = WorldPackageCatalog(PACKAGES)
    clock = [0.0]
    monkeypatch.setattr("cognitive_world.player.service.monotonic", lambda: clock[0])
    session = start_new_world(catalog.package("rain-harbor"),
                              trust=HmacPersistenceTrust(b"expiry-test-key" * 4),
                              input_understanding_provider=CandidateInteractionInterpreter(clarify=True))
    try:
        binding = session.runtime.context.player_session
        before = len(session.runtime.context.event_history.get_events())
        first = session.player_tasks.submit_input(PlayerInputRequest(
            "expired-original", binding.session_id, "rain-harbor", "打开这个",
        ))
        assert session.player_tasks.completion(first).result(timeout=5).outcome_status == "clarification_required"
        clock[0] = 121.0
        second = session.player_tasks.submit_input(PlayerInputRequest(
            "expired-answer", binding.session_id, "rain-harbor", "1",
            clarification_id="expired-original",
        ))
        assert session.player_tasks.completion(second).result(timeout=5).outcome_status == "clarification_expired"
        assert len(session.runtime.context.event_history.get_events()) == before
    finally:
        session.close()


@pytest.mark.parametrize("invalidator", ("generation", "session", "cancel"))
def test_pending_clarification_is_not_reused_after_runtime_or_user_invalidation(invalidator):
    catalog = WorldPackageCatalog(PACKAGES)
    session = start_new_world(catalog.package("rain-harbor"),
                              trust=HmacPersistenceTrust(b"stale-choice-key" * 4),
                              input_understanding_provider=CandidateInteractionInterpreter(clarify=True))
    try:
        binding = session.runtime.context.player_session
        history = session.runtime.context.event_history
        before = len(history.get_events())
        first = session.player_tasks.submit_input(PlayerInputRequest(
            "pending-original", binding.session_id, "rain-harbor", "打开这个",
        ))
        assert session.player_tasks.completion(first).result(timeout=5).outcome_status == "clarification_required"
        if invalidator == "generation":
            session.runtime.freeze_writes()
            session.runtime.unfreeze_writes()
        elif invalidator == "session":
            from dataclasses import replace
            binding = replace(binding, session_id="replacement-player-session")
            session.runtime.context.player_session = binding
        else:
            assert session.player_service.cancel_pending_clarification(
                "pending-original", session_id=binding.session_id,
            )
            assert not session.player_service.cancel_pending_clarification(
                "pending-original", session_id=binding.session_id,
            )
        second = session.player_tasks.submit_input(PlayerInputRequest(
            "pending-answer", binding.session_id, "rain-harbor", "1",
            clarification_id="pending-original",
        ))
        outcome = session.player_tasks.completion(second).result(timeout=5)
        assert outcome.outcome_status != "resolved"
        assert len(history.get_events()) == before
    finally:
        session.close()


def test_explicit_new_request_replaces_pending_clarification_without_reusing_its_intent():
    class SwitchInterpreter(CandidateInteractionInterpreter):
        def understand_candidates(self, request, *, candidates):
            if request.request_id == "new-independent":
                return PlayerInputAssessment(InputUnderstandingStatus.OBSERVE,
                                             "inspect surroundings", "read current facts", None)
            return super().understand_candidates(request, candidates=candidates)

    catalog = WorldPackageCatalog(PACKAGES)
    session = start_new_world(catalog.package("rain-harbor"),
                              trust=HmacPersistenceTrust(b"new-request-key" * 4),
                              input_understanding_provider=SwitchInterpreter(clarify=True))
    try:
        binding = session.runtime.context.player_session
        history = session.runtime.context.event_history
        before = len(history.get_events())
        first = session.player_tasks.submit_input(PlayerInputRequest(
            "old-original", binding.session_id, "rain-harbor", "打开这个",
        ))
        assert session.player_tasks.completion(first).result(timeout=5).outcome_status == "clarification_required"
        second = session.player_tasks.submit_input(PlayerInputRequest(
            "new-independent", binding.session_id, "rain-harbor", "查看周围",
            new_request=True,
        ))
        assert session.player_tasks.completion(second).result(timeout=5).outcome_status == "observed"
        assert session.player_service._pending_clarification is None
        assert len(history.get_events()) == before
    finally:
        session.close()


@pytest.mark.parametrize("answer, expected_delta", (("是", 1), ("不是", 0)))
def test_yes_no_answer_is_only_interpreted_for_an_explicit_yes_no_clarification(answer, expected_delta):
    class ConfirmationInterpreter(CandidateInteractionInterpreter):
        def understand_candidates(self, request, *, candidates):
            return PlayerInputAssessment(
                InputUnderstandingStatus.CLARIFICATION_REQUIRED,
                "open the observed object", "push the door", None,
                ("confirmation",), "确认要尝试这次行动吗？", "yes_no", (), candidates[0].handle,
            )

    catalog = WorldPackageCatalog(PACKAGES)
    session = start_new_world(_without_duties(catalog.package("rain-harbor")),
                              trust=HmacPersistenceTrust(b"confirm-test-key" * 4),
                              input_understanding_provider=ConfirmationInterpreter())
    try:
        binding = session.runtime.context.player_session
        history = session.runtime.context.event_history
        before = len(history.get_events())
        first = session.player_tasks.submit_input(PlayerInputRequest(
            "confirm-original", binding.session_id, "rain-harbor", "尝试操作看到的对象",
        ))
        assert session.player_tasks.completion(first).result(timeout=5).outcome_status == "clarification_required"
        second = session.player_tasks.submit_input(PlayerInputRequest(
            "confirm-answer", binding.session_id, "rain-harbor", answer,
            clarification_id="confirm-original",
        ))
        status = session.player_tasks.completion(second).result(timeout=5).outcome_status
        assert status == ("resolved" if expected_delta else "clarification_cancelled")
        assert len(history.get_events()) == before + expected_delta
    finally:
        session.close()


def test_unlisted_candidate_handle_does_not_enter_resolution():
    class UnknownHandle(CandidateInteractionInterpreter):
        def understand_candidates(self, request, *, candidates):
            return PlayerInputAssessment(InputUnderstandingStatus.ACTION,
                                         "open", "push", "unlisted-handle")

    catalog = WorldPackageCatalog(PACKAGES)
    session = start_new_world(catalog.package("rain-harbor"),
                              trust=HmacPersistenceTrust(b"unknown-test-key" * 4),
                              input_understanding_provider=UnknownHandle())
    try:
        binding = session.runtime.context.player_session
        before = len(session.runtime.context.event_history.get_events())
        handle = session.player_tasks.submit_input(PlayerInputRequest(
            "unknown-handle", binding.session_id, "rain-harbor", "打开未知目标",
        ))
        assert session.player_tasks.completion(handle).result(timeout=5).outcome_status == "reasoning_unavailable"
        assert len(session.runtime.context.event_history.get_events()) == before
    finally:
        session.close()


@pytest.mark.parametrize("world_id", ("clockwork-library", "rain-harbor"))
def test_desktop_read_only_observation_uses_thin_authorized_projection(world_id, tmp_path):
    gateway = DesktopProductGateway(
        PACKAGES, trust_supplier=lambda: HmacPersistenceTrust(b"desktop-observe-key" * 4),
        input_understanding_provider=CandidateInteractionInterpreter(observe=True),
        saves_root=tmp_path / "saves",
    )
    try:
        gateway.begin_world(world_id)
        assert _wait_for_entry(gateway).state == "ready"
        gateway.read_display()
        request_id = gateway.submit_input("查看周围")
        deadline = monotonic() + 5
        while gateway.input_status(request_id).execution.value in {"accepted", "running"} and monotonic() < deadline:
            sleep(0.01)
        assert gateway.input_status(request_id).outcome_status == "observed"
        entries = gateway.read_display()
        assert entries and all(entry.kind == "observation" for entry in entries)
        assert all("instance:" not in entry.text and "mechanism:" not in entry.text
                   for entry in entries)
        assert gateway.read_display() == ()
    finally:
        gateway.close()


def test_desktop_gateway_continues_the_issued_clarification(tmp_path):
    gateway = DesktopProductGateway(
        PACKAGES, trust_supplier=lambda: HmacPersistenceTrust(b"desktop-clarification-key" * 3),
        input_understanding_provider=CandidateInteractionInterpreter(clarify=True),
        saves_root=tmp_path / "saves",
    )
    try:
        gateway.begin_world("rain-harbor")
        assert _wait_for_entry(gateway).state == "ready"
        gateway.read_display()
        question_id = gateway.submit_input("Open this object.")
        deadline = monotonic() + 5
        while gateway.input_status(question_id).execution.value in {"accepted", "running"} and monotonic() < deadline:
            sleep(0.01)
        assert gateway.input_status(question_id).outcome_status == "clarification_required"
        assert any(entry.kind == "clarification" and entry.request_id == question_id
                   for entry in gateway.read_display())
        session = gateway._active
        target = session.player_service._request_candidates()[0][1]
        before_events = len(session.runtime.context.event_history.get_events())
        answer_id = gateway.submit_input("1", clarification_id=question_id)
        while gateway.input_status(answer_id).execution.value in {"accepted", "running"} and monotonic() < deadline:
            sleep(0.01)
        assert gateway.input_status(answer_id).outcome_status == "resolved"
        new_events = session.runtime.context.event_history.get_events()[before_events:]
        _assert_maintenance_pair(session, new_events)
        assert new_events[0].changes[1]["door_id"] == target
        assert not session.runtime.context.world_state.environment[target].is_open
    finally:
        gateway.close()


@pytest.mark.parametrize("world_id", ("clockwork-library", "rain-harbor"))
def test_passage_arrival_reaches_desktop_and_followup_uses_new_location(
    world_id, tmp_path, monkeypatch, caplog,
):
    monkeypatch.setenv("COGNITIVEWORLD_DESKTOP_INPUT_DIAGNOSTICS", "1")
    class TravelThenObserve:
        def understand_candidates(self, request, *, candidates):
            if request.text == "look after travel":
                return PlayerInputAssessment(InputUnderstandingStatus.OBSERVE,
                                             "inspect current surroundings")
            passage = next(item for item in candidates if item.kind == "passage")
            return PlayerInputAssessment(InputUnderstandingStatus.ACTION,
                                         "travel through observed passage",
                                         passage.supported_methods[0], passage.handle)

    gateway = DesktopProductGateway(
        PACKAGES, trust_supplier=lambda: HmacPersistenceTrust(b"arrival-display-key" * 4),
        input_understanding_provider=TravelThenObserve(), saves_root=tmp_path / "saves",
    )
    try:
        gateway.begin_world(world_id)
        assert _wait_for_entry(gateway).state == "ready"
        session = gateway._active
        context = session.runtime.context
        actor = context.player_session.controlled_agent_id
        original_location = context.world_state.locations[actor]
        original_targets = {reference for _, reference in session.player_service._request_candidates()}
        gateway.read_display()
        before_events = context.event_history.get_events()

        request_id = gateway.submit_input("travel through the passage")
        deadline = monotonic() + 5
        while (gateway.input_status(request_id).execution.value in {"accepted", "running"}
               and monotonic() < deadline):
            sleep(0.01)
        assert gateway.input_status(request_id).outcome_status == "resolved"
        arrival_location = context.world_state.locations[actor]
        assert arrival_location != original_location
        assert len(context.event_history.get_events()) == len(before_events) + 1
        event = context.event_history.get_events()[-1]
        assert event.has_trusted_source("resolution")
        observations = context.observation_store.get_by_observer(actor)
        assert any(item.source_event_id == event.id
                   and item.content.predicate == "actor_arrived"
                   and item.content.value == arrival_location for item in observations)
        entries = gateway.read_display()
        assert any(item.kind == "fact" and item.text == "你到达了新的地点。"
                   for item in entries)
        assert all(arrival_location not in item.text and actor not in item.text
                   for item in entries)
        diagnostic = [json.loads(item.getMessage().split("CW_INPUT_DIAGNOSTIC ", 1)[1])
                      for item in caplog.records
                      if "CW_INPUT_DIAGNOSTIC " in item.getMessage()
                      and f'"request_id": "{request_id}"' in item.getMessage()]
        processed = next(item for item in diagnostic if item["stage"] == "event_processing")
        presented = next(item for item in diagnostic if item["stage"] == "presentation")
        terminal = next(item for item in diagnostic if item["stage"] == "gateway_terminal")
        assert processed["effect_type"] == "actor_location_changed"
        assert processed["location_before"] == original_location
        assert processed["location_after"] == arrival_location
        assert processed["location_changed"] is True
        assert processed["event_processed"] is True
        assert processed["arrival_fact_emitted"] is True
        assert processed["arrival_observation_authorized"] is True
        assert presented["arrival_observation_used_by_presentation"] is True
        assert presented["confirmed_message_count"] == 1
        assert terminal["outcome_status"] == "resolved"
        assert not original_targets.intersection(
            reference for _, reference in session.player_service._request_candidates()
        )

        count_after_travel = len(context.event_history.get_events())
        followup_id = gateway.submit_input("look after travel")
        deadline = monotonic() + 5
        while (gateway.input_status(followup_id).execution.value in {"accepted", "running"}
               and monotonic() < deadline):
            sleep(0.01)
        assert gateway.input_status(followup_id).outcome_status == "observed"
        assert len(context.event_history.get_events()) == count_after_travel
        assert any(item.kind == "observation" and item.text == "你到达了新的地点。"
                   for item in gateway.read_display())
    finally:
        gateway.close()


@pytest.mark.parametrize("traversable,suppress_display", ((False, False), (True, True)))
def test_input_diagnostics_separate_location_arrival_observation_and_display(
    traversable, suppress_display, monkeypatch, caplog,
):
    from dataclasses import replace

    class Travel:
        def understand_candidates(self, request, *, candidates):
            passage = next(item for item in candidates if item.kind == "passage")
            return PlayerInputAssessment(InputUnderstandingStatus.ACTION, "traverse passage",
                                         passage.supported_methods[0], passage.handle)

    monkeypatch.setenv("COGNITIVEWORLD_DESKTOP_INPUT_DIAGNOSTICS", "1")
    package = WorldPackageCatalog(PACKAGES).package("rain-harbor")
    locations = list(package.proposal.locations)
    source = locations[0]
    locations[0] = replace(source, mechanisms=tuple(
        replace(item, operable=traversable) if item.kind == "passage" else item
        for item in source.mechanisms
    ))
    package = replace(package, proposal=replace(package.proposal, locations=tuple(locations)))
    session = start_new_world(package, trust=HmacPersistenceTrust(b"diagnostic-route-key" * 4),
                              input_understanding_provider=Travel())
    try:
        if suppress_display:
            monkeypatch.setattr(session.player_service.presentation.visibility_filter,
                                "filter", lambda *args: ())
        context = session.runtime.context
        binding = context.player_session
        actor = binding.controlled_agent_id
        before_location = context.world_state.locations[actor]
        before_events = len(context.event_history.get_events())
        task = session.player_tasks.submit_input(PlayerInputRequest(
            "diagnostic-route", binding.session_id, "rain-harbor", "travel",
        ))
        outcome = session.player_tasks.completion(task).result(timeout=5)
        after_location = context.world_state.locations[actor]
        records = [json.loads(item.getMessage().split("CW_INPUT_DIAGNOSTIC ", 1)[1])
                   for item in caplog.records
                   if "CW_INPUT_DIAGNOSTIC " in item.getMessage()
                   and '"request_id": "diagnostic-route"' in item.getMessage()]
        processed = next(item for item in records if item["stage"] == "event_processing")
        presented = next(item for item in records if item["stage"] == "presentation")
        assert len(context.event_history.get_events()) == before_events + 1
        assert processed["location_before"] == before_location
        assert processed["location_after"] == after_location
        assert processed["location_changed"] is traversable
        assert processed["arrival_fact_emitted"] is traversable
        assert processed["arrival_observation_authorized"] is traversable
        assert presented["arrival_observation_used_by_presentation"] is False
        assert presented["confirmed_message_count"] == 0
        assert outcome.outcome_status == (
            "executed_no_observable_change" if traversable else "failed"
        )
    finally:
        session.close()


def test_arrival_observes_only_destination_mechanisms_and_allows_followup_action():
    from dataclasses import replace
    from cognitive_world.content.models import LocationTemplate, MechanismTemplate

    class TravelThenOpen:
        def understand_candidates(self, request, *, candidates):
            kind = "passage" if request.text == "travel" else "door"
            selected = next(item for item in candidates if item.kind == kind)
            return PlayerInputAssessment(InputUnderstandingStatus.ACTION,
                                         request.text, selected.supported_methods[0], selected.handle)

    package = WorldPackageCatalog(PACKAGES).package("rain-harbor")
    locations = list(package.proposal.locations)
    locations[1] = replace(locations[1], mechanisms=(MechanismTemplate("arrival-door", "door"),))
    locations.append(LocationTemplate("hidden-room", "Unreachable room", (
        MechanismTemplate("hidden-door", "door"),
    )))
    scenario = package.proposal.scenarios[0]
    scenario = replace(scenario, locations=scenario.locations + (("hidden", "hidden-room"),))
    package = replace(package, proposal=replace(
        package.proposal, locations=tuple(locations), scenarios=(scenario,),
    ))
    session = start_new_world(package, trust=HmacPersistenceTrust(b"arrival-mechanism-key" * 4),
                              input_understanding_provider=TravelThenOpen())
    try:
        context = session.runtime.context
        binding = context.player_session
        actor = binding.controlled_agent_id
        before_location = context.world_state.locations[actor]
        before_events = context.event_history.get_events()
        assert all(candidate.kind != "door" or "arrival-door" not in reference
                   for candidate, reference in session.player_service._request_candidates())

        travel = session.player_tasks.submit_input(PlayerInputRequest(
            "travel-with-destination", binding.session_id, "rain-harbor", "travel",
        ))
        assert session.player_tasks.completion(travel).result(timeout=5).outcome_status == "resolved"
        destination = context.world_state.locations[actor]
        assert destination != before_location
        new_events = context.event_history.get_events()[len(before_events):]
        arrivals = [event for event in new_events if any(
            isinstance(change, dict) and change.get("effect_type") == "actor_location_changed"
            for change in event.changes)]
        assert len(arrivals) == 1 and arrivals[0].has_trusted_source("resolution")
        observations = context.observation_store.get_by_observer(actor)
        assert any(item.source_event_id == arrivals[0].id
                   and item.content.predicate == "actor_arrived"
                   and item.content.value == destination for item in observations)
        assert any(item.content.predicate == "door_open"
                   and "arrival-door" in (item.content.subject_ref or "")
                   and item.content.location_id == destination for item in observations)
        assert not any("hidden-door" in (item.content.subject_ref or "") for item in observations)
        assert any("arrival-door" in reference for _, reference in session.player_service._request_candidates())
        assert not any("hidden-door" in reference for _, reference in session.player_service._request_candidates())
        assert any(item.content == "你到达了新的地点。"
                   for item in session.output.messages_for(binding.player_id))

        event_count_after_travel = len(context.event_history.get_events())
        replay = session.player_service.retry_input_presentation(PlayerInputRequest(
            "travel-with-destination", binding.session_id, "rain-harbor", "travel",
        ))
        assert replay.status == "resolved"
        assert len(context.event_history.get_events()) == event_count_after_travel

        before_followup = len(context.event_history.get_events())
        followup = session.player_tasks.submit_input(PlayerInputRequest(
            "open-arrival-door", binding.session_id, "rain-harbor", "open door",
        ))
        assert session.player_tasks.completion(followup).result(timeout=5).outcome_status == "resolved"
        target = next(reference for _, reference in session.player_service._request_candidates()
                      if "arrival-door" in reference)
        assert context.world_state.environment[target].is_open
        assert len(context.event_history.get_events()) == before_followup + 1
    finally:
        session.close()


def test_read_only_observation_gateway_rejects_unissued_result():
    from cognitive_world.presentation.contracts import ReadOnlyObservationResult

    catalog = WorldPackageCatalog(PACKAGES)
    session = start_new_world(catalog.package("rain-harbor"),
                              trust=HmacPersistenceTrust(b"observation-receipt-key" * 4),
                              input_understanding_provider=CandidateInteractionInterpreter(observe=True))
    try:
        binding = session.runtime.context.player_session
        handle = session.player_tasks.submit_input(PlayerInputRequest(
            "issued-observation", binding.session_id, "rain-harbor", "查看周围",
        ))
        assert session.player_tasks.completion(handle).result(timeout=5).outcome_status == "observed"
        issued = session.output.observation_results_for(binding.player_id)[0]
        with pytest.raises(PermissionError, match="validated result"):
            session.output.send_observation_result(
                ReadOnlyObservationResult("forged-observation", issued.batch),
            )
        assert len(session.output.observation_results_for(binding.player_id)) == 1
    finally:
        session.close()


@pytest.mark.parametrize("world_id", ("clockwork-library", "rain-harbor"))
def test_distinct_packages_start_and_submit_through_real_async_event_chain(world_id):
    catalog = WorldPackageCatalog(PACKAGES)
    assert catalog.package(world_id).projection().characters == ()
    assert catalog.package(world_id).projection().locations == ()
    session = start_new_world(
        catalog.package(world_id), trust=HmacPersistenceTrust(b"host-test-key" * 4),
        input_understanding_provider=GroundedActionInterpreter(),
    )
    try:
        runtime = session.runtime
        initial_events = len(runtime.context.event_history.get_events())
        binding = runtime.context.player_session
        request = PlayerInputRequest(
            "player-raw-input", binding.session_id, world_id, "Please open the door.",
        )
        handle = session.player_tasks.submit_input(request)
        assert session.player_tasks.submit_input(request) == handle
        result = session.player_tasks.completion(handle).result(timeout=5)
        assert result.execution is PlayerTaskExecutionState.COMPLETED
        assert result.outcome_status == "resolved"
        events = runtime.context.event_history.get_events()
        if world_id == "rain-harbor":
            _assert_maintenance_pair(session, events[initial_events:])
        else:
            assert len(events) == initial_events + 1
        assert events[-1].has_trusted_source("resolution")
        assert session.output.messages_for(binding.player_id)
        assert session.player_tasks.completion(handle).result(timeout=5) == result
        assert len(runtime.context.event_history.get_events()) == len(events)
    finally:
        session.close()


def test_product_gateway_exposes_only_bounded_status_and_authorized_display(tmp_path):
    gateway = DesktopProductGateway(
        PACKAGES, trust_supplier=lambda: HmacPersistenceTrust(b"product-gateway-test-key" * 2),
        input_understanding_provider=GroundedActionInterpreter(),
        saves_root=tmp_path / "saves",
    )
    try:
        gateway.begin_world("rain-harbor")
        deadline = monotonic() + 5
        while gateway.entry_status().state == "starting" and monotonic() < deadline:
            sleep(0.01)
        assert gateway.entry_status().state == "ready"
        request_id = gateway.submit_input("Please open the observed door.")
        while gateway.input_status(request_id).execution.value in {"accepted", "running"} and monotonic() < deadline:
            sleep(0.01)
        status = gateway.input_status(request_id)
        assert status.execution is PlayerTaskExecutionState.COMPLETED
        assert status.outcome_status == "resolved"
        display = gateway.read_display()
        assert display and all(item.kind == "fact" for item in display)
        assert gateway.read_display() == ()
        assert all(type(item.text) is str for item in display)
    finally:
        gateway.close()


def _wait_for_entry(gateway):
    deadline = monotonic() + 5
    status = gateway.entry_status()
    while status.state == "starting" and monotonic() < deadline:
        sleep(0.01)
        status = gateway.entry_status()
    return status


def test_failed_world_entry_leaves_no_active_session_and_allows_retry(tmp_path):
    attempts = 0

    def trust_supplier():
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise PermissionError("test trust unavailable")
        return HmacPersistenceTrust(b"retry-test-key" * 4)

    gateway = DesktopProductGateway(PACKAGES, trust_supplier=trust_supplier, saves_root=tmp_path / "saves")
    try:
        gateway.begin_world("clockwork-library")
        assert _wait_for_entry(gateway).state == "failed"
        assert gateway.available_targets("clockwork-library") == ()
        gateway.begin_world("rain-harbor")
        assert _wait_for_entry(gateway).state == "ready"
    finally:
        gateway.close()


def test_partial_save_directory_listing_fails_without_writing_and_save_can_retry(tmp_path):
    world_id = "clockwork-library"
    world_saves = tmp_path / "saves" / world_id
    world_saves.mkdir(parents=True)
    marker = world_saves / "existing-resource"
    marker.write_bytes(b"preserve")
    calls = 0

    def trust_supplier():
        nonlocal calls
        calls += 1
        return HmacPersistenceTrust(b"partial-directory-test-key" * 4)

    gateway = DesktopProductGateway(PACKAGES, trust_supplier=trust_supplier,
                                    saves_root=tmp_path / "saves")
    try:
        with pytest.raises(FileNotFoundError, match="save catalog is unavailable"):
            gateway.list_saves(world_id)
        assert calls == 0
        assert tuple(world_saves.iterdir()) == (marker,)
        assert marker.read_bytes() == b"preserve"
        gateway.begin_world(world_id)
        assert _wait_for_entry(gateway).state == "ready"
        gateway.begin_save()
        deadline = monotonic() + 5
        while gateway.save_status().state == "saving" and monotonic() < deadline:
            sleep(0.01)
        assert gateway.save_status().state == "saved"
        assert len(gateway.list_saves(world_id)) == 1
        assert marker.read_bytes() == b"preserve"
    finally:
        gateway.close()


def test_save_permission_failure_preserves_active_world_and_retry_succeeds(tmp_path):
    world_id = "rain-harbor"
    gateway = DesktopProductGateway(
        PACKAGES,
        trust_supplier=lambda: HmacPersistenceTrust(b"permission-retry-test-key" * 4),
        saves_root=tmp_path / "saves",
    )
    try:
        gateway.begin_world(world_id)
        assert _wait_for_entry(gateway).state == "ready"
        active = gateway._active
        original = gateway._save_manager

        def denied(*args, **kwargs):
            raise PermissionError("controlled save directory denial")

        gateway._save_manager = denied
        gateway.begin_save()
        deadline = monotonic() + 5
        while gateway.save_status().state == "saving" and monotonic() < deadline:
            sleep(0.01)
        assert gateway.save_status().state == "failed"
        assert gateway.save_status().error_code == "PermissionError"
        assert gateway._active is active
        assert not active.runtime.write_fence.frozen
        gateway._save_manager = original
        gateway.begin_save()
        while gateway.save_status().state == "saving" and monotonic() < deadline:
            sleep(0.01)
        assert gateway.save_status().state == "saved"
        assert len(gateway.list_saves(world_id)) == 1
    finally:
        gateway.close()


def test_late_old_world_result_cannot_commit_after_world_switch(tmp_path):
    started, release, returned = Event(), Event(), Event()

    class DelayedInterpreter(GroundedActionInterpreter):
        def understand(self, request, *, authorized_targets):
            started.set()
            assert release.wait(5)
            result = super().understand(request, authorized_targets=authorized_targets)
            returned.set()
            return result

    gateway = DesktopProductGateway(
        PACKAGES, trust_supplier=lambda: HmacPersistenceTrust(b"switch-test-key" * 4),
        input_understanding_provider=DelayedInterpreter(),
        saves_root=tmp_path / "saves",
    )
    try:
        gateway.begin_world("clockwork-library")
        assert _wait_for_entry(gateway).state == "ready"
        old_session = gateway._active
        initial_count = len(old_session.runtime.context.event_history.get_events())
        gateway.submit_input("Open the observed door.")
        assert started.wait(5)
        gateway.leave_world()
        assert old_session.runtime.write_fence.frozen
        gateway.begin_world("rain-harbor")
        assert _wait_for_entry(gateway).state == "ready"
        new_session = gateway._active
        new_count = len(new_session.runtime.context.event_history.get_events())
        release.set()
        assert returned.wait(5)
        assert len(old_session.runtime.context.event_history.get_events()) == initial_count
        assert len(new_session.runtime.context.event_history.get_events()) == new_count
        assert new_session.runtime.write_fence.session_id != old_session.runtime.write_fence.session_id
    finally:
        release.set()
        gateway.close()


@pytest.mark.parametrize("world_id", ("clockwork-library", "rain-harbor"))
def test_fresh_world_checkpoint_is_signed_and_load_verified(world_id, tmp_path):
    trust = HmacPersistenceTrust(b"save-checkpoint-test-key" * 4)
    session = start_new_world(WorldPackageCatalog(PACKAGES).package(world_id), trust=trust)
    try:
        manager = SaveManager(tmp_path / world_id, trust=trust, codec=scenario_snapshot_codec())
        metadata = manager.create_manual_save(
            name="checkpoint", runtime=session.runtime, cognition=session.cognition,
            memory_store=session.memory_store, agent_contexts=session.agent_contexts,
        )
        verified = manager.load_verified(metadata.save_id, timeline_id=metadata.timeline_id)
        assert verified.metadata.save_id == metadata.save_id
        assert verified.bundle_manifest.timeline_id == session.runtime.context.event_history.timeline_id
    finally:
        session.close()


@pytest.mark.parametrize("world_id", ("clockwork-library", "rain-harbor"))
def test_saved_world_cold_resumes_original_history_and_continues_action(world_id, tmp_path):
    trust = HmacPersistenceTrust(b"cold-desktop-test-key" * 4)
    package = WorldPackageCatalog(PACKAGES).package(world_id)
    manager = SaveManager(tmp_path / world_id, trust=trust, codec=scenario_snapshot_codec())
    first = start_new_world(package, trust=trust,
                            input_understanding_provider=GroundedActionInterpreter())
    initial_ids = tuple(event.id for event in first.runtime.context.event_history.get_events())
    try:
        saved = manager.create_manual_save(
            runtime=first.runtime, cognition=first.cognition,
            memory_store=first.memory_store, agent_contexts=first.agent_contexts,
        )
    finally:
        first.close()
    reopened = SaveManager(manager.root, trust=trust, codec=scenario_snapshot_codec())
    resumed = resume_saved_world(
        package, manager=reopened, save_id=saved.save_id,
        timeline_id=saved.timeline_id, trust=trust,
        input_understanding_provider=GroundedActionInterpreter(),
    )
    try:
        assert resumed.runtime.context.event_history.timeline_id == saved.timeline_id
        restored_events = resumed.runtime.context.event_history.get_events()
        assert tuple(event.id for event in restored_events[:len(initial_ids)]) == initial_ids
        assert all(event.type == "environment_state_observed" for event in restored_events[len(initial_ids):])
        assert resumed.output.messages_for(resumed.runtime.context.player_session.player_id)
        assert resumed.runtime.write_fence.session_id != saved.runtime_session_id
        binding = resumed.runtime.context.player_session
        request = PlayerInputRequest("after-restart", binding.session_id, world_id,
                                     "Open the observed door.")
        handle = resumed.player_tasks.submit_input(request)
        result = resumed.player_tasks.completion(handle).result(timeout=5)
        assert result.execution is PlayerTaskExecutionState.COMPLETED
        new_events = resumed.runtime.context.event_history.get_events()[len(restored_events):]
        if world_id == "rain-harbor":
            _assert_maintenance_pair(resumed, new_events)
        else:
            assert len(new_events) == 1
    finally:
        resumed.close()


@pytest.mark.parametrize("world_id", ("clockwork-library", "rain-harbor"))
def test_desktop_gateway_lists_signed_save_after_reopen_and_restores(world_id, tmp_path):
    saves_root = tmp_path / "saves"
    def trust_supplier():
        return HmacPersistenceTrust(b"gateway-cold-test-key" * 4)

    first = DesktopProductGateway(
        PACKAGES, trust_supplier=trust_supplier,
        input_understanding_provider=GroundedActionInterpreter(),
        saves_root=saves_root,
    )
    try:
        first.begin_world(world_id)
        assert _wait_for_entry(first).state == "ready"
        first.begin_save()
        deadline = monotonic() + 5
        while first.save_status().state == "saving" and monotonic() < deadline:
            sleep(0.01)
        saved_status = first.save_status()
        assert saved_status.state == "saved"
        before_listing = {path.relative_to(saves_root): path.read_bytes()
                          for path in saves_root.rglob("*") if path.is_file()}
        slots = first.list_saves(world_id)
        assert {path.relative_to(saves_root): path.read_bytes()
                for path in saves_root.rglob("*") if path.is_file()} == before_listing
        assert len(slots) == 1 and slots[0].id == saved_status.save_id
        assert slots[0].name == "手动存档"
        assert slots[0].timeline_count == 1
        assert not hasattr(slots[0], "timeline_ids")
        first.leave_world()
    finally:
        first.close()

    reopened = DesktopProductGateway(
        PACKAGES, trust_supplier=trust_supplier,
        input_understanding_provider=GroundedActionInterpreter(),
        saves_root=saves_root,
    )
    try:
        reopened.begin_restore(world_id, saved_status.save_id)
        assert _wait_for_entry(reopened).state == "ready"
        assert reopened.read_display()
        request_id = reopened.submit_input("Open the observed door.")
        deadline = monotonic() + 5
        while reopened.input_status(request_id).execution.value in {"accepted", "running"} and monotonic() < deadline:
            sleep(0.01)
        assert reopened.input_status(request_id).execution is PlayerTaskExecutionState.COMPLETED
    finally:
        reopened.close()


def test_product_listing_rejects_tampered_candidate_without_changing_storage(tmp_path):
    world_id = "clockwork-library"
    saves_root = tmp_path / "saves"
    trust = HmacPersistenceTrust(b"listing-tamper-test-key" * 4)
    gateway = DesktopProductGateway(
        PACKAGES, trust_supplier=lambda: trust, saves_root=saves_root,
    )
    try:
        gateway.begin_world(world_id)
        assert _wait_for_entry(gateway).state == "ready"
        gateway.begin_save()
        deadline = monotonic() + 5
        while gateway.save_status().state == "saving" and monotonic() < deadline:
            sleep(0.01)
        assert gateway.save_status().state == "saved"
        manager = SaveManager(saves_root / world_id, trust=trust,
                              codec=scenario_snapshot_codec())
        saved = manager.list_saves()[0]
        verified = manager.load_verified(saved.save_id, timeline_id=saved.timeline_id)
        world_resource = "sha256:" + sha256_hex(verified.world_checkpoint)
        blob = saves_root / world_id / "resources" / f"{world_resource.removeprefix('sha256:')}.blob"
        blob.write_bytes(blob.read_bytes() + b"tampered")
        before_listing = {path.relative_to(saves_root): path.read_bytes()
                          for path in saves_root.rglob("*") if path.is_file()}
        with pytest.raises(PermissionError, match="digest mismatch"):
            gateway.list_saves(world_id)
        assert {path.relative_to(saves_root): path.read_bytes()
                for path in saves_root.rglob("*") if path.is_file()} == before_listing
        assert gateway._active is not None
    finally:
        gateway.close()


def test_cold_resume_rejects_tampered_resource_without_publishing(tmp_path):
    trust = HmacPersistenceTrust(b"tampered-product-key" * 4)
    package = WorldPackageCatalog(PACKAGES).package("clockwork-library")
    manager = SaveManager(tmp_path / "saves", trust=trust, codec=scenario_snapshot_codec())
    session = start_new_world(package, trust=trust)
    try:
        saved = manager.create_manual_save(runtime=session.runtime,
            cognition=session.cognition, memory_store=session.memory_store,
            agent_contexts=session.agent_contexts)
        active = session.runtime
        verified = manager.load_verified(saved.save_id, timeline_id=saved.timeline_id)
        world_ref = "sha256:" + sha256_hex(verified.world_checkpoint)
        assert world_ref in saved.resource_ids
        blob = manager._blob_path(world_ref)
        blob.write_bytes(blob.read_bytes() + b"tampered")
        with pytest.raises(PermissionError, match="digest mismatch"):
            manager.stage_cold_resume(saved.save_id, timeline_id=saved.timeline_id,
                assembler=object(), dependencies=object())
        assert session.runtime is active and not active.write_fence.frozen
    finally:
        session.close()


def test_scenario_checkpoint_rejects_unregistered_record_and_unsupported_version(tmp_path):
    trust = HmacPersistenceTrust(b"codec-rejection-key" * 4)
    codec = scenario_snapshot_codec()
    with pytest.raises(ValueError, match="unregistered persisted record"):
        codec.loads(b'{"$record":"unknown.module:Untrusted","fields":{}}')
    session = start_new_world(
        WorldPackageCatalog(PACKAGES).package("rain-harbor"), trust=trust,
    )
    try:
        checkpoint = session.runtime.context.world_state.export_persisted_snapshot(
            event_history=session.runtime.context.event_history,
            simulation_tick=session.runtime.context.clock.current_time,
            timeline_id=session.runtime.context.event_history.timeline_id,
            trust=trust, codec=codec,
        )
        envelope = json.loads(checkpoint.decode("utf-8"))
        envelope["version"] = 999
        with pytest.raises(ValueError, match="unsupported WorldState checkpoint version"):
            WorldState.restore_persisted_snapshot(
                json.dumps(envelope).encode("utf-8"), trust=trust, codec=codec,
            )
    finally:
        session.close()


def test_cold_resume_refuses_wrong_trust_and_other_world_save(tmp_path):
    package = WorldPackageCatalog(PACKAGES).package("clockwork-library")
    good = HmacPersistenceTrust(b"trusted-product-key" * 4)
    manager = SaveManager(tmp_path / package.world_id, trust=good,
                          codec=scenario_snapshot_codec())
    session = start_new_world(package, trust=good)
    try:
        saved = manager.create_manual_save(runtime=session.runtime,
            cognition=session.cognition, memory_store=session.memory_store,
            agent_contexts=session.agent_contexts)
    finally:
        session.close()
    wrong = HmacPersistenceTrust(b"different-product-key" * 4)
    with pytest.raises(PermissionError, match="catalog signature"):
        SaveManager(manager.root, trust=wrong, codec=scenario_snapshot_codec())
    other = SaveManager(tmp_path / "rain-harbor", trust=good,
                        codec=scenario_snapshot_codec())
    with pytest.raises(KeyError):
        other.load_verified(saved.save_id, timeline_id=saved.timeline_id)


def test_pending_old_input_cannot_commit_after_cold_resume(tmp_path):
    started, release, returned = Event(), Event(), Event()

    class DelayedInterpreter(GroundedActionInterpreter):
        def understand(self, request, *, authorized_targets):
            started.set()
            assert release.wait(5)
            result = super().understand(request, authorized_targets=authorized_targets)
            returned.set()
            return result

    def trust_supplier():
        return HmacPersistenceTrust(b"old-task-cold-resume-key" * 4)

    root = tmp_path / "saves"
    gateway = DesktopProductGateway(
        PACKAGES, trust_supplier=trust_supplier,
        input_understanding_provider=DelayedInterpreter(), saves_root=root,
    )
    try:
        gateway.begin_world("clockwork-library")
        assert _wait_for_entry(gateway).state == "ready"
        gateway.begin_save()
        deadline = monotonic() + 5
        while gateway.save_status().state == "saving" and monotonic() < deadline:
            sleep(0.01)
        assert gateway.save_status().state == "saved"
        save_id = gateway.save_status().save_id
        old_runtime = gateway._active.runtime
        old_ids = tuple(event.id for event in old_runtime.context.event_history.get_events())
        gateway.submit_input("Open the observed door.")
        assert started.wait(5)
        gateway.leave_world()
        assert old_runtime.write_fence.frozen
        gateway.begin_restore("clockwork-library", save_id)
        assert _wait_for_entry(gateway).state == "ready"
        new_runtime = gateway._active.runtime
        new_ids = tuple(event.id for event in new_runtime.context.event_history.get_events())
        release.set()
        assert returned.wait(5)
        assert tuple(event.id for event in old_runtime.context.event_history.get_events()) == old_ids
        assert tuple(event.id for event in new_runtime.context.event_history.get_events()) == new_ids
        assert new_runtime.write_fence.session_id != old_runtime.write_fence.session_id
    finally:
        release.set()
        gateway.close()


def test_failed_desktop_restore_does_not_publish_and_healthy_retry_succeeds(tmp_path):
    def trust_supplier():
        return HmacPersistenceTrust(b"restore-retry-test-key" * 4)

    root = tmp_path / "saves"
    creator = DesktopProductGateway(PACKAGES, trust_supplier=trust_supplier,
                                    saves_root=root)
    try:
        creator.begin_world("rain-harbor")
        assert _wait_for_entry(creator).state == "ready"
        creator.begin_save()
        deadline = monotonic() + 5
        while creator.save_status().state == "saving" and monotonic() < deadline:
            sleep(0.01)
        assert creator.save_status().state == "saved"
        save_id = creator.save_status().save_id
    finally:
        creator.close()

    manager = SaveManager(root / "rain-harbor", trust=trust_supplier(),
                          codec=scenario_snapshot_codec())
    slot = next(item for item in manager.list_saves() if item.save_id == save_id)
    verified = manager.load_verified(save_id, timeline_id=slot.timeline_id)
    resource = manager._blob_path("sha256:" + sha256_hex(verified.world_checkpoint))
    original = resource.read_bytes()
    resource.write_bytes(original + b"tampered")

    gateway = DesktopProductGateway(PACKAGES, trust_supplier=trust_supplier,
                                    saves_root=root)
    try:
        gateway.begin_restore("rain-harbor", save_id)
        assert _wait_for_entry(gateway).state == "failed"
        assert gateway._active is None
        assert gateway.available_targets("rain-harbor") == ()
        resource.write_bytes(original)
        gateway.begin_restore("rain-harbor", save_id)
        assert _wait_for_entry(gateway).state == "ready"
        assert gateway._active.runtime.context.event_history.timeline_id == slot.timeline_id
    finally:
        gateway.close()


@pytest.fixture
def p413_host(qtbot, tmp_path):
    from anchor_desktop.app import MainWindow

    host = DesktopProductGateway(
        PACKAGES, trust_supplier=lambda: HmacPersistenceTrust(b"delivery-test-key" * 4),
        input_understanding_provider=CandidateInteractionInterpreter(observe=True),
        saves_root=tmp_path / "saves",
    )
    window = MainWindow(host)
    qtbot.addWidget(window)
    try:
        host.begin_world("rain-harbor")
        host._entry.result(timeout=5)
        assert host.entry_status().state == "ready"
        yield host, window
    finally:
        host.close()


def _p413_stage(window):
    window.navigate("stage", {"world_id": "rain-harbor"})
    page = window.stack.currentWidget()
    page.opening.timer.stop()
    return page


def _p413_observe(host):
    request_id = host.submit_input("查看周围")
    session = host._active
    snapshot = session.player_tasks.completion(host._handles[request_id]).result(timeout=5)
    assert snapshot.outcome_status == "observed"
    return request_id


def test_p413_initial_filter_and_later_observation_are_distinct(p413_host):
    host, window = p413_host
    original = _p413_observe(host)
    page = _p413_stage(window)
    initial = page.delivery_evidence()
    skipped = initial.items[1:]
    assert {item.item.kind for item in skipped} == {"fact", "observation"}
    assert all(item.received and item.state == "SKIPPED_STARTUP" and not item.content_ready
               for item in skipped)
    assert {item.item.source.request_id for item in skipped if item.item.kind == "observation"} == {original}
    page.opening.finish()
    page.input_area.setPlainText("查看周围")
    page.submit_action()
    page._task_timer.stop()
    second = page._pending_request
    assert host._active.player_tasks.completion(host._handles[second]).result(timeout=5).outcome_status == "observed"
    page._poll_task()
    history = window.delivery_evidence()[0]
    assert history.items[1:len(initial.items)] == skipped
    delivered = history.items[len(initial.items):]
    assert len(delivered) > 1
    assert all(item.state == "DELIVERED_TO_PAGE" for item in delivered)
    assert all(item.item.source.request_id == second for item in delivered)
    assert [item.item.ordinal for item in delivered] == list(range(len(delivered)))
    assert len({item.component for item in delivered}) == len(delivered)
    assert delivered[0].item.source is delivered[1].item.source
    assert delivered[0].item.source.acceptance is not skipped[-1].item.source.acceptance
    assert history.reads[-1].before[3] == 1 and history.reads[-1].after[3] == 2
    assert host.read_display() == ()
    assert host.delivery_evidence().reads[-1].outcome == "EMPTY"


def test_p413_queued_observation_has_no_early_receipt(p413_host):
    host, window = p413_host
    page = _p413_stage(window)
    request_id = _p413_observe(host)
    assert page._append_display()
    queued = [r for r in page.delivery_evidence().items if r.item.kind == "observation"]
    assert queued and all(r.state == "QUEUED" and not r.content_ready for r in queued)
    page._reveal_initial()
    delivered = [r for r in page.delivery_evidence().items if r.item.kind == "observation"]
    assert all(r.state == "DELIVERED_TO_PAGE" and r.item.source.request_id == request_id
               for r in delivered)
    assert [r.item for r in delivered] == [r.item for r in queued]


def test_p413_zero_message_result_is_retained_without_a_page_item(p413_host):
    host, window = p413_host
    page = _p413_stage(window)
    before = page.delivery_evidence()
    result = host._active.player_service.presentation.publish_observation_result("empty", ())
    assert not result.batch.messages
    assert page._append_display() == ()
    after = page.delivery_evidence()
    assert after.items == before.items
    read = after.reads[-1]
    assert read.cursor_advanced and read.after[3] == read.before[3] + 1
    assert len(read.empty_results) == 1
    assert read.empty_results[0].request_id == "empty" and read.empty_results[0].count == 0
    assert page._append_display() == ()
    assert page.delivery_evidence().reads[-1].outcome == "EMPTY"


def test_p413_partial_page_failure_preserves_prefix_and_remainder(p413_host, monkeypatch):
    host, window = p413_host
    page = _p413_stage(window)
    page.opening.finish()
    first = _p413_observe(host)
    second = _p413_observe(host)
    count = len(page.delivery_evidence().items)
    original = page._static_history_line
    calls = []
    error = RuntimeError("second component failed")

    def insert(*args, **kwargs):
        calls.append(args[0])
        if len(calls) == 2:
            raise error
        return original(*args, **kwargs)

    monkeypatch.setattr(page, "_static_history_line", insert)
    with pytest.raises(RuntimeError) as caught:
        page._append_display()
    assert caught.value is error
    history = page.delivery_evidence()
    items = history.items[count:]
    assert len(items) >= 3 and len(calls) == 2
    assert items[0].item.source.request_id == first and items[-1].item.source.request_id == second
    assert items[0].state == "DELIVERED_TO_PAGE"
    assert items[1].state == "FAILED" and items[1].failure[0] is error
    assert items[1].failure[1] is not None
    assert all(item.state == "NOT_ENTERED" and not item.received for item in items[2:])
    assert history.reads[-1].cursor_advanced and len(history.reads[-1].items) == len(items)
    assert page._append_display() == ()
    assert page.delivery_evidence().items == history.items and len(calls) == 2


def test_p413_cursor_publication_failure_retains_exact_items(p413_host, monkeypatch):
    host, window = p413_host
    page = _p413_stage(window)
    before = page.delivery_evidence().items
    _p413_observe(host)
    error = RuntimeError("publish failed")
    original = host._publish_stage

    def publish(stage):
        if stage is host._operation_history[-1].stages.get("consume"):
            raise error
        return original(stage)

    with monkeypatch.context() as patch:
        patch.setattr(host, "_publish_stage", publish)
        with pytest.raises(RuntimeError) as caught:
            page._append_display()
    assert caught.value is error
    read = host.delivery_evidence().reads[-1]
    assert read.outcome == "UNKNOWN" and read.cursor_advanced and read.items
    assert read.failure[0] is error and read.failure[1] is not None
    assert read.page is page.delivery_evidence().page
    assert page.delivery_evidence().items == before
    assert page._append_display() == ()
    assert host.delivery_evidence().reads[-2] is read


def test_p413_empty_reads_and_direct_consume_never_fabricate_a_page(p413_host):
    host, _ = p413_host
    assert host.take_opening()
    assert host.read_display()
    reads = host.delivery_evidence().reads
    assert all(read.page is None and read.outcome == "CONSUMED" for read in reads)
    with host._operation("display", (host._active,), ("session",), ("consume",)):
        assert host.read_display() == ()
        assert host.delivery_evidence().reads[-1].outcome == "DENIED"
    assert host.read_display() == ()
    assert host.delivery_evidence().reads[-1].outcome == "EMPTY"
    host.leave_world()
    assert host.read_display() == ()
    history = host.delivery_evidence()
    assert history.reads[-1].outcome == "UNAVAILABLE"
    assert history.reads[:2] == reads and history.outputs[0][2]


def test_p413_source_drift_cannot_become_page_delivery(p413_host, monkeypatch):
    host, window = p413_host
    page = _p413_stage(window)
    page.opening.finish()
    _p413_observe(host)
    output = host._active.output
    actual = output._display_snapshot

    def snapshot(recipient):
        assert not host._lock.held_by_current_thread()
        channels = actual(recipient)
        host._active.runtime.write_fence.freeze_and_advance()
        return channels

    monkeypatch.setattr(output, "_display_snapshot", snapshot)
    page._append_display()
    items = [r for r in page.delivery_evidence().items if r.item.kind == "observation"]
    assert items and all(r.state == "STALE" and r.item.coverage == "STALE" for r in items)
    assert all(r.received and r.content_ready for r in items)


def test_p413_empty_observation_is_request_scoped(p413_host, monkeypatch):
    host, window = p413_host
    page = _p413_stage(window)
    session = host._active
    monkeypatch.setattr(session.player_service, "_current_visible_environment", lambda: ())
    monkeypatch.setattr(session.player_service, "_request_candidates", lambda: ())
    monkeypatch.setattr(session.player_service.input_understanding_provider, "understand_candidates",
                        lambda request, *, candidates: PlayerInputAssessment(
                            InputUnderstandingStatus.OBSERVE, "inspect", "read current observation", None))
    request_id = host.submit_input("查看周围")
    handle = host._handles[request_id]
    status = session.player_tasks.completion(handle).result(timeout=5)
    assert status.outcome_status == "observation_empty"
    assert host.input_status(request_id) == host.input_status(request_id) == status
    empty, = host.delivery_evidence().empty_observations
    assert (empty.session, empty.handle, empty.request_id) == (id(session), id(handle), request_id)
    assert page._append_display() == ()
    assert not any(item.item.kind == "observation" for item in page.delivery_evidence().items)


def test_p413_separate_clarification_and_narrative_in_initial_queue(p413_host):
    from cognitive_world.core.no_result import NoResultReason, _issue_no_result_state

    host, window = p413_host
    pipeline = host._active.player_service.presentation
    narrative = _issue_no_result_state("aside", NoResultReason.UNRESOLVED_ATTEMPT, "a" * 64)
    clarification = _issue_no_result_state("question", NoResultReason.CLARIFICATION_REQUIRED, "b" * 64)
    pipeline.publish_narrative_fallback(narrative, "还需要更多线索。")
    pipeline.publish_clarification(clarification, ("target",), "你指的是哪个对象？")
    page = _p413_stage(window)
    queued = page.delivery_evidence().items[-2:]
    assert [r.item.kind for r in queued] == ["narrative", "clarification"]
    assert [r.item.source.request_id for r in queued] == ["aside", "question"]
    assert all(r.state == "QUEUED" for r in queued)
    page.opening.skip_button.click()
    delivered = page.delivery_evidence().items[-2:]
    assert all(r.state == "DELIVERED_TO_PAGE" for r in delivered)
    assert [r.item for r in delivered] == [r.item for r in queued]
    assert delivered[0].component is not delivered[1].component


@pytest.mark.parametrize("partial", [False, True])
def test_p413_gateway_recording_failure_does_not_repeat_consumption(p413_host, monkeypatch, partial):
    host, window = p413_host
    page = _p413_stage(window)
    page.opening.finish()
    _p413_observe(host)
    original = host._publish_delivery_locked
    error = RuntimeError("history unavailable")

    def fail(read):
        if partial:
            original(read)
        raise error

    count = len(host.delivery_evidence().reads)
    monkeypatch.setattr(host, "_publish_delivery_locked", fail)
    assert page._append_display()
    evidence = host.delivery_evidence()
    assert len(evidence.reads) == count + 1
    read = evidence.reads[-1]
    assert read.cursor_advanced and read.recording_failure[0] is error
    assert evidence.coverage == read.outcome == "UNKNOWN"
    items = [r for r in page.delivery_evidence().items if r.item.kind == "observation"]
    assert items and all(r.received and r.content_ready and r.state == "UNKNOWN" for r in items)
    assert page._append_display() == ()


def test_p413_history_observation_detects_drift_without_consumption(p413_host, monkeypatch):
    host, _ = p413_host
    output = host._active.output
    original = output.delivery_evidence
    before = host._display_counts

    def observe():
        assert not host._lock.held_by_current_thread()
        snapshot = original()
        host._active.player_service.presentation.publish_observation_result("late", ())
        return snapshot

    with monkeypatch.context() as patch:
        patch.setattr(output, "delivery_evidence", observe)
        assert host.delivery_evidence().coverage == "STALE"
    history = host.delivery_evidence()
    assert history.coverage == "CURRENT" and history.outputs[0][2][-1].request_id == "late"
    assert host._display_counts == before and not history.reads


def test_p413_event_and_feedback_have_independent_page_receipts(p413_host):
    host, window = p413_host
    page = _p413_stage(window)
    page.opening.finish()
    session = host._active
    interpreter = session.player_service.input_understanding_provider
    interpreter.observe = False
    request_id = host.submit_input("打开门")
    status = session.player_tasks.completion(host._handles[request_id]).result(timeout=5)
    assert status.outcome_status == "resolved"
    event, response = session.runtime.context.event_history.get_events()[-2:]
    _assert_maintenance_pair(session, (event, response))
    pipeline = session.player_service.presentation
    feedback = pipeline.publish_action_feedback(event.id, request_id, has_visible_result=False)
    assert feedback is not None
    page._append_display()
    receipts = [r for r in page.delivery_evidence().items if r.state == "DELIVERED_TO_PAGE"]
    facts = [r for r in receipts if r.item.kind == "fact"]
    assert [r.item.source.event_ids for r in facts] == [(event.id,), (response.id,)]
    result, = [r for r in receipts if r.item.kind == "action_feedback"]
    assert result.item.source.request_id == request_id and result.item.source.event_ids == (event.id,)
    assert result.item.source.acceptance is not facts[0].item.source.acceptance
    assert result.component is not facts[0].component
    assert host.read_display() == ()


@pytest.mark.parametrize("partial", [False, True])
def test_p413_failed_zero_result_record_keeps_request_and_cursor(p413_host, monkeypatch, partial):
    host, window = p413_host
    page = _p413_stage(window)
    session = host._active
    output = session.output
    pipeline = session.player_service.presentation
    original = output._record_receipt
    failure = RuntimeError("empty observation receipt failed")
    calls = []

    def fail(*args):
        calls.append(args[1].request_id)
        if partial:
            original(*args)
        raise failure

    pipeline.publish_observation_result("before", ())
    with monkeypatch.context() as patch:
        patch.setattr(output, "_record_receipt", fail)
        result = pipeline.publish_observation_result("empty-record-failure", ())
    pipeline.publish_observation_result("after", ())
    assert not result.batch.messages and calls == ["empty-record-failure"]
    before = page.delivery_evidence().items
    assert page._append_display() == ()
    after = page.delivery_evidence()
    assert after.items == before
    read = after.reads[-1]
    assert read.cursor_advanced and (read.before[3], read.after[3]) == (0, 3)
    assert [empty.position for empty in read.empty_results] == [0, 1, 2]
    assert [empty.request_id for empty in read.empty_results] == ["before", result.request_id, "after"]
    assert [empty.coverage for empty in read.empty_results] == ["BOUND", "UNKNOWN", "BOUND"]
    failed = read.empty_results[1].source
    assert failed.output is read.binding.output and failed.session_id == result.batch.session_id
    assert failed.recipient_id == result.batch.recipient_id and failed.count == 0
    assert failed.outcome == "UNKNOWN" and failed.acceptance is None
    assert failed.failure[0] is failure and failed.failure[1] is not None
    assert host.delivery_evidence().coverage == "UNKNOWN"
    assert page._append_display() == ()
    assert not page.delivery_evidence().reads[-1].empty_results
    assert host.delivery_evidence().reads[-2] is read


def test_p413_old_task_generation_cannot_be_replaced_by_new_page_generation(p413_host):
    host, window = p413_host
    session = host._active
    fence = session.runtime.write_fence
    original = fence.restore_generation
    request_id = _p413_observe(host)
    handle = host._handles[request_id]
    task = session.player_tasks._record(handle)
    accepted = session.output.delivery_evidence()[0][-1]
    assert task.restore_generation == accepted.generation == original
    assert accepted.runtime_session_id == task.runtime_session_id == fence.session_id
    session.runtime.freeze_writes()
    session.runtime.unfreeze_writes()
    page = _p413_stage(window)
    history = page.delivery_evidence()
    items = [r for r in history.items if r.item.kind == "observation"]
    assert items and all(r.item.source is accepted for r in items)
    assert all(r.read.binding.generation == original + 1 for r in items)
    assert all(r.item.source.generation == original for r in items)
    assert all(r.received and r.item.coverage == r.state == "CONFLICT" for r in items)
    origin, = history.reads[-1].task_origins
    assert (origin.handle, origin.request_id, origin.generation) == (id(handle), request_id, original)
    assert page._append_display() == ()
    assert history.items == page.delivery_evidence().items


def test_p413_matching_send_does_not_reassign_original_generation(p413_host):
    host, _ = p413_host
    session = host._active
    request_id = _p413_observe(host)
    output = session.output
    recipient = session.runtime.context.player_session.player_id
    result, = output.observation_results_for(recipient)
    original = output.delivery_evidence()[0][-1]
    session.runtime.freeze_writes()
    session.runtime.unfreeze_writes()
    with session.runtime.write_fence.operation() as permit:
        assert permit.restore_generation != original.generation
        output.send_observation_result(result)
    matched = output.delivery_evidence()[0][-1]
    assert matched.outcome == "MATCHED" and matched.acceptance is original.acceptance
    assert matched.generation == original.generation and matched.request_id == request_id
    assert len(output.observation_results_for(recipient)) == 1
    assert host.read_display()
    read = host.delivery_evidence().reads[-1]
    items = [item for item in read.items if item.kind == "observation"]
    assert items and all(item.source is original and item.coverage == "CONFLICT" for item in items)
    assert host.read_display() == ()


def test_p413_no_output_observation_retains_task_generation_after_advance(p413_host, monkeypatch):
    host, _ = p413_host
    session = host._active
    service = session.player_service
    monkeypatch.setattr(service, "_current_visible_environment", lambda: ())
    monkeypatch.setattr(service, "_request_candidates", lambda: ())
    monkeypatch.setattr(service.input_understanding_provider, "understand_candidates",
                        lambda request, *, candidates: PlayerInputAssessment(
                            InputUnderstandingStatus.OBSERVE, "inspect", "read current observation", None))
    request_id = host.submit_input("查看周围")
    handle = host._handles[request_id]
    status = session.player_tasks.completion(handle).result(timeout=5)
    assert status.outcome_status == "observation_empty"
    original = session.runtime.write_fence.restore_generation
    session.runtime.freeze_writes()
    session.runtime.unfreeze_writes()
    assert host.input_status(request_id) == status
    empty, = host.delivery_evidence().empty_observations
    assert empty.origin.handle == id(handle) and empty.origin.request_id == request_id
    assert empty.origin.generation == original != session.runtime.write_fence.restore_generation
    assert not session.output.observation_results_for(session.runtime.context.player_session.player_id)


def test_p413_missing_task_origin_does_not_promote_current_generation(p413_host, monkeypatch):
    host, window = p413_host
    page = _p413_stage(window)
    page.opening.finish()
    request_id = _p413_observe(host)
    tasks = host._active.player_tasks
    reads = []

    def missing(handle):
        assert not host._lock.held_by_current_thread()
        reads.append(handle)
        raise KeyError("missing task origin")

    monkeypatch.setattr(tasks, "_record", missing)
    page._append_display()
    evidence = page.delivery_evidence()
    items = [r for r in evidence.items if r.item.kind == "observation"]
    assert reads == [host._handles[request_id]]
    assert items and all(r.state == "UNKNOWN" and r.content_ready for r in items)
    assert all(r.item.source.request_id == request_id for r in items)
    assert not evidence.reads[-1].task_origins
    assert page._append_display() == ()


@pytest.mark.parametrize("partial", [False, True], ids=["before-record", "partial-record"])
@pytest.mark.parametrize("empty", [True, False], ids=["empty", "messages"])
def test_p413_failed_receipt_cross_generation_match_keeps_storage_origin(
        p413_host, monkeypatch, partial, empty):
    host, window = p413_host
    session = host._active
    output = session.output
    fence = session.runtime.write_fence
    original_generation = fence.restore_generation
    original_record = output._record_receipt
    error = RuntimeError("first receipt failed")
    calls = []

    def fail(*args):
        calls.append(args[1].request_id)
        if partial:
            original_record(*args)
        raise error

    with monkeypatch.context() as patch:
        patch.setattr(output, "_record_receipt", fail)
        if empty:
            request_id = "empty-with-origin"
            with fence.operation():
                session.player_service.presentation.publish_observation_result(request_id, ())
        else:
            request_id = _p413_observe(host)
    assert calls == [request_id]
    stored, = output._observation_results
    assert stored.request_id == request_id and (not stored.batch.messages) == empty
    first, = output.delivery_evidence()[1]
    assert first.stored_ref() is stored and first.error is error
    assert first.runtime_session_id == fence.session_id and first.generation == original_generation

    session.runtime.freeze_writes()
    session.runtime.unfreeze_writes()
    recipient = session.runtime.context.player_session.player_id
    result, = output.observation_results_for(recipient)
    assert result is not stored
    with fence.operation() as permit:
        assert permit.restore_generation == original_generation + 1
        output.send_observation_result(result)
    assert len(output._observation_results) == 1 and output._observation_results[0] is stored
    receipts, failures = output.delivery_evidence()
    assert failures == (first,)
    matches = [receipt for receipt in receipts if receipt.request_id == request_id]
    assert len(matches) == (2 if partial else 1)
    assert all(receipt.generation == original_generation and receipt.outcome == "UNKNOWN"
               for receipt in matches)
    assert matches[-1].acceptance is None and matches[-1].runtime_session_id == fence.session_id

    page = _p413_stage(window)
    history = page.delivery_evidence()
    read = history.reads[-1]
    assert read.binding.generation == original_generation + 1
    assert (read.before[3], read.after[3]) == (0, 1)
    if empty:
        item, = read.empty_results
        assert item.request_id == request_id and item.position == 0 and item.coverage == "CONFLICT"
        assert item.source is first.empty_result and item.source.outcome == "UNKNOWN"
        assert item.source.generation == original_generation and item.source.acceptance is None
    else:
        origin, = read.task_origins
        assert origin.handle == id(host._handles[request_id]) and origin.generation == original_generation
        items = [item for item in history.items if item.item.kind == "observation"]
        assert len(items) == len(stored.batch.messages)
        assert all(item.item.source is None and item.item.coverage == item.state == "CONFLICT"
                   for item in items)
    affected = read.empty_results if empty else [r.item for r in history.items if r.item.kind == "observation"]
    assert all(item.storage_failure is first for item in affected)
    assert host.delivery_evidence().coverage == "UNKNOWN"
    assert page._append_display() == ()
    assert page.delivery_evidence().items == history.items
    assert len(output._observation_results) == 1


@pytest.mark.parametrize("empty", [True, False], ids=["empty", "messages"])
def test_p413_failed_receipt_without_original_permit_does_not_borrow_match_generation(
        p413_host, monkeypatch, empty):
    host, _ = p413_host
    session = host._active
    output = session.output
    service = session.player_service
    visible = () if empty else service._current_visible_environment()

    def fail(*args):
        raise RuntimeError("missing receipt")

    with monkeypatch.context() as patch:
        patch.setattr(output, "_record_receipt", fail)
        result = service.presentation.publish_observation_result("unverified-origin", visible)
    first, = output.delivery_evidence()[1]
    assert first.generation is None and first.runtime_session_id is None
    session.runtime.freeze_writes()
    session.runtime.unfreeze_writes()
    with session.runtime.write_fence.operation() as permit:
        assert permit.restore_generation > 0
        output.send_observation_result(result)
    matched = output.delivery_evidence()[0][-1]
    assert matched.outcome == "UNKNOWN" and matched.acceptance is None
    assert matched.generation is None and matched.runtime_session_id is None
    assert len(output._observation_results) == 1
    host.read_display()
    read = host.delivery_evidence().reads[-1]
    results = read.empty_results if empty else [item for item in read.items if item.kind == "observation"]
    assert results and all(item.coverage == "UNKNOWN" for item in results)
    assert host.read_display() == ()


def test_p413_failed_direct_result_uses_storage_generation_without_task(p413_host, monkeypatch):
    host, _ = p413_host
    session = host._active
    fence = session.runtime.write_fence
    service = session.player_service
    output = session.output
    original_id = "direct-observation"
    error = RuntimeError("receipt unavailable")

    def fail(*args):
        raise error

    with monkeypatch.context() as patch:
        patch.setattr(output, "_record_receipt", fail)
        with fence.operation() as permit:
            result = service.presentation.publish_observation_result(
                original_id, service._current_visible_environment(),
            )
    assert result.batch.messages and original_id not in host._handles
    original, = output.delivery_evidence()[1]
    assert original.generation == permit.restore_generation
    session.runtime.freeze_writes()
    session.runtime.unfreeze_writes()
    with fence.operation():
        output.send_observation_result(result)
    matched = output.delivery_evidence()[0][-1]
    assert matched.generation == original.generation and matched.outcome == "UNKNOWN"
    assert len(output._observation_results) == 1
    host.read_display()
    read = host.delivery_evidence().reads[-1]
    assert not read.task_origins and read.binding.generation != original.generation
    items = [item for item in read.items if item.kind == "observation"]
    assert len(items) == len(result.batch.messages)
    assert all(item.source is None and item.storage_failure is original
               and item.coverage == "CONFLICT" for item in items)
    assert host.read_display() == ()


def test_p414_before_admission(p413_host, monkeypatch):
    host, _ = p413_host
    tasks = host._active.player_tasks
    monkeypatch.setattr(host._warmup, "start", lambda *_: pytest.fail("unexpected warmup"))
    host.close()
    from anchor_desktop.engine import FeatureUnavailable
    with pytest.raises(FeatureUnavailable, match="尚未进入运行中的世界"):
        host.submit_input("look")
    assert not tasks._by_request and not host.input_evidence()


@pytest.mark.parametrize("after_map", [False, True])
def test_p414_gateway_publication(p413_host, monkeypatch, after_map):
    host, _ = p413_host
    tasks = host._active.player_tasks
    failure = RuntimeError("publish")
    original = host._publish_stage
    submits = []
    submit = tasks._executor.submit

    def count(*args):
        submits.append(args)
        return submit(*args)

    def stage(value):
        if value is host._operation_history[-1].stages["submit"]:
            raise failure
        original(value)

    class Reject(dict):
        def __setitem__(self, key, value):
            raise failure

    monkeypatch.setattr(tasks._executor, "submit", count)
    if after_map:
        monkeypatch.setattr(host, "_publish_stage", stage)
    else:
        monkeypatch.setattr(host, "_handles", Reject())
    with pytest.raises(RuntimeError) as caught:
        host.submit_input("查看周围")
    record, = tasks._by_request.values()
    record.work.result(timeout=5)
    row, = host.input_evidence()
    assert caught.value is failure and row.publication_failure == id(failure)
    assert row.handle_returned and row.mapped is after_map
    assert row.task.handle == id(record.handle) and row.task.request == id(record.request)
    assert row.request_id == record.request.request_id and len(submits) == 1


def test_p414_empty(p413_host, monkeypatch):
    host, _ = p413_host
    service = host._active.player_service
    monkeypatch.setattr(service, "_current_visible_environment", lambda: ())
    monkeypatch.setattr(service, "_request_candidates", lambda: ())
    monkeypatch.setattr(service.input_understanding_provider, "understand_candidates",
                        lambda request, *, candidates: PlayerInputAssessment(
                            InputUnderstandingStatus.OBSERVE, "inspect", "read current observation", None))
    key = host.submit_input("查看周围")
    host._active.player_tasks.completion(host._handles[key]).result(timeout=5)
    row, = host.input_evidence()
    assert row.task.outcome == "observation_empty" and not row.receipts
    assert any(f.state == "EMPTY" for f in row.task.facts)
    assert host.delivery_evidence().empty_observations == ()
    assert row.empty_observation is None
    host.input_status(key)
    observed, = host.input_evidence()
    assert observed.empty_observation.handle == row.task.handle
    assert observed.empty_observation.origin.generation == row.task.generation


@pytest.mark.parametrize("site", ["before", "receipt"])
def test_p414_observe_failure(p413_host, monkeypatch, site):
    host, _ = p413_host
    session = host._active
    output = session.output
    failure = RuntimeError("observation")
    calls = []

    def fail(*args):
        calls.append(args)
        raise failure

    if site == "before":
        monkeypatch.setattr(session.player_service.presentation, "publish_observation_result", fail)
    else:
        monkeypatch.setattr(output, "_record_receipt", fail)
    key = host.submit_input("查看周围")
    status = session.player_tasks.completion(host._handles[key]).result(timeout=5)
    row, = host.input_evidence()
    stored = output.observation_results_for(session.runtime.context.player_session.player_id)
    assert len(calls) == 1 and len(stored) == int(site == "receipt")
    assert row.task.delivery == status.delivery.value == "delivered"
    fact = next(f for f in row.task.facts
                if f.stage == "observation_result" and f.state != "ENTERED")
    if site == "before":
        assert fact.state == "RAISED" and fact.failure == id(failure)
        assert not row.receipts
    else:
        assert fact.state == "RETURNED" and row.validity == "UNKNOWN"
        assert output.delivery_evidence()[1][-1].error is failure


@pytest.mark.parametrize("incomplete", [True, False])
def test_p414_arrival_child(monkeypatch, incomplete):
    from dataclasses import replace
    from cognitive_world.content.models import MechanismTemplate

    class Travel:
        def understand_candidates(self, request, *, candidates):
            route = next(c for c in candidates if c.kind == "passage")
            return PlayerInputAssessment(InputUnderstandingStatus.ACTION,
                                         "travel", route.supported_methods[0], route.handle)

    package = WorldPackageCatalog(PACKAGES).package("rain-harbor")
    locations = list(package.proposal.locations)
    locations[1] = replace(locations[1], mechanisms=(MechanismTemplate("arrival-door", "door"),))
    package = replace(package, proposal=replace(package.proposal, locations=tuple(locations)))
    session = start_new_world(package, trust=HmacPersistenceTrust(b"arrival-mechanism-key" * 4),
                              input_understanding_provider=Travel())
    try:
        tasks = session.player_tasks
        context = session.runtime.context
        store = context.observation_store
        processor = session.player_service.processor
        dispatch = processor.dispatch_with_evidence
        calls = []

        def controlled(event):
            calls.append(event)
            if event.id.startswith("arrival-observation:") and incomplete:
                with monkeypatch.context() as patch:
                    def fail(item):
                        raise RuntimeError("child")
                    patch.setattr(store, "add", fail)
                    return dispatch(event)
            return dispatch(event)

        monkeypatch.setattr(processor, "dispatch_with_evidence", controlled)
        if not incomplete:
            publish = session.player_service.presentation.publish_action_feedback

            def interrupt(*args, **kwargs):
                monkeypatch.setattr(session.player_service.presentation, "publish_action_feedback", publish)
                raise RuntimeError("late feedback")

            monkeypatch.setattr(session.player_service.presentation, "publish_action_feedback", interrupt)
        handle = tasks.submit_input(PlayerInputRequest(
            "travel14", context.player_session.session_id, "rain-harbor", "travel"))
        assert tasks.completion(handle).result(timeout=5).delivery.value == "retryable"
        parent, child = calls
        facts = tasks.request_evidence("travel14").facts
        end = next(f for f in facts if f.stage == "child_dispatch" and f.state != "ENTERED")
        assert end.parent_id == parent.id and end.target == id(child)
        assert end.processing == ("OBSERVATIONS_PENDING" if incomplete else "COMPLETE")
        assert end.canonical == "PRESENT"
        if not incomplete:
            tasks.retry_presentation(handle).result(timeout=5)
            assert any(f.stage == "existing_child" and f.event_id == child.id
                       for f in tasks.request_evidence("travel14").facts)
        assert len(calls) == 2
    finally:
        session.close()


def test_p414_generation_conflict(p413_host, monkeypatch):
    host, window = p413_host
    session = host._active
    failure = RuntimeError("receipt")

    def fail(*args):
        raise failure

    with monkeypatch.context() as patch:
        patch.setattr(session.output, "_record_receipt", fail)
        key = _p413_observe(host)
    generation = session.runtime.write_fence.restore_generation
    session.runtime.freeze_writes()
    session.runtime.unfreeze_writes()
    _p413_stage(window)
    row, = host.input_evidence()
    assert row.request_id == key and row.task.generation == generation
    assert row.validity == "CONFLICT" and row.consumption
    stored, = session.output._observation_results
    assert not row.receipts and row.storage_failures == ((id(stored), generation, id(failure)),)


def test_p414_no_observation_effects(p413_host, monkeypatch):
    host, window = p413_host
    page = _p413_stage(window)
    key = _p413_observe(host)
    page._append_display()
    owner = host._active.player_tasks
    before = host.delivery_evidence()
    for obj, method in ((host, "input_status"), (host, "read_display"), (owner, "completion"),
                        (owner, "retry_presentation"), (owner._executor, "submit")):
        monkeypatch.setattr(obj, method, lambda *_: pytest.fail("unexpected effect"))
    row, = host.input_evidence()
    assert row.request_id == key and row.validity == "CURRENT"
    assert row.receipts and row.consumption
    assert host.input_evidence() == (row,) and host.delivery_evidence() == before


@pytest.mark.parametrize("recording", ["normal", "before", "partial"])
@pytest.mark.parametrize("producer", ["empty_task", "failed_call", "independent_first"])
def test_p414_f01_unrelated_publication(p413_host, monkeypatch, producer, recording):
    host, window = p413_host
    session = host._active
    service = session.player_service
    output = session.output
    publish = service.presentation.publish_observation_result
    record = output._record_receipt
    error = RuntimeError("independent receipt")
    sent = []

    def broken(*args):
        if recording == "partial":
            record(*args)
        raise error

    def independent(key, visible):
        with monkeypatch.context() as patch:
            if recording != "normal":
                patch.setattr(output, "_record_receipt", broken)
            sent.append(publish(key, visible))

    def intercept(key, visible):
        if producer == "failed_call":
            raise RuntimeError("task publication failed")
        independent(key, visible)
        return publish(key, visible)  # same contents, separate issuance, MATCHED only

    with monkeypatch.context() as patch:
        if producer == "empty_task":
            patch.setattr(service, "_current_visible_environment", lambda: ())
            patch.setattr(service, "_request_candidates", lambda: ())
            patch.setattr(service.input_understanding_provider, "understand_candidates",
                          lambda request, *, candidates: PlayerInputAssessment(
                              InputUnderstandingStatus.OBSERVE, "inspect", "read current observation", None))
        else:
            patch.setattr(service.presentation, "publish_observation_result", intercept)
        key = host.submit_input("查看周围")
        status = session.player_tasks.completion(host._handles[key]).result(timeout=5)
    if producer != "independent_first":
        with session.runtime.write_fence.operation():
            independent(key, () if producer == "empty_task" else service._current_visible_environment())
    assert status.outcome_status == {"empty_task": "observation_empty", "failed_call": "reasoning_unavailable",
                                     "independent_first": "observed"}[producer]
    _p413_stage(window)
    raw = host.delivery_evidence()
    assert any(read.empty_results if producer == "empty_task" else
               any(item.kind == "observation" for item in read.items) for read in raw.reads)
    assert len(sent) == len(output._observation_results) == 1
    if recording != "normal":
        assert output.delivery_evidence()[1][-1].error is error
    row, = host.input_evidence()
    assert row.request_id == key and not row.receipts and not row.storage_failures and not row.consumption
    assert row.validity == ("CONFLICT" if producer == "empty_task" else "UNKNOWN")
    assert host.delivery_evidence() == raw


def test_p414_f01_matched_send_cannot_duplicate_original(p413_host):
    host, window = p413_host
    session = host._active
    key = _p413_observe(host)
    original, = host.input_evidence()
    receipt, = original.receipts
    with session.runtime.write_fence.operation():
        session.player_service.presentation.publish_observation_result(
            key, session.player_service._current_visible_environment())
    assert session.output.delivery_evidence()[0][-1].outcome == "MATCHED"
    _p413_stage(window)
    row, = host.input_evidence()
    assert len(row.receipts) == 1 and row.receipts[0] is receipt
    assert len(row.consumption) == receipt.count and row.validity == "CURRENT"


def test_p414_f01_missing_return_evidence_does_not_hide_generation_conflict(p413_host, monkeypatch):
    host, _ = p413_host
    session = host._active
    service = session.player_service

    def fail(*args):
        raise RuntimeError("independent evidence unavailable")

    with monkeypatch.context() as patch:
        patch.setattr(service.presentation, "publish_observation_result", fail)
        key = host.submit_input("查看周围")
        session.player_tasks.completion(host._handles[key]).result(timeout=5)
    session.runtime.freeze_writes()
    session.runtime.unfreeze_writes()
    with session.runtime.write_fence.operation():
        monkeypatch.setattr(session.output, "_record_receipt", fail)
        service.presentation.publish_observation_result(key, ())
    row, = host.input_evidence()
    failure, = session.output.delivery_evidence()[1]
    assert failure.generation != row.task.generation
    assert row.validity == "CONFLICT" and not row.storage_failures
    assert not row.receipts and not row.consumption


def _p415_diagnostics(window, domain):
    evidence = window._responsibility_diagnostics()
    assert not [r for r in evidence.rows if r.domain == "application"]
    return [r for r in evidence.rows if r.domain == domain]


def test_p415_b02_registered_during_collection(p413_host, monkeypatch):
    host, window = p413_host
    key = _p413_observe(host)
    owner = host._active.player_tasks
    original = window.delivery_evidence
    views = []

    def interleave():
        if not views:
            views.append(owner.completion(host._handles[key]))
        return original()

    monkeypatch.setattr(window, "delivery_evidence", interleave)
    child, = _p415_diagnostics(window, "coordinator")
    assert child.validity == "STALE" and len(views) == 1 and views[0].done()


def test_p415_b03_completion_after_close(p413_host):
    host, window = p413_host
    key = _p413_observe(host)
    owner = host._active.player_tasks
    owner.close()
    handle = host._handles[key]
    view = owner.completion(handle)
    before = len(owner._by_handle[handle.value].relays)
    row, = _p415_diagnostics(window, "coordinator")
    assert view.result(timeout=5).outcome_status == "observed"
    assert row.facts[2] == "OPEN" and row.producer_exclusion == "UNKNOWN"
    assert len(owner._by_handle[handle.value].relays) == before


def test_p415_b04_pending_retry_callback(p413_host, monkeypatch):
    from concurrent.futures import Future
    host, window = p413_host
    session = host._active
    tasks = session.player_tasks
    session.player_service.input_understanding_provider.observe = False

    def interrupt(*args, **kwargs):
        raise RuntimeError("feedback")

    with monkeypatch.context() as patch:
        patch.setattr(session.player_service.presentation, "publish_action_feedback", interrupt)
        key = host.submit_input("打开门")
        handle = host._handles[key]
        assert tasks.completion(handle).result(timeout=5).delivery.value == "retryable"
    work, submitted, callbacks = Future(), [], []
    monkeypatch.setattr(work, "add_done_callback", callbacks.append)
    monkeypatch.setattr(tasks._executor, "submit", lambda fn, *args: (submitted.append((fn, args)), work)[1])
    result = tasks.retry_presentation(handle)
    fn, args = submitted[0]
    work.set_result(fn(*args))
    assert result.done() and len(submitted) == len(callbacks) == 1
    task, = _p415_diagnostics(window, "task")
    assert f"{handle.value}:retry" in task.blockers
    callbacks[0](work)
    assert f"{handle.value}:retry" not in _p415_diagnostics(window, "task")[0].blockers


def test_p415_b05_timer(p413_host, monkeypatch):
    host, window = p413_host
    key = _p413_observe(host)
    owner = host._active.player_tasks
    record = owner._by_request[key]
    assert record.timer_cancel_requested
    def alive():
        assert not owner._lock.held_by_current_thread() and not host._lock._is_owned()
        return True
    monkeypatch.setattr(record.timer, "is_alive", alive)
    task, = _p415_diagnostics(window, "task")
    assert f"{record.handle.value}:timer" in task.blockers


def test_p415_b08_reentrant(p413_host, monkeypatch):
    from concurrent.futures import Future
    host, window = p413_host
    owner = host._active.player_tasks
    future, seen = Future(), []
    future.add_done_callback(lambda _: seen.append(window._responsibility_diagnostics()))
    with monkeypatch.context() as patch:
        for target, name in ((host, "lifecycle_evidence"), (owner, "_future_evidence"),
                             (owner._worker_history, "observe"), (window, "delivery_evidence")):
            patch.setattr(target, name, lambda *args: pytest.fail("live observation"))
        with owner._lock:
            future.set_result(None)
    assert len(seen) == 1 and seen[0].rows[0].validity == "UNKNOWN"
    assert _p415_diagnostics(window, "gateway")


def test_p415_d01_independent_send(p413_host, monkeypatch):
    host, window = p413_host
    session = host._active
    service = session.player_service
    original = service.presentation.publish_observation_result

    def duplicate(key, visible):
        original(key, visible)
        return original(key, visible)

    monkeypatch.setattr(service.presentation, "publish_observation_result", duplicate)
    key = _p413_observe(host)
    _p413_stage(window)
    row, = _p415_diagnostics(window, "input")
    assert row.identity[1] == key and row.validity == "UNKNOWN"
    assert row.facts[5:8] == ((), (), ()) and len(session.output._observation_results) == 1


def test_p415_d02_generation_conflict(p413_host, monkeypatch):
    host, window = p413_host
    session = host._active

    def fail(*args):
        raise RuntimeError("receipt")

    monkeypatch.setattr(session.output, "_record_receipt", fail)
    _p413_observe(host)
    session.runtime.freeze_writes()
    session.runtime.unfreeze_writes()
    _p413_stage(window)
    row, = _p415_diagnostics(window, "input")
    assert row.validity == "CONFLICT" and not row.facts[5] and row.facts[6]


def test_p415_d03_direct_consumption(p413_host):
    host, window = p413_host
    _p413_observe(host)
    assert host.read_display()
    before = host.delivery_evidence()
    rows = _p415_diagnostics(window, "destination")
    assert rows and all(r.child_settlement == "UNRESOLVED" for r in rows)
    assert host.delivery_evidence() == before


def test_p415_d04_skip_empty(p413_host):
    host, window = p413_host
    _p413_observe(host)
    page = _p413_stage(window)
    host._active.player_service.presentation.publish_observation_result("empty", ())
    page._append_display()
    initial = _p415_diagnostics(window, "page_item")
    assert any(r.facts[0] == "SKIPPED_STARTUP" and r.child_settlement == "SETTLED" for r in initial)
    page.opening.finish()
    key = _p413_observe(host)
    page._append_display()
    task, = [r for r in _p415_diagnostics(window, "input") if r.identity[1] == key]
    items = [r for r in _p415_diagnostics(window, "page_item") if r.facts[3] in task.facts[5]]
    assert items and all(r.facts[1] == (True,)*4 and r.child_settlement == "SETTLED" for r in items)
    assert any(item[0] == "empty" for r in _p415_diagnostics(window, "read") for item in r.facts[3])


def test_p415_d05_late_write(p413_host):
    host, window = p413_host
    page = _p413_stage(window)
    original = page._delivery
    receipt = original.snapshot().items[0]
    original._on_destroyed()
    original._record_late_write(0, None, None)
    row, = _p415_diagnostics(window, "page")
    assert row.owner == id(original.identity) and "DESTROYED" in row.facts[0]
    assert row.facts[2][-1][1:3] == (id(receipt.read.identity), id(receipt.item))


def test_p415_d06_page_drift(p413_host, monkeypatch):
    host, window = p413_host
    page = _p413_stage(window)
    read = window.delivery_evidence
    def changing():
        old = read()
        page._delivery.event("late")
        return old
    monkeypatch.setattr(window, "delivery_evidence", changing)
    assert _p415_diagnostics(window, "page")[0].validity == "STALE"


def test_p415_f01_conflict_first_seen_on_input_recheck(p413_host, monkeypatch):
    host, window = p413_host
    session = host._active

    def fail(*args):
        raise RuntimeError("receipt")

    monkeypatch.setattr(session.output, "_record_receipt", fail)
    key = _p413_observe(host)
    session.runtime.freeze_writes()
    session.runtime.unfreeze_writes()
    read = host.input_evidence
    samples = []

    def consume_between_reads():
        evidence = read()
        samples.append(evidence)
        if len(samples) == 1:
            _p413_stage(window)
        return evidence

    monkeypatch.setattr(host, "input_evidence", consume_between_reads)
    row, = _p415_diagnostics(window, "input")
    (first,), (second,) = samples
    assert first.operation == second.operation == row.identity[0]
    assert row.identity[1] == key
    assert (first.validity, second.validity) == ("UNKNOWN", "CONFLICT")
    assert row.validity == "CONFLICT" and "input_history" in row.conflicts
    assert {"input_history", "root_changed", "cursor_version"} <= set(row.stale)
    assert row.facts[5] == () and row.facts[6] == first.storage_failures


@pytest.mark.parametrize("case", [
    "normal", "repeat", "read-only", "other-world", "missing", "no-observation",
    "no-issuer", "agent-budget", "event-budget", "expired", "freeze", "stopped",
    "turn-failure", "duplicate-observation", "player-substitution", "pending-work",
])
def test_wp03_desktop_reaction(case, monkeypatch):
    world = "clockwork-library" if case == "other-world" else "rain-harbor"
    session = start_new_world(_without_duties(WorldPackageCatalog(PACKAGES).package(world)),
                              trust=HmacPersistenceTrust(b"reaction-test" * 4),
                              input_understanding_provider=CandidateInteractionInterpreter(
                                  observe=case == "read-only"))
    try:
        runtime = session.runtime
        context = runtime.context
        binding = context.player_session
        tasks = session.player_tasks
        service = tasks._service
        scheduler = context.agent_scheduler
        tick = context.clock.current_time
        if case == "pending-work":
            scheduler.schedule_agent(binding.controlled_agent_id, tick)
            scheduler.schedule_agent(service._reaction_target[2].agent_id, tick + 1)
        queue = scheduler.responsibility_evidence().queued
        events = context.scheduler.responsibility_evidence()
        original = service._react_to_action
        calls = []
        run = runtime.agent_action_loop.run_turn_with_result

        def turn(agent, cognition, decision, **kwargs):
            calls.append((agent.agent_id, cognition.owner_id, cognition.get_observations()))
            if case == "turn-failure":
                raise RuntimeError("controlled NPC failure")
            return run(agent, cognition, decision, **kwargs)

        def boundary(request, result, history):
            npc = service._reaction_target[2]
            if case == "missing":
                context.agent_registry.remove(npc.agent_id)
            elif case == "player-substitution":
                service._reaction_target = (runtime, binding, context.agent_registry.get(
                    binding.controlled_agent_id))
            elif case == "no-issuer":
                runtime.event_processor.action_expectations = None
            elif case in ("no-observation", "duplicate-observation"):
                read = context.observation_store.get_by_observer
                def changed(owner):
                    items = read(owner)
                    if owner != npc.agent_id:
                        return items
                    return () if case == "no-observation" else items + items
                monkeypatch.setattr(context.observation_store, "get_by_observer", changed)
            elif case == "freeze":
                runtime.freeze_writes()
                runtime.unfreeze_writes()
                runtime.start()
            elif case == "expired":
                history.binding.cancellation.set()
            elif case == "stopped":
                runtime.stop()
            elif case == "agent-budget":
                runtime.maximum_agent_actions_this_step = 0
            elif case == "event-budget":
                runtime.maximum_events_this_step = 0
            original(request, result, history)
            if case == "repeat":
                original(request, result, history)

        monkeypatch.setattr(runtime.agent_action_loop, "run_turn_with_result", turn)
        monkeypatch.setattr(service, "_react_to_action", boundary)
        request = PlayerInputRequest("wp03", binding.session_id, world, "open")
        handle = tasks.submit_input(request)
        outcome = tasks.completion(handle).result(timeout=5)
        assert outcome.outcome_status == ("observed" if case == "read-only" else "resolved")
        assert tasks.submit_input(request) is handle
        evidence = scheduler.responsibility_evidence()
        assert evidence.queued == queue and context.clock.current_time == tick
        assert context.scheduler.responsibility_evidence() == events
        expected = case in {"normal", "repeat", "turn-failure", "duplicate-observation", "pending-work"}
        assert len(calls) == int(expected)
        assert len(evidence.batches) == int(expected or case in {"agent-budget", "event-budget"})
        if expected:
            (agent_id, owner, observations), = calls
            assert owner == agent_id != binding.controlled_agent_id
            assert owner.endswith(":agent:observer")
            assert all(o.observer_id == owner for o in observations)
            parent = service._requests["wp03"][1]
            assert any(o.source_event_id == parent.id for o in observations)
            batch, = evidence.batches
            assert batch.retired and batch.invocation.generation == runtime.write_fence.restore_generation
            item, = batch.items
            assert item.effects[0].stage == "AGENT_TURN"
            assert (item.effects[0].failure is not None) == (case == "turn-failure")
            assert item.preparation_failure is None
            assert item.continuation_failure is None
            assert all(effect.failure is None for effect in item.effects[1:])
            facts, _ = tasks._by_handle[handle.value].provider_history.request_snapshot()
            trigger, = [fact for fact in facts if fact.stage == "npc_trigger"]
            assert trigger.parent_id == parent.id
            assert not any(f.stage == "npc_reaction" and f.state == "RAISED" for f in facts)
            if case == "normal":
                # A genuine decision may end without a confirmed world effect.
                assert item.downstream_event is None
                assert not any(f.stage == "npc_output" for f in facts)
    finally:
        session.close()


def _without_duties(package):
    """Keep legacy single-effect and HOLD controls independent of maintenance."""
    from dataclasses import replace
    proposal = package.proposal
    return replace(package, proposal=replace(
        proposal, scenarios=tuple(replace(s, duties=()) for s in proposal.scenarios)
    ))


def _assert_maintenance_pair(session, events):
    opening, closing = events
    player = session.runtime.context.player_session.controlled_agent_id
    observer = session.player_service._reaction_target[2].agent_id
    assert player != observer and opening.id != closing.id
    for event, actor, direction in ((opening, player, True), (closing, observer, False)):
        assert event.has_trusted_source("resolution") and event.metadata["action_expectation_id"]
        effect = event.changes[1]
        assert effect["actor_id"] == actor and effect["state"].is_open is direction
    assert opening.changes[1]["state"] == closing.changes[1]["expected"] and closing.changes[1]["key_id"] is None
    assert session.runtime.context.world_state.environment[closing.changes[1]["door_id"]] == closing.changes[1]["state"]


@pytest.fixture
def wp03_restored(tmp_path, request):
    """Cold load through a second manager. No persisted product resources are edited."""
    from dataclasses import replace
    from cognitive_world.content.models import MechanismTemplate

    package_prep = WorldPackageCatalog(PACKAGES).package("rain-harbor")
    package = _without_duties(package_prep)
    if getattr(request, "param", None) == "second-door":
        # Give the two actors distinct, observable operations in the same room.
        locations = list(package.proposal.locations)
        locations[0] = replace(locations[0], mechanisms=locations[0].mechanisms + (
            MechanismTemplate("aux-door", "door"),
        ))
        package = replace(package, proposal=replace(package.proposal, locations=tuple(locations)))
    trust = HmacPersistenceTrust(b"wp03-cold-reaction" * 4)
    manager = SaveManager(tmp_path / "saves", trust=trust, codec=scenario_snapshot_codec())
    first = start_new_world(package, trust=trust,
                            input_understanding_provider=CandidateInteractionInterpreter())
    try:
        old_permit = first.runtime.write_fence.capture()
        saved = manager.create_manual_save(
            runtime=first.runtime, cognition=first.cognition, memory_store=first.memory_store,
            agent_contexts=first.agent_contexts,
        )
    finally:
        first.close()
    session = resume_saved_world(
        package, manager=SaveManager(manager.root, trust=trust, codec=scenario_snapshot_codec()),
        save_id=saved.save_id, timeline_id=saved.timeline_id, trust=trust,
        input_understanding_provider=CandidateInteractionInterpreter(),
    )
    try:
        assert session.runtime.write_fence.session_id != old_permit.session_id
        yield session, old_permit
    finally:
        session.close()


def _wp03_action(session):
    context = session.runtime.context
    tasks = session.player_tasks
    request = PlayerInputRequest("cold-action", context.player_session.session_id,
                                 session.package.world_id, "Open the observed door")
    handle = tasks.submit_input(request)
    assert tasks.completion(handle).result(timeout=5).outcome_status == "resolved"
    parent = session.player_service._requests[request.request_id][1]
    assert parent.has_trusted_source("resolution")
    return request, handle, parent


def _wp03_turn(session):
    runtime = session.runtime
    batch, = runtime.context.agent_scheduler.responsibility_evidence().batches
    assert batch.retired and batch.failure is None
    assert batch.invocation.session_id == runtime.write_fence.session_id
    assert batch.invocation.generation == runtime.write_fence.restore_generation
    item, = batch.items
    assert item.preparation_failure is None and item.continuation_failure is None
    assert item.effects[0].stage == "AGENT_TURN" and item.effects[0].outcome == "RETURNED"
    assert item.effects[0].target.agent_id.endswith(":agent:observer")
    return item


def test_wp03_f01_a_restored_observer_turn(wp03_restored):
    session, _ = wp03_restored
    context = session.runtime.context
    assert not context.agent_scheduler.responsibility_evidence().batches
    _, _, parent = _wp03_action(session)
    owner = _wp03_turn(session).effects[0].target.agent_id
    assert owner != context.player_session.controlled_agent_id
    assert any(o.source_event_id == parent.id and o.has_trusted_provenance()
               for o in context.observation_store.get_by_observer(owner))


def test_wp03_f01_b_checked_provider_and_original_issuer(wp03_restored):
    session, _ = wp03_restored
    runtime = session.runtime
    issuer = runtime.event_processor.action_expectations
    assert issuer is runtime.agent_action_loop.agent_turn.action_expectation_issuer
    assert issuer is runtime.agent_action_loop.action_resolution_flow.action_expectations
    assert issuer.context_provider is runtime.cognition_context_provider
    assert issuer.processor is runtime.event_processor and issuer.fence is runtime.write_fence
    agent = session.player_service._reaction_target[2]
    assert issuer.context_provider(agent).memory_store is session.memory_store
    from copy import deepcopy
    wrong = deepcopy(agent)
    wrong.character_id = "unverified"
    with pytest.raises(PermissionError):
        issuer.context_provider(wrong)


def test_wp03_f01_c_replaced_provider_rejected(wp03_restored, monkeypatch):
    session, _ = wp03_restored
    runtime = session.runtime
    provider = runtime.cognition_context_provider
    monkeypatch.setattr(runtime, "cognition_context_provider", lambda agent: provider(agent))
    _wp03_action(session)
    assert runtime.event_processor.action_expectations.context_provider is provider
    assert not runtime.context.agent_scheduler.responsibility_evidence().batches


def test_wp03_f01_d_no_replay_after_restore(wp03_restored):
    session, _ = wp03_restored
    request, handle, _ = _wp03_action(session)
    tasks = session.player_tasks
    before = session.runtime.context.event_history.get_events()
    assert tasks.submit_input(request) is handle
    tasks.completion(handle).result(timeout=5)
    assert session.runtime.context.event_history.get_events() == before
    _wp03_turn(session)


def test_wp03_f01_e_old_permit_cannot_admit(wp03_restored, monkeypatch):
    from dataclasses import replace
    from cognitive_world.player.task_context import PlayerTaskAborted

    session, old = wp03_restored
    runtime = session.runtime
    react = runtime._react_once
    errors = []

    def old_permit(agent, observation, binding):
        try:
            return react(agent, observation, replace(binding, permit=old))
        except PlayerTaskAborted as error:
            errors.append(error.status)
            raise

    monkeypatch.setattr(runtime, "_react_once", old_permit)
    _wp03_action(session)
    assert errors == ["stale"]
    assert not runtime.context.agent_scheduler.responsibility_evidence().batches


def test_wp03_f01_f_restored_queues_and_clock(wp03_restored):
    session, _ = wp03_restored
    context = session.runtime.context
    tick = context.clock.current_time
    scheduler = context.agent_scheduler
    scheduler.schedule_agent(context.player_session.controlled_agent_id, tick)
    scheduler.schedule_agent(session.player_service._reaction_target[2].agent_id, tick + 1)
    before = scheduler.responsibility_evidence().queued
    events = context.scheduler.responsibility_evidence()
    _wp03_action(session)
    _wp03_turn(session)
    assert scheduler.responsibility_evidence().queued == before
    assert context.scheduler.responsibility_evidence() == events
    assert context.clock.current_time == tick


class _WP03ObservedChoice:
    """Supply only a candidate. B3, decision, resolution and visibility remain real."""

    def __init__(self, move):
        self.move = move

    def generate(self, situation):
        from cognitive_world.decision.autonomous import ActionCandidate, _candidate

        if self.move:
            route = next(a for a in situation.affordances if a.domain == "passage_traversal")
            return (_candidate(
                situation, index=0, goal=situation.goals[0], intent="Move",
                target=route.target_ref, method=route.method_hint,
                required_capabilities=route.required_capabilities, preconditions=(),
                steps=(route.method_hint,), expected_result="Attempt movement.",
                uncertainties=(), estimated_risk=.1, commitment=.5,
                strategy="observed_affordance_goal_match",
            ),)
        doors = [f for f in situation.observed_facts if f.predicate == "door_open"]
        opened = {f.subject_ref for f in doors if f.value == "True"}
        door = next(f for f in doors if f.subject_ref not in opened)
        return (ActionCandidate(
            "open", situation.owner_id, situation.goals[0].goal_id, "Open",
            "object:" + door.subject_ref, "push open the door", (), ("manual_manipulation",),
            (), ("push open the door",), "Adjudicate the attempt.", (), .1, .1, .5,
            (door.percept_id,), "content",
        ),)


def _wp03_child(session, move):
    session.runtime.agent_decision.candidate_policy = _WP03ObservedChoice(move)
    _, handle, parent = _wp03_action(session)
    item = _wp03_turn(session)
    assert [(e.stage, e.outcome) for e in item.effects] == [
        ("AGENT_TURN", "RETURNED"), ("EVENT_DISPATCH", "RETURNED"),
    ]
    child = item.downstream_event
    context = session.runtime.context
    assert child.id != parent.id and child.has_trusted_source("resolution")
    assert child.metadata.get("action_expectation_id")
    assert context.event_history.get_event(child.id) == child
    assert item.canonical_commitment == "PRESENT" and item.delivery == "OBSERVATIONS_COMPLETE"
    facts, _ = session.player_tasks._by_handle[handle.value].provider_history.request_snapshot()
    assert not any(f.stage == "npc_reaction" and f.state == "RAISED" for f in facts)
    outputs = [f.state for f in facts if f.stage == "npc_output"]
    owners = {o.observer_id for o in context.observation_store.all()
              if o.source_event_id == child.id and o.has_trusted_provenance()}
    messages = [m for m in session.output.messages_for(context.player_session.player_id)
                if child.id in m.source_event_ids]
    receipts = [r for r in session.output.delivery_evidence()[0] if child.id in r.event_ids]
    return owners, outputs, messages, receipts


@pytest.mark.parametrize("wp03_restored", ["second-door"], indirect=True)
def test_wp03_f01_g_authorized_delivery(wp03_restored):
    session, _ = wp03_restored
    owners, outputs, messages, receipts = _wp03_child(session, move=False)
    binding = session.runtime.context.player_session
    assert binding.controlled_agent_id in owners
    assert outputs == ["ENTERED", "RETURNED"]
    assert len(messages) == 1 and messages[0].content
    receipt, = receipts
    assert receipt.outcome == "ACCEPTED" and receipt.recipient_id == binding.player_id


def test_wp03_f01_h_private_result_not_delivered(wp03_restored):
    session, _ = wp03_restored
    owners, outputs, messages, receipts = _wp03_child(session, move=True)
    assert owners == {session.player_service._reaction_target[2].agent_id}
    assert not outputs and not messages and not receipts


def _wp04_world(case):
    """Only replace in-memory fixture templates. Use real default decision policies."""
    from dataclasses import replace
    from cognitive_world.content.models import MechanismTemplate

    package_prep = WorldPackageCatalog(PACKAGES).package("rain-harbor")
    package = _without_duties(package_prep)
    doors = {"C01", "C04", "C05", "C08", "D05", "E07"}
    if case in doors | {"C02", "D02", "D03"}:
        goal = "打开门" if case in doors else "前往未知区域" if case == "D02" else "通过通道"
        characters = tuple(
            replace(c, goal_descriptions=(goal,), physical_capabilities=(
                ("locomotion",) if case == "C04" else c.physical_capabilities
            )) if c.template_id == "observer" else c for c in package.proposal.characters
        )
        locations = list(package.proposal.locations)
        if case in doors:
            extra = MechanismTemplate("zz-door", "door", initially_locked=case == "D05")
            locations[0] = replace(locations[0], mechanisms=locations[0].mechanisms + (extra,))
        package = replace(package, proposal=replace(package.proposal, characters=characters,
                                                    locations=tuple(locations)))
    return start_new_world(package, trust=HmacPersistenceTrust(b"wp04-fixture" * 4),
                           input_understanding_provider=CandidateInteractionInterpreter())


def _wp04_capture(session, monkeypatch):
    loop = session.runtime.agent_action_loop
    execute = loop.run_turn_with_result
    records = []

    def capture(*args, **kwargs):
        result = execute(*args, **kwargs)
        records.append(result)
        return result

    monkeypatch.setattr(loop, "run_turn_with_result", capture)
    return records


def test_wp04_E02_restored(wp03_restored, monkeypatch):
    session, old = wp03_restored
    records = _wp04_capture(session, monkeypatch)
    _wp03_action(session)
    assert _wp03_turn(session).downstream_event is None
    result, = records
    assert result.non_physical_reason == "no_verified_match"
    assert result.proposal.runtime_write_permit.session_id != old.session_id
    issuer = session.runtime.event_processor.action_expectations
    assert issuer.store_for(result.proposal.agent_id).get_memory(
        result.non_physical_source.record_id
    ).content == result.non_physical_source


@pytest.mark.parametrize("case", ["C01", "C02", "C04", "C05", "C08", "D01", "D02", "D05",
                                  "E01", "E03", "E07", "E08"])
def test_wp04_product(case, monkeypatch):
    from cognitive_world.cognition.action_expectation_source import proposal_trace
    session = _wp04_world(case)
    try:
        records = _wp04_capture(session, monkeypatch)
        runtime = session.runtime
        context = runtime.context
        policy = runtime.agent_decision.candidate_policy
        if case == "C05":
            from dataclasses import replace
            from cognitive_world.resolution.causal import DoorCausalAssessmentPolicy
            assess = DoorCausalAssessmentPolicy.assess
            changes = []

            def changed(self, attempt, current, **kwargs):
                if attempt.agent_id.endswith(":agent:observer"):
                    changes.append(attempt)
                    current = replace(current, target=replace(current.target, is_open=True))
                return assess(self, attempt, current, **kwargs)

            monkeypatch.setattr(DoorCausalAssessmentPolicy, "assess", changed)
        request, handle, parent = _wp03_action(session)
        if case == "E03":
            assert session.player_tasks.submit_input(request) is handle
            session.player_tasks.completion(handle).result(timeout=5)
        item = _wp03_turn(session)
        result, = records
        assert runtime.agent_decision.candidate_policy is policy
        assert result.proposal.agent_id == item.effects[0].target.agent_id
        if case in {"D01", "D02", "E01", "E03", "E08"}:
            from cognitive_world.cognition.action_expectation_source import verify_source
            verify_source(result.non_physical_source, runtime.event_processor.action_expectations.trust)
            assert result.non_physical_source.proposal_id == result.proposal.proposal_id
            assert result.non_physical_reason == "no_verified_match"
            assert result.attempt is result.resolution is result.event is item.downstream_event is None
            assert len(item.effects) == 1
            facts, _ = session.player_tasks._by_handle[handle.value].provider_history.request_snapshot()
            assert not any(f.stage == "npc_output" for f in facts)
            assert not any("no_verified_match" in m.content or "Defer physical action" in m.content
                           for m in session.output.messages_for(context.player_session.player_id))
            return
        assert result.non_physical_reason is None
        assert proposal_trace(result.proposal)
        assert result.attempt.target.endswith("/station-passage" if case == "C02" else "/zz-door")
        assert result.attempt.action_proposal_id == result.proposal.proposal_id
        if case == "C04":
            assert result.resolution.outcome == "unresolved" and result.event is None
            return
        if case == "C05":
            assert changes and all(a is result.attempt for a in changes)
            assert not result.resolution.success
            return
        assert result.resolution.confirmed and result.resolution.success == (case != "D05")
        child = item.downstream_event
        assert child.id != parent.id and child.has_trusted_source("resolution")
        assert child.metadata.get("action_expectation_id")
        assert sum(e.id == child.id for e in context.event_history.get_events()) == 1
        assert [e.stage for e in item.effects] == ["AGENT_TURN", "EVENT_DISPATCH"]
        if case == "E07":
            receipt, = [r for r in session.output.delivery_evidence()[0] if child.id in r.event_ids]
            assert receipt.outcome == "ACCEPTED" and receipt.recipient_id == context.player_session.player_id
    finally:
        session.close()


@pytest.mark.parametrize("case", list("ABCDEH"), ids=lambda c: "F01-" + c)
def test_wp04_f01_hold_conversion(case, request, monkeypatch):
    """Intercept the live selection before the loop consumes its own receipt."""
    from copy import copy
    from cognitive_world.cognition.action_expectation_source import (
        require_current_selection, verify_source,
    )
    from cognitive_world.resolution.causal import ActionInterpreter

    restored = case == "B"
    session = request.getfixturevalue("wp03_restored")[0] if restored else _wp04_world("E01")
    try:
        runtime = session.runtime
        loop = runtime.agent_action_loop
        issuer = runtime.event_processor.action_expectations
        select = loop.agent_turn.execute
        execute = loop.run_turn_with_result
        interpret = ActionInterpreter.interpret
        saved, results, conversions, unexpected = [], [], [], []

        def expect_denied(submit, proposal, message=""):
            # Report on the test thread. pytest.fail inside the worker can
            # prevent the enclosing player task from publishing its result.
            try:
                attempt = submit(proposal)
            except PermissionError as exc:
                if message not in str(exc):
                    unexpected.append(str(exc))
            else:
                unexpected.append(attempt)

        def capture(*args, **kwargs):
            proposal = select(*args, **kwargs)
            saved.append(copy(proposal))
            return proposal

        def count(self, proposal, *args, **kwargs):
            if proposal.agent_id.endswith(":agent:observer"):
                conversions.append(proposal.proposal_id)
            return interpret(self, proposal, *args, **kwargs)

        def check(*args, **kwargs):
            result = execute(*args, **kwargs)
            live, = saved
            assert live is not result.proposal
            source = require_current_selection(live, issuer=issuer)
            assert source is result.non_physical_source
            assert result.attempt is result.resolution is result.event is None
            submit = loop.action_pipeline.create_attempt
            if case == "D":
                expect_denied(loop.run_proposal_with_result, live, "physical pipeline")
            if case == "H":
                changed = copy(live)
                changed.action_type = "Open"
                expect_denied(submit, changed, "conflicting selected proposal")
            for _ in range(2 if case == "C" else 1):
                expect_denied(submit, live, "non-physical")
            for detached in (result.proposal, copy(result.proposal)):
                expect_denied(submit, detached)
            if case == "E":
                verify_source(source, issuer.trust)
                assert issuer.store_for(live.agent_id).get_memory(source.record_id).content == source
                assert source.proposal_id == live.proposal_id
            results.append(result)
            return result

        monkeypatch.setattr(loop.agent_turn, "execute", capture)
        monkeypatch.setattr(ActionInterpreter, "interpret", count)
        monkeypatch.setattr(loop, "run_turn_with_result", check)
        _wp03_action(session)
        assert not unexpected
        assert len(results) == 1
        assert _wp03_turn(session).downstream_event is None
        if case == "H":
            runtime.freeze_writes()
            runtime.unfreeze_writes()
            with runtime.write_fence.operation(), pytest.raises(PermissionError, match="runtime operation"):
                loop.action_pipeline.create_attempt(saved[0])
        assert not conversions
    finally:
        if not restored:
            session.close()


@pytest.mark.parametrize("case", ["F", "G"], ids=["F01-F", "F01-G"])
def test_wp04_f01_physical_compatibility(case, monkeypatch):
    for world in (("C01", "C02") if case == "F" else ("C04",)):
        session = _wp04_world(world)
        try:
            records = _wp04_capture(session, monkeypatch)
            _wp03_action(session)
            result, = records
            item = _wp03_turn(session)
            assert result.non_physical_reason is None
            assert result.attempt.action_proposal_id == result.proposal.proposal_id
            if case == "F":
                assert result.resolution.confirmed and result.resolution.success
                assert result.event.id == item.downstream_event.id
                assert [e.stage for e in item.effects] == ["AGENT_TURN", "EVENT_DISPATCH"]
            else:
                assert result.resolution.outcome == "unresolved"
                assert result.event is item.downstream_event is None
        finally:
            session.close()


@pytest.mark.parametrize("case", list("ABCDE"), ids=[f"F02-{c}" for c in "ABCDE"])
def test_wp04_f02_direct_interpreter(case, request, monkeypatch):
    from copy import copy
    from unittest.mock import Mock, patch
    from cognitive_world.cognition.action_expectation_source import require_current_selection
    from cognitive_world.resolution import causal

    cold = case == "C"
    session = request.getfixturevalue("wp03_restored")[0] if cold else _wp04_world("E01")
    try:
        loop = session.runtime.agent_action_loop
        select = loop.agent_turn.execute
        execute = loop.run_turn_with_result
        saved, denied, effects = [], [], []
        provider = Mock()
        provider.interpret_attempt.return_value = None
        interpreter = causal.ActionInterpreter(provider=provider if case == "E" else None)

        def capture(*args, **kwargs):
            proposal = select(*args, **kwargs)
            saved.append(copy(proposal))
            return proposal

        def check(*args, **kwargs):
            result = execute(*args, **kwargs)
            live, = saved
            issuer = session.runtime.event_processor.action_expectations
            assert require_current_selection(live, issuer=issuer) is result.non_physical_source
            detached = copy(result.proposal)
            with patch.object(causal, "Attempt", wraps=causal.Attempt) as constructor:
                for _ in range(2 if case == "D" else 1):
                    for item in ((live,) if case == "A" else (detached,) if case == "B" else (live, detached)):
                        try:
                            interpreter.interpret(item, actor_id=item.agent_id)
                        except PermissionError as exc:
                            denied.append(str(exc))
                effects.append(constructor.call_count)
            return result

        monkeypatch.setattr(loop.agent_turn, "execute", capture)
        monkeypatch.setattr(loop, "run_turn_with_result", check)
        _wp03_action(session)
        expected = ["non-physical selections cannot become attempts", "v1 proposal has no authoritative B3 binding"]
        assert effects == [0]
        provider.interpret_attempt.assert_not_called()
        assert denied == {"A": expected[:1], "B": expected[1:], "D": expected * 2}.get(case, expected)
        assert _wp03_turn(session).downstream_event is None
    finally:
        if not cold:
            session.close()


def test_wp04_f02_f_physical_and_unresolved(monkeypatch):
    for world in ("C01", "C02", "C04"):
        session = _wp04_world(world)
        try:
            records = _wp04_capture(session, monkeypatch)
            _wp03_action(session)
            result, = records
            assert result.attempt.action_proposal_id == result.proposal.proposal_id
            if world == "C04":
                assert result.resolution.outcome == "unresolved"
                assert result.event is None
            else:
                assert result.resolution.success and result.event is not None
        finally:
            session.close()


@pytest.fixture
def wp05_live():
    trust = HmacPersistenceTrust(b"bounded-duties" * 4)
    package = WorldPackageCatalog(PACKAGES).package("rain-harbor")
    session = start_new_world(package, trust=trust,
                              input_understanding_provider=CandidateInteractionInterpreter())
    try:
        yield session, trust
    finally:
        session.close()


def _wp05_open(session, key):
    context = session.runtime.context
    start = len(context.event_history.get_events())
    request = PlayerInputRequest(key, context.player_session.session_id,
                                 session.package.world_id, "Open the observed door")
    handle = session.player_tasks.submit_input(request)
    assert session.player_tasks.completion(handle).result(timeout=5).outcome_status == "resolved"
    events = context.event_history.get_events()[start:]
    assert events[0].id == session.player_service._requests[key][1].id
    return events


@pytest.mark.parametrize("case", [f"E{i:02}" for i in range(1, 7)])
def test_wp05_causal_boundary(wp05_live, case, monkeypatch):
    from dataclasses import replace
    from cognitive_world.resolution.causal import DoorCausalAssessmentPolicy
    session, _ = wp05_live
    records = _wp04_capture(session, monkeypatch)
    assess = DoorCausalAssessmentPolicy.assess
    npc = session.player_service._reaction_target[2].agent_id
    attempts = []

    def checked(self, attempt, current, **kwargs):
        if attempt.agent_id == npc:
            attempts.append(attempt)
            if case == "E02":
                current = replace(current, physical_capabilities=())
            elif case == "E03":
                current = replace(current, target=replace(current.target, hand_operable=False))
            elif case == "E04":
                current = replace(current, target=replace(current.target, is_locked=True))
            elif case == "E05":
                current = replace(current, target=replace(current.target, is_open=False))
            elif case == "E06":
                current = replace(current, physical_capabilities=None)
        return assess(self, attempt, current, **kwargs)

    monkeypatch.setattr(DoorCausalAssessmentPolicy, "assess", checked)
    events = _wp05_open(session, case)
    result, = records
    assert attempts == [result.attempt]
    if case == "E01":
        _assert_maintenance_pair(session, events)
        assert result.resolution.success and result.event.id == events[1].id
    else:
        assert not result.resolution.success
        assert events[0].changes[1]["state"].is_open
        if case == "E05":
            assert len(events) == 2 and len(events[1].changes) == 1
            assert session.runtime.context.world_state.environment[events[0].changes[1]["door_id"]].is_open
        else:
            assert len(events) == 1
            assert result.resolution.outcome == "unresolved" and result.event is None


@pytest.mark.parametrize("case", [f"F{i:02}" for i in range(1, 7)])
def test_wp05_authorization(wp05_live, case, monkeypatch):
    from dataclasses import replace
    from cognitive_world.resolution import action_flow
    from cognitive_world.resolution.effect_updates import door_update
    session, _ = wp05_live
    runtime = session.runtime
    flow = runtime.agent_action_loop.action_resolution_flow
    original = action_flow._consume_close
    verified = []

    def check(active, proposal, attempt):
        if active is not flow:
            return original(active, proposal, attempt)
        if case in ("F01", "F02", "F03", "F04"):
            from copy import copy
            altered = (copy(proposal) if case == "F01" else None if case == "F02" else proposal)
            other_flow = replace(flow) if case == "F03" else flow
            other_attempt = attempt
            if case == "F04":
                other_attempt = type(attempt)(
                    attempt.attempt_id, attempt.agent_id, attempt.action_proposal_id,
                    attempt.action_type, ["other"], attempt.parameters, attempt.metadata,
                )
            with pytest.raises(PermissionError):
                original(other_flow, altered, other_attempt)
        duty = original(active, proposal, attempt)
        verified.append(duty)
        with pytest.raises(PermissionError):
            original(active, proposal, attempt)
        return duty

    monkeypatch.setattr(action_flow, "_consume_close", check)
    events = _wp05_open(session, case)
    _assert_maintenance_pair(session, events)
    duty, = verified
    event = events[1]
    assert duty.evidence_tag in event.metadata["physical_effect_provenance"][0]["verified_conditions"]
    if case == "F05":
        with pytest.raises(ValueError, match="changed"):
            door_update(event, runtime.context.world_state)
    if case == "F06":
        issuer = runtime.event_processor.action_expectations
        expected = issuer.store_for(duty.agent_id).get_memory(event.metadata["action_expectation_id"]).content
        assert expected.owner_id == duty.agent_id


@pytest.mark.parametrize("case", [f"G{i:02}" for i in range(1, 7)])
def test_wp05_cold_history(wp05_live, case, tmp_path, monkeypatch):
    session, trust = wp05_live
    manager = SaveManager(tmp_path / "saves", trust=trust, codec=scenario_snapshot_codec())
    prior = case not in ("G01", "G04")
    if prior:
        _assert_maintenance_pair(session, _wp05_open(session, "first"))
    if case == "G03":
        assert len(_wp05_open(session, "again")) == 1
    saved = manager.create_manual_save(runtime=session.runtime, cognition=session.cognition,
                                       memory_store=session.memory_store, agent_contexts=session.agent_contexts)
    restored = resume_saved_world(
        session.package, manager=SaveManager(manager.root, trust=trust, codec=scenario_snapshot_codec()),
        save_id=saved.save_id, timeline_id=saved.timeline_id, trust=trust,
        input_understanding_provider=CandidateInteractionInterpreter())
    try:
        context = restored.runtime.context
        assert restored.runtime.write_fence.session_id != session.runtime.write_fence.session_id
        prefix = session.runtime.context.event_history.get_events()
        assert context.event_history.get_events()[:len(prefix)] == prefix
        if case == "G03":
            assert context.world_state.environment == session.runtime.context.world_state.environment
            return
        if case == "G04":
            monkeypatch.setattr(type(context.event_history), "export_persisted_records", lambda self: ())
        if case == "G05":
            assert len(_wp05_open(session, "old-branch")) == 1
        records = _wp04_capture(restored, monkeypatch)
        events = _wp05_open(restored, "new-branch")
        result, = records
        if prior or case == "G04":
            assert len(events) == 1 and result.non_physical_source is not None
            assert result.attempt is result.event is None
            if case == "G06":
                assert result.proposal.runtime_write_permit.session_id == restored.runtime.write_fence.session_id
        else:
            _assert_maintenance_pair(restored, events)
    finally:
        restored.close()


@pytest.mark.parametrize("case", [f"H{i:02}" for i in range(1, 7)])
def test_wp05_bounded_product(wp05_live, case, monkeypatch):
    session, _ = wp05_live
    context = session.runtime.context
    records = _wp04_capture(session, monkeypatch)
    request, handle, parent = _wp03_action(session)
    child = _wp03_turn(session).downstream_event
    _assert_maintenance_pair(session, (parent, child))
    if case == "H01":
        assert session.player_tasks.submit_input(request) is handle
        assert len(records) == 1
    elif case == "H02":
        assert any(child.id in message.source_event_ids for message in
                   session.output.messages_for(context.player_session.player_id))
    elif case == "H03":
        assert any(child.id in receipt.event_ids for receipt in session.output.delivery_evidence()[0])
    elif case == "H04":
        assert any(o.has_trusted_provenance() and o.source_event_id == child.id
                   for o in context.observation_store.get_by_observer(context.player_session.controlled_agent_id))
    elif case == "H05":
        assert len(_wp05_open(session, "reopen")) == 1
        assert records[-1].non_physical_source and records[-1].event is None
    else:
        assert context.event_history.get_processing_status(child.id).name == "COMPLETE"
        assert session.runtime.event_processor.action_expectations.context is context


# Session Authority integration: retain real Host entry points and admission.
@pytest.fixture
def host_session_entry(tmp_path):
    package = WorldPackageCatalog(PACKAGES).package("clockwork-library")
    trust = HmacPersistenceTrust(b"session-host-integration-key" * 4)
    manager = SaveManager(tmp_path / "session-host", trust=trust,
                          codec=scenario_snapshot_codec())
    old = start_new_world(package, trust=trust)
    try:
        saved = manager.create_manual_save(runtime=old.runtime,
            cognition=old.cognition, memory_store=old.memory_store,
            agent_contexts=old.agent_contexts)
        old_binding = old.runtime.context.player_session
        old.runtime.invalidate_player_session(reason="leave_world")
    finally:
        old.close()
    def enter(entry, selected_package=None):
        selected_package = selected_package or package
        if entry == "new":
            return start_new_world(selected_package, trust=trust)
        return resume_saved_world(selected_package, manager=manager,
            save_id=saved.save_id, timeline_id=saved.timeline_id, trust=trust)
    return enter, package, manager, saved, old.runtime, old_binding


def _assert_host_session_authority(session, admissions):
    from cognitive_world.content.runtime import ScenarioRuntimeState
    from cognitive_world.runtime.context import PlayerSessionBinding
    runtime = session.runtime
    canonical, valid, suspended, pending = runtime.session_authority_snapshot()
    assert type(canonical) is PlayerSessionBinding
    assert canonical is runtime.context.player_session
    assert valid and suspended == frozenset() and not pending
    assert runtime._session_initialization == "complete"
    assert runtime._session_fence is runtime.write_fence
    assert runtime.write_fence._session_runtime is runtime
    assert runtime.event_processor.write_fence is runtime.write_fence
    assert runtime.agent_action_loop.write_fence is runtime.write_fence
    admission, target = admissions[0]
    assert target is runtime
    assert admission._runtime is runtime and admission._context is runtime.context
    assert admission._fence is runtime.write_fence
    assert admission._binding is canonical and admission._registry is runtime.context.agent_registry
    assert admission._used
    state, = (value for value in runtime.context.world_state.facts.values()
              if type(value) is ScenarioRuntimeState)
    prefix = f"{state.world_id}:{state.instance_id}"
    assert canonical.controlled_agent_id == f"{prefix}:agent:{session.package.player_character_key}"
    actor = runtime.context.agent_registry.get(canonical.controlled_agent_id)
    assert actor.character_id == f"{prefix}:character:{session.package.player_character_key}"
    assert runtime.context.world_state.entities[actor.agent_id].id == actor.agent_id
    assert runtime.cognition_context_provider(actor).owner_id == actor.agent_id
    with runtime.write_fence.operation(), runtime.player_session_commit_scope(canonical, actor.agent_id):
        pass


@pytest.mark.parametrize("entry", ["new", "cold"])
def test_host_entry_establishes_exact_session_authority(monkeypatch, host_session_entry, entry):
    from cognitive_world.runtime.context import _PlayerSessionAdmission
    enter, _, manager, saved, old, old_binding = host_session_entry
    records = []
    consume = _PlayerSessionAdmission._consume
    def observe(admission, runtime):
        records.append((admission, runtime))
        return consume(admission, runtime)
    monkeypatch.setattr(_PlayerSessionAdmission, "_consume", observe)
    session = enter(entry)
    try:
        assert len(records) == 1
        _assert_host_session_authority(session, records)
        if entry == "cold":
            verified = manager.load_verified(saved.save_id, timeline_id=saved.timeline_id)
            roster = {item.agent_id: item.character_id for item in verified.expected_agents}
            actor_id = session.runtime.context.player_session.controlled_agent_id
            assert session.runtime.context.agent_registry.get(actor_id).character_id == roster[actor_id]
        assert session.runtime is not old
        assert session.runtime.context.player_session is not old_binding
        assert session.runtime.context.player_session.session_id != old_binding.session_id
        assert session.runtime.write_fence is not old.write_fence
        assert old.session_authority_snapshot()[1:] == (False, frozenset({old_binding.controlled_agent_id}), False)
        with pytest.raises(PermissionError):
            with old.write_fence.operation(), old.player_session_commit_scope(old_binding, old_binding.controlled_agent_id):
                pytest.fail("old qualification revived")
    finally:
        session.close()


class _HostInitializationInterrupt(BaseException):
    pass


@pytest.mark.parametrize("entry", ["new", "cold"])
@pytest.mark.parametrize("boundary", ["initialize", "admission"])
@pytest.mark.parametrize("error_type", [ValueError, _HostInitializationInterrupt])
def test_host_entry_failure_never_publishes_session(monkeypatch, host_session_entry, entry, boundary, error_type):
    from cognitive_world.runtime.context import _PlayerSessionAdmission
    from cognitive_world.runtime.runtime import SimulationRuntime
    from cognitive_world.runtime.cold_restore import ColdRuntimePublisher
    enter, _, manager, saved, old, _ = host_session_entry
    old_state = (old.session_authority_snapshot(), old.write_fence.restore_generation,
                 old.write_fence.frozen, old.running)
    before_save = manager.load_verified(saved.save_id, timeline_id=saved.timeline_id).world_checkpoint
    records, publications = [], []
    consume = _PlayerSessionAdmission._consume
    activate = ColdRuntimePublisher.activate
    original = error_type("host initialization failure")
    def observe_publish(publisher, stage):
        publications.append(stage.runtime)
        return activate(publisher, stage)
    monkeypatch.setattr(ColdRuntimePublisher, "activate", observe_publish)
    def observe(admission, runtime):
        records.append((admission, runtime))
        if boundary == "admission":
            runtime.write_fence.freeze_and_advance()
        return consume(admission, runtime)
    monkeypatch.setattr(_PlayerSessionAdmission, "_consume", observe)
    if boundary == "initialize":
        def fail(runtime):
            assert not runtime.session_authority_snapshot()[1]
            raise original
        monkeypatch.setattr(SimulationRuntime, "_initialize_runtime", fail)
    expected = error_type if boundary == "initialize" else PermissionError
    with pytest.raises(expected) as caught:
        enter(entry)
    if boundary == "initialize":
        assert caught.value is original
    admission, failed = records[0]
    assert len(records) == 1 and admission._used
    assert failed._session_initialization == "failed"
    assert not failed.session_authority_snapshot()[1] and not failed.running
    assert failed.write_fence._session_runtime is (failed if boundary == "initialize" else None)
    assert publications == []
    with pytest.raises(PermissionError):
        consume(admission, failed)
    with pytest.raises(PermissionError):
        failed.__post_init__(admission)
    with pytest.raises(PermissionError):
        with failed.write_fence.operation(), failed.player_session_commit_scope(
                failed.context.player_session, failed.context.player_session.controlled_agent_id):
            pytest.fail("failed Runtime became eligible")
    assert (old.session_authority_snapshot(), old.write_fence.restore_generation,
            old.write_fence.frozen, old.running) == old_state
    assert manager.load_verified(saved.save_id, timeline_id=saved.timeline_id).world_checkpoint == before_save


def test_cold_host_rejects_player_identity_before_admission(monkeypatch, host_session_entry):
    from dataclasses import replace
    from cognitive_world.runtime.context import _PlayerSessionAdmission
    from cognitive_world.runtime.cold_restore import ColdRuntimePublisher
    enter, package, manager, saved, old, _ = host_session_entry
    verified = manager.load_verified(saved.save_id, timeline_id=saved.timeline_id)
    old_state = (old.session_authority_snapshot(), old.write_fence.restore_generation,
                 old.write_fence.frozen, old.running)
    consumed, published = [], []
    consume, activate = _PlayerSessionAdmission._consume, ColdRuntimePublisher.activate
    def observe(admission, runtime):
        consumed.append(runtime)
        return consume(admission, runtime)
    def publication(publisher, stage):
        published.append(stage.runtime)
        return activate(publisher, stage)
    monkeypatch.setattr(_PlayerSessionAdmission, "_consume", observe)
    monkeypatch.setattr(ColdRuntimePublisher, "activate", publication)
    wrong = replace(package, player_character_key="not-in-the-signed-roster")
    with pytest.raises(PermissionError, match="saved player identity"):
        enter("cold", wrong)
    assert consumed == [] and published == []
    assert (old.session_authority_snapshot(), old.write_fence.restore_generation,
            old.write_fence.frozen, old.running) == old_state
    assert manager.load_verified(saved.save_id, timeline_id=saved.timeline_id).world_checkpoint == verified.world_checkpoint