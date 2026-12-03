import unittest

from idiot.creative import (
    Character,
    CharacterNotFoundError,
    CharacterProfileStudio,
    CharacterRuntime,
    CharacterSessionError,
    CreativeProject,
)


class RecordingHost:
    def __init__(self):
        self.opened = []
        self.updated = []
        self.errors = []

    def on_character_session_opened(self, snapshot):
        self.opened.append(snapshot)

    def on_character_session_updated(self, snapshot):
        self.updated.append(snapshot)

    def on_character_runtime_error(self, error):
        self.errors.append(error)


class CharacterRuntimeServiceTests(unittest.TestCase):
    def setUp(self):
        self.project = CreativeProject(title="Gaalam", format="film")
        self.character = self.project.add_character(
            Character(name="Mira", appearance="Original", personality="Reserved")
        )
        self.studio = CharacterProfileStudio(self.project)
        self.host = RecordingHost()
        self.runtime = CharacterRuntime(
            self.project, studio=self.studio, host=self.host
        )

    def test_open_session_returns_canonical_snapshot_and_notifies_host(self):
        snapshot = self.runtime.open_session(self.character.character_id)
        self.assertEqual(snapshot.project_id, self.project.project_id)
        self.assertEqual(snapshot.character_id, self.character.character_id)
        self.assertEqual(snapshot.profile["appearance"], "Original")
        self.assertEqual(snapshot.revision, 1)
        self.assertEqual(self.host.opened, [snapshot])
        capabilities = {item.name: item for item in snapshot.capabilities}
        self.assertTrue(capabilities["profile_proposals"].available)
        self.assertFalse(capabilities["image_generation"].available)

    def test_unknown_character_does_not_open_a_session(self):
        with self.assertRaises(CharacterNotFoundError):
            self.runtime.open_session("missing-character")
        with self.assertRaises(CharacterSessionError):
            self.runtime.refresh_session()
        self.assertEqual(self.host.opened, [])

    def test_propose_preview_reject_and_refresh_preserve_canonical_profile(self):
        self.runtime.open_session(self.character.character_id)
        proposal = self.runtime.propose(appearance="Proposed")
        preview = self.runtime.preview(proposal.proposal_id)
        self.assertEqual(preview.appearance, "Proposed")
        self.assertEqual(self.project.characters[0].appearance, "Original")
        rejected = self.runtime.reject(proposal.proposal_id)
        self.assertEqual(rejected.proposals[0].status, "rejected")
        self.assertEqual(self.runtime.refresh_session().profile["appearance"], "Original")

    def test_accept_updates_canonical_profile_and_notifies_host(self):
        self.runtime.open_session(self.character.character_id)
        proposal = self.runtime.propose(appearance="Accepted")
        snapshot = self.runtime.accept(proposal.proposal_id)
        self.assertEqual(self.project.characters[0].appearance, "Accepted")
        self.assertEqual(snapshot.profile["appearance"], "Accepted")
        self.assertEqual(snapshot.revision, 2)
        self.assertEqual(snapshot.versions, (1, 2))
        self.assertEqual(len(self.host.updated), 1)

    def test_restore_creates_new_version_and_notifies_host(self):
        self.runtime.open_session(self.character.character_id)
        proposal = self.runtime.propose(appearance="Changed")
        self.runtime.accept(proposal.proposal_id)
        restored = self.runtime.restore(1)
        self.assertEqual(restored.profile["appearance"], "Original")
        self.assertEqual(restored.revision, 3)
        self.assertEqual(restored.versions, (1, 2, 3))
        self.assertEqual(len(self.host.updated), 2)

    def test_runtime_rejects_proposal_from_another_character_session(self):
        other = self.project.add_character(Character(name="Ravi"))
        self.runtime.open_session(self.character.character_id)
        proposal = self.studio.propose(other.character_id, appearance="Other")
        with self.assertRaises(CharacterSessionError):
            self.runtime.preview(proposal.proposal_id)
        self.assertEqual(self.project.characters[1].appearance, "")

    def test_runtime_requires_matching_studio_and_project(self):
        other_project = CreativeProject(title="Other")
        other_studio = CharacterProfileStudio(other_project)
        with self.assertRaises(TypeError):
            CharacterRuntime(self.project, studio=other_studio)

    def test_host_adapter_is_validated_by_protocol_shape(self):
        with self.assertRaisesRegex(TypeError, "CharacterHostAdapter"):
            CharacterRuntime(self.project, host=object())


if __name__ == "__main__":
    unittest.main()
