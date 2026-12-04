"""Tests for the local Studio workspace persistence and character lifecycle."""

from idiot.studio.workspace import StudioWorkspace


def test_studio_workspace_persists_character_profiles_and_history(tmp_path):
    root = tmp_path / "studio-project"
    workspace = StudioWorkspace(root)

    created = workspace.create_character({
        "name": "Mira",
        "description": "A cartographer",
        "appearance": "Weathered indigo coat",
        "role": "Explorer",
    })
    character_id = created["character_id"]
    assert created["character_name"] == "Mira"
    assert created["versions"] == [1]
    assert workspace.project_payload()["active_character_id"] == character_id

    proposal = workspace.propose(character_id, {
        "appearance": "Weathered indigo coat with silver stitching",
        "personality": "Patient and observant",
    })
    preview = workspace.preview(proposal["proposal_id"])
    assert preview["profile"]["appearance"].endswith("silver stitching")
    assert workspace.controller.refresh().profile["personality"] == ""

    accepted = workspace.accept(proposal["proposal_id"])
    assert accepted["revision"] == 2
    assert accepted["versions"] == [1, 2]

    reopened = StudioWorkspace(root)
    loaded = reopened.open_character(character_id)
    assert loaded["profile"]["personality"] == "Patient and observant"
    assert loaded["versions"] == [1, 2]

    restored = reopened.restore(character_id, 1)
    assert restored["revision"] == 3
    assert restored["profile"]["appearance"] == "Weathered indigo coat"
    assert restored["versions"] == [1, 2, 3]

    reopened_again = StudioWorkspace(root)
    final_snapshot = reopened_again.open_character(character_id)
    assert final_snapshot["revision"] == 3
    assert final_snapshot["profile"]["personality"] == ""
