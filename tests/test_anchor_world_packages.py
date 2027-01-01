"""Bundled world data goes through the existing content preflight."""

import json
import shutil
from pathlib import Path

import pytest

from anchor_desktop.engine import BundledWorldCatalogGateway, FeatureUnavailable
from anchor_desktop.world_packages import WorldPackageCatalog
from cognitive_world.content.pipeline import ContentRegistry, ContentValidator
from cognitive_world.safety.governance import UniversalSafetyGovernance


PACKAGES = Path(__file__).parents[1] / "src" / "anchor_desktop" / "worlds"


def test_one_default_gray_domain_world_and_legacy_package_validate_without_core_scene_rules():
    catalog = WorldPackageCatalog(PACKAGES)
    worlds = catalog.list_worlds()
    assert len(worlds) == 1
    assert worlds[0].title == "灰域之外"
    assert worlds[0].world_id == "rain-harbor"  # Stable save identity.
    assert catalog.package("rain-harbor").english_title == "Gray Domain Beyond"
    assert catalog.legacy_worlds()[0].world_id == "clockwork-library"
    assert catalog.package("clockwork-library").listed is False
    assert len({world.world_id for world in worlds}) == len(worlds)
    for world in worlds:
        package = catalog.package(world.world_id)
        registry = ContentRegistry(ContentValidator(UniversalSafetyGovernance()))
        registry.register(package.proposal)
        scenario = registry.scenario(package.scenario_template_id)
        assert package.player_character_key in {key for key, _, _ in scenario.characters}
        assert world.speaker_line == "" and world.narration == ""
        assert world.known_events == () and world.public_rules == ()


def test_catalog_does_not_expose_unverified_saves():
    gateway = BundledWorldCatalogGateway(PACKAGES)
    for world in gateway.list_worlds():
        assert gateway.read_world_projection(world.world_id) == world
        assert gateway.list_saves(world.world_id) == ()
        with pytest.raises(FeatureUnavailable, match="尚无可恢复"):
            gateway.read_world_projection(world.world_id, "unverified-save")


def test_invalid_package_is_rejected_before_any_runtime_can_start(tmp_path):
    folder = tmp_path / "clockwork-library"
    shutil.copytree(PACKAGES / "clockwork-library", folder)
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    manifest["player_character_key"] = "absent-player"
    (folder / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValueError, match="player key is absent"):
        WorldPackageCatalog(tmp_path)


def _wp05_content():
    return json.loads((PACKAGES / "rain-harbor" / "content.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("case", range(1, 7), ids=[f"A{i:02}" for i in range(1, 7)])
def test_wp05_schema(case):
    from cognitive_world.content.llm import parse_generation_proposal
    raw = _wp05_content()
    duty = raw["scenarios"][0]["duties"][0]
    actor = raw["characters"][1]

    def validate(data):
        parsed = parse_generation_proposal(json.dumps(data, ensure_ascii=False))
        ContentValidator(UniversalSafetyGovernance()).validate(parsed)
        return parsed

    if case == 1:
        scenario, = validate(raw).scenarios
        assert scenario.duties[0].goal_ref == actor["goals"][0]["local_id"]
    elif case == 2:
        legacy = WorldPackageCatalog(PACKAGES).package("clockwork-library")
        assert all(not s.duties for s in legacy.proposal.scenarios)
        assert all(not c.goal_keys for c in legacy.proposal.characters)
    elif case == 3:
        actor["goals"][0]["description"] = "Watch the entrance"
        actor["goals"].insert(0, {"local_id": "other", "description": "Observe"})
        parsed = validate(raw)
        assert parsed.characters[1].goal_keys[1] == parsed.scenarios[0].duties[0].goal_ref
    else:
        for field, value in {
            4: [("assignee_ref", "absent"), ("assignee_ref", "traveler")],
            5: [("subject_ref", "pier/station-passage"), ("subject_ref", "missing/x"),
                ("desired_state", {"predicate": "door_open", "value": 0})],
            6: [("force", True), ("desired_state", {"predicate": "door_open", "value": True})],
        }[case]:
            data = _wp05_content()
            data["scenarios"][0]["duties"][0][field] = value
            with pytest.raises(ValueError):
                validate(data)
        if case == 6:
            raw["scenarios"][0]["duties"].append(duty)
            with pytest.raises(ValueError):
                validate(raw)


@pytest.mark.parametrize("case", range(1, 7), ids=[f"B{i:02}" for i in range(1, 7)])
def test_wp05_binding_is_data_driven(case):
    from dataclasses import replace
    from anchor_desktop.host import start_new_world
    from cognitive_world.content.llm import parse_generation_proposal
    from cognitive_world.content.models import KeepClosed
    from cognitive_world.core.persistence import HmacPersistenceTrust

    raw = _wp05_content()
    scenario = raw["scenarios"][0]
    duty = scenario["duties"][0]
    if case == 2:
        scenario["characters"][1][0] = duty["assignee_ref"] = "warden"
    elif case == 3:
        raw["locations"][0]["mechanisms"][0]["local_id"] = "hatch"
        duty["subject_ref"] = "pier/hatch"
    elif case == 4:
        raw["characters"][1]["goals"][0]["description"] = "A translated goal"
    elif case == 5:
        scenario["duties"] = []
    elif case == 6:
        doors = raw["locations"][0]["mechanisms"]
        doors.insert(0, dict(doors[0], local_id="decoy"))
    package = WorldPackageCatalog(PACKAGES).package("rain-harbor")
    package = replace(package, world_id="alternate" if case == 1 else package.world_id,
                      proposal=parse_generation_proposal(json.dumps(raw, ensure_ascii=False)))
    session = start_new_world(package, trust=HmacPersistenceTrust(b"wp05-fixture" * 4))
    try:
        context = session.runtime.context
        duties = [v for v in context.world_state.facts.values() if isinstance(v, KeepClosed)]
        if case == 5:
            assert not duties
            return
        assigned, = duties
        assert assigned.world_id == package.world_id
        assert assigned.agent_id.endswith(":agent:" + duty["assignee_ref"])
        assert assigned.agent_id != context.player_session.controlled_agent_id
        assert assigned.door_id.endswith(":mechanism:" + duty["subject_ref"])
        assert assigned.door_id in context.world_state.environment
        assert assigned.goal_id in context.agent_registry.get(assigned.agent_id).goal_ids
        assert assigned.goal_id.endswith(":key:" + duty["goal_ref"])
    finally:
        session.close()
