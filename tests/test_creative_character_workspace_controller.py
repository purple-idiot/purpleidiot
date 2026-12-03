import unittest

from idiot.creative import Character, CharacterRuntime, CharacterWorkspaceController, CreativeProject, CreativeService


class RecordingHost:
    def __init__(self):
        self.opened = []
        self.updated = []

    def on_character_session_opened(self, snapshot):
        self.opened.append(snapshot)

    def on_character_session_updated(self, snapshot):
        self.updated.append(snapshot)

    def on_character_runtime_error(self, error):
        pass


class CharacterWorkspaceControllerTests(unittest.TestCase):
    def setUp(self):
        self.project = CreativeProject(title="Gaalam", format="film")
        self.service = CreativeService()
        self.host = RecordingHost()
        self.runtime = CharacterRuntime(self.project, host=self.host)
        self.controller = CharacterWorkspaceController(self.project, self.service, self.runtime)

    def test_create_character_automatically_opens_host_session(self):
        snapshot = self.controller.create_character("Mira", appearance="Original", personality="Reserved")
        self.assertEqual(len(self.project.characters), 1)
        self.assertEqual(snapshot.character_id, self.project.characters[0].character_id)
        self.assertEqual(snapshot.profile["appearance"], "Original")
        self.assertEqual(self.host.opened, [snapshot])

    def test_open_existing_character_activates_host_session(self):
        character = self.project.add_character(Character(name="Ravi"))
        snapshot = self.controller.open_character(character.character_id)
        self.assertEqual(snapshot.character_id, character.character_id)
        self.assertEqual(self.host.opened, [snapshot])

    def test_proposal_lifecycle_is_delegated_to_runtime(self):
        opened = self.controller.create_character("Mira", appearance="Original")
        proposal = self.controller.propose(appearance="Changed")
        preview = self.controller.preview(proposal.proposal_id)
        self.assertEqual(preview.appearance, "Changed")
        self.assertEqual(self.project.characters[0].appearance, "Original")
        accepted = self.controller.accept(proposal.proposal_id)
        self.assertEqual(accepted.profile["appearance"], "Changed")
        self.assertEqual(len(self.host.updated), 1)
        self.assertEqual(self.controller.refresh().revision, opened.revision + 1)

    def test_reject_does_not_change_canonical_profile(self):
        self.controller.create_character("Mira", appearance="Original")
        proposal = self.controller.propose(appearance="Rejected")
        snapshot = self.controller.reject(proposal.proposal_id)
        self.assertEqual(snapshot.profile["appearance"], "Original")
        self.assertEqual(self.project.characters[0].appearance, "Original")

    def test_controller_requires_runtime_for_same_project(self):
        other = CreativeProject(title="Other")
        with self.assertRaisesRegex(ValueError, "controller project"):
            CharacterWorkspaceController(self.project, self.service, CharacterRuntime(other))


if __name__ == "__main__":
    unittest.main()
