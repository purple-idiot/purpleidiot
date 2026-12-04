"""Tests for the local Studio workspace persistence and character lifecycle."""

import tempfile
import unittest
from pathlib import Path

from idiot.studio.workspace import StudioWorkspace


class StudioWorkspaceTests(unittest.TestCase):
    def test_character_profiles_and_history_survive_reopening(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "studio-project"
            workspace = StudioWorkspace(root)

            created = workspace.create_character({
                "name": "Mira",
                "description": "A cartographer",
                "appearance": "Weathered indigo coat",
                "role": "Explorer",
            })
            character_id = created["character_id"]
            self.assertEqual(created["character_name"], "Mira")
            self.assertEqual(created["versions"], [1])
            self.assertEqual(workspace.project_payload()["active_character_id"], character_id)

            proposal = workspace.propose(character_id, {
                "appearance": "Weathered indigo coat with silver stitching",
                "personality": "Patient and observant",
            })
            preview = workspace.preview(proposal["proposal_id"])
            self.assertTrue(preview["profile"]["appearance"].endswith("silver stitching"))
            self.assertEqual(workspace.controller.refresh().profile["personality"], "")

            accepted = workspace.accept(proposal["proposal_id"])
            self.assertEqual(accepted["revision"], 2)
            self.assertEqual(accepted["versions"], [1, 2])

            reopened = StudioWorkspace(root)
            loaded = reopened.open_character(character_id)
            self.assertEqual(loaded["profile"]["personality"], "Patient and observant")
            self.assertEqual(loaded["versions"], [1, 2])

            restored = reopened.restore(character_id, 1)
            self.assertEqual(restored["revision"], 3)
            self.assertEqual(restored["profile"]["appearance"], "Weathered indigo coat")
            self.assertEqual(restored["versions"], [1, 2, 3])

            reopened_again = StudioWorkspace(root)
            final_snapshot = reopened_again.open_character(character_id)
            self.assertEqual(final_snapshot["revision"], 3)
            self.assertEqual(final_snapshot["profile"]["personality"], "")


if __name__ == "__main__":
    unittest.main()
