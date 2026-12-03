import json
import tempfile
import unittest
from unittest import mock
from pathlib import Path

from idiot.creative import (
    Character,
    CharacterProfileStudio,
    CharacterProposalError,
    CreativeProject,
)


class CharacterProfileStudioTests(unittest.TestCase):
    def setUp(self):
        self.project = CreativeProject(title="Gaalam", format="film")
        self.character = self.project.add_character(
            Character(name="Mira", appearance="Original look", personality="Reserved")
        )

    def test_preview_does_not_mutate_canonical_character(self):
        studio = CharacterProfileStudio(self.project)
        proposal = studio.propose(
            self.character.character_id,
            appearance="Raincoat and short hair",
            personality="Decisive",
        )
        preview = studio.preview(proposal.proposal_id)
        self.assertEqual(preview.appearance, "Raincoat and short hair")
        self.assertEqual(preview.personality, "Decisive")
        self.assertEqual(self.project.characters[0].appearance, "Original look")

    def test_accept_updates_character_and_creates_version(self):
        studio = CharacterProfileStudio(self.project)
        proposal = studio.propose(self.character.character_id, appearance="New look")
        accepted = studio.accept(proposal.proposal_id)
        self.assertEqual(self.project.characters[0].appearance, "New look")
        self.assertEqual(accepted.appearance, "New look")
        self.assertEqual([v.version for v in studio.list_versions(self.character.character_id)], [1, 2])

    def test_reject_leaves_canonical_character_unchanged(self):
        studio = CharacterProfileStudio(self.project)
        proposal = studio.propose(self.character.character_id, appearance="Rejected look")
        rejected = studio.reject(proposal.proposal_id)
        self.assertEqual(rejected.status, "rejected")
        self.assertEqual(self.project.characters[0].appearance, "Original look")

    def test_stale_proposal_cannot_overwrite_newer_accepted_change(self):
        studio = CharacterProfileStudio(self.project)
        first = studio.propose(self.character.character_id, appearance="First")
        stale = studio.propose(self.character.character_id, appearance="Second")
        studio.accept(first.proposal_id)
        with self.assertRaisesRegex(CharacterProposalError, "stale"):
            studio.accept(stale.proposal_id)
        self.assertEqual(self.project.characters[0].appearance, "First")

    def test_restore_creates_a_new_version_without_erasing_history(self):
        studio = CharacterProfileStudio(self.project)
        proposal = studio.propose(self.character.character_id, appearance="Changed")
        studio.accept(proposal.proposal_id)
        restored = studio.restore(self.character.character_id, 1)
        self.assertEqual(restored.appearance, "Original look")
        versions = studio.list_versions(self.character.character_id)
        self.assertEqual([v.version for v in versions], [1, 2, 3])
        self.assertEqual(versions[-1].source, "restore")

    def test_state_persists_proposals_and_versions(self):
        with tempfile.TemporaryDirectory() as temporary:
            state = Path(temporary) / "character-studio.json"
            studio = CharacterProfileStudio(self.project, state_path=state)
            proposal = studio.propose(self.character.character_id, appearance="Saved proposal")
            studio.accept(proposal.proposal_id)

            reopened = CharacterProfileStudio(self.project, state_path=state)
            versions = reopened.list_versions(self.character.character_id)
            self.assertEqual([v.version for v in versions], [1, 2])
            self.assertEqual(versions[-1].profile["appearance"], "Saved proposal")

    def test_out_of_band_canonical_edit_is_not_silently_overwritten(self):
        studio = CharacterProfileStudio(self.project)
        proposal = studio.propose(self.character.character_id, appearance="Proposal")
        self.project.characters[0] = Character(
            name="Mira",
            character_id=self.character.character_id,
            appearance="External edit",
            personality="Reserved",
        )
        with self.assertRaisesRegex(CharacterProposalError, "changed outside"):
            studio.accept(proposal.proposal_id)
        self.assertEqual(self.project.characters[0].appearance, "External edit")

    def test_unknown_fields_and_non_string_values_are_rejected(self):
        studio = CharacterProfileStudio(self.project)
        with self.assertRaises(CharacterProposalError):
            studio.propose(self.character.character_id, image_url="https://example.invalid")
        with self.assertRaises(TypeError):
            studio.propose(self.character.character_id, appearance=None)

    def test_state_file_cannot_be_opened_for_another_project(self):
        with tempfile.TemporaryDirectory() as temporary:
            state = Path(temporary) / "character-studio.json"
            CharacterProfileStudio(self.project, state_path=state)
            other = CreativeProject(title="Different film")
            other.add_character(Character(
                name="Mira", character_id=self.character.character_id
            ))
            with self.assertRaisesRegex(CharacterProposalError, "does not match"):
                CharacterProfileStudio(other, state_path=state)


    def test_accept_rolls_back_all_in_memory_changes_when_persistence_fails(self):
        studio = CharacterProfileStudio(self.project)
        proposal = studio.propose(self.character.character_id, appearance="Not committed")
        before_versions = studio.list_versions(self.character.character_id)

        with mock.patch.object(studio, "_persist", side_effect=OSError("disk full")):
            with self.assertRaisesRegex(OSError, "disk full"):
                studio.accept(proposal.proposal_id)

        self.assertEqual(self.project.characters[0].appearance, "Original look")
        self.assertEqual(studio.list_versions(self.character.character_id), before_versions)
        self.assertEqual(studio._proposal(proposal.proposal_id).status, "pending")
        self.assertEqual(studio._revisions[self.character.character_id], 1)

    def test_restore_rolls_back_all_in_memory_changes_when_persistence_fails(self):
        studio = CharacterProfileStudio(self.project)
        proposal = studio.propose(self.character.character_id, appearance="Accepted look")
        studio.accept(proposal.proposal_id)
        before_versions = studio.list_versions(self.character.character_id)

        with mock.patch.object(studio, "_persist", side_effect=OSError("disk full")):
            with self.assertRaisesRegex(OSError, "disk full"):
                studio.restore(self.character.character_id, 1)

        self.assertEqual(self.project.characters[0].appearance, "Accepted look")
        self.assertEqual(studio.list_versions(self.character.character_id), before_versions)
        self.assertEqual(studio._revisions[self.character.character_id], 2)


    def test_state_rejects_boolean_revision_values(self):
        with tempfile.TemporaryDirectory() as temporary:
            state = Path(temporary) / "character-studio.json"
            CharacterProfileStudio(self.project, state_path=state)
            payload = json.loads(state.read_text(encoding="utf-8"))
            payload["revisions"][self.character.character_id] = True
            state.write_text(json.dumps(payload), encoding="utf-8")

            with self.assertRaisesRegex(CharacterProposalError, "invalid structure"):
                CharacterProfileStudio(self.project, state_path=state)

    def test_state_rejects_history_that_disagrees_with_canonical_profile(self):
        with tempfile.TemporaryDirectory() as temporary:
            state = Path(temporary) / "character-studio.json"
            CharacterProfileStudio(self.project, state_path=state)
            self.project.characters[0] = Character(
                name="Mira",
                character_id=self.character.character_id,
                appearance="Changed outside studio",
                personality="Reserved",
            )

            with self.assertRaisesRegex(CharacterProposalError, "invalid structure"):
                CharacterProfileStudio(self.project, state_path=state)

    def test_new_project_characters_receive_a_baseline_when_state_reopens(self):
        with tempfile.TemporaryDirectory() as temporary:
            state = Path(temporary) / "character-studio.json"
            CharacterProfileStudio(self.project, state_path=state)
            added = self.project.add_character(Character(name="Ravi"))

            reopened = CharacterProfileStudio(self.project, state_path=state)
            versions = reopened.list_versions(added.character_id)
            self.assertEqual([version.version for version in versions], [1])
            self.assertEqual(versions[0].source, "baseline")


if __name__ == "__main__":
    unittest.main()
