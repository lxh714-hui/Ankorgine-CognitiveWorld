"""Real consumed social experience; matched decision inputs and real execution."""
from dataclasses import replace
import pytest
from cognitive_world.examples.social_room import (
    SocialRoom, RoomDefinition, PrivateExperienceBeliefPolicy, enable_private_experience_choices,
)
from cognitive_world.core.persistence import HmacPersistenceTrust
from cognitive_world.cognition.runtime import CognitionState
from cognitive_world.decision.context import DecisionContext
from cognitive_world.decision.autonomous import DeterministicSituationAssessmentPolicy
from cognitive_world.memory.social_experience import SOCIAL_MEMORY_TYPE


def scene_with_experience(claim, **changes):
    scene = SocialRoom(trust=HmacPersistenceTrust(b"fixed-social-slice-trust-material"),
                      definition=replace(RoomDefinition(), testimony_value=claim, **changes))
    scene.social.policy = PrivateExperienceBeliefPolicy(scene.definition,
        personalities=scene.cognition.personality_store.get_all())
    goals = scene.cognition.goal_store.get_all()
    scene.advance(speak=True)
    assert scene.cognition.goal_store.get_all() == goals
    enable_private_experience_choices(scene, reference_epsilon=10)
    return scene


def decision_context(scene):
    owner = scene.definition.receiver
    return DecisionContext(cognition_state=CognitionState(owner),
        personality=scene.cognition.get_personality(owner),
        beliefs=(scene.cognition.get_belief("light:" + owner),),
        goals=tuple(scene.cognition.goal_store.get(owner)))


def test_real_experiences_change_belief_scores_with_identical_choices():
    supported, contradicted = scene_with_experience(True), scene_with_experience(False)
    contexts = [decision_context(s) for s in (supported, contradicted)]
    candidates = []
    proposals = []
    for scene, context in zip((supported, contradicted), contexts):
        situation = DeterministicSituationAssessmentPolicy().assess(context)
        candidates.append(scene.runtime.agent_decision.candidate_policy.generate(situation))
        proposals.append(scene.runtime.agent_decision.propose_from_candidates(context, candidates[-1]))
        memories = [m for m in scene.memory.get_all_memories() if m.type == SOCIAL_MEMORY_TYPE]
        assert len(memories) == 1 and memories[0].owner_id == scene.definition.receiver
        assert scene.cognition.get_belief("light:" + scene.definition.receiver).source_refs == [memories[0].id]
    assert candidates[0] == candidates[1]
    assert contexts[0].goals == contexts[1].goals
    assert contexts[0].personality == contexts[1].personality
    assert supported.runtime.context.world_state.environment == contradicted.runtime.context.world_state.environment
    assert [p.metadata["selected_candidate_id"] for p in proposals] == ["choice-open", "choice-wait"]
    for proposal in proposals:
        assert any(dict(item["factors"])["subjective_belief_alignment"] > 0 for item in proposal.metadata["decision_trace"])


def test_selected_open_with_high_epsilon_cannot_create_missing_key():
    scene = scene_with_experience(True, key_available=False)
    world = scene.runtime.context.world_state
    before = (world.entities, world.locations, world.relationships, world.environment)
    turn = scene.advance()[0]
    assert turn.failure_type is None
    assert turn.execution.proposal.metadata["selected_candidate_id"] == "choice-open"
    assert turn.execution.attempt is not None
    assert turn.execution.resolution.confirmed and not turn.execution.resolution.success
    assert (world.entities, world.locations, world.relationships, world.environment) == before


def test_host_epsilon_validation():
    scene = SocialRoom(trust=HmacPersistenceTrust(b"fixed-social-slice-trust-material"))
    with pytest.raises(ValueError):
        enable_private_experience_choices(scene, reference_epsilon=-1)
