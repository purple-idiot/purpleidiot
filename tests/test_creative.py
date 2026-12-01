import json
import unittest

import idiot
from idiot.ai import TextGenerationResponse
from idiot.creative import CreativeService, project_from_json, project_to_dict
from idiot.exceptions import ProviderNotConfiguredError


class FakeAI:
    def generate_text(self, prompt, **kwargs):
        return TextGenerationResponse(
            text="A carefully structured scene.",
            provider="test-provider",
            model="test-model",
        )


class FakeProvider:
    name = "fake"

    def generate_text(self, request):
        return TextGenerationResponse(
            text="A carefully structured scene.",
            provider=self.name,
            model="test-model",
        )


class CreativeTests(unittest.TestCase):
    def test_project_and_scene_management(self):
        service = CreativeService()
        project = service.create_project("The First Story")
        character = service.add_character(project, "Mira", "A railway engineer.")
        location = service.add_location(project, "Signal Room")
        scene = service.add_scene(
            project,
            "INT. SIGNAL ROOM - NIGHT",
            "Mira studies the control panel.",
            location_id=location.location_id,
            character_ids=(character.character_id,),
        )
        self.assertEqual(project.title, "The First Story")
        self.assertEqual(project.scenes, [scene])
        self.assertEqual(project.characters, [character])
        self.assertEqual(project.locations, [location])

    def test_scene_rejects_unknown_project_references(self):
        service = CreativeService()
        project = service.create_project("Reference Validation")
        with self.assertRaises(ValueError):
            service.add_scene(
                project,
                "EXT. PLATFORM - DAY",
                "An empty platform.",
                location_id="unknown-location",
            )

    def test_scene_drafting_uses_ai_service(self):
        service = CreativeService(FakeAI())
        project = service.create_project("The First Story")
        scene = service.draft_scene(project, "A quiet opening.", heading="Opening")
        self.assertEqual(scene.heading, "Opening")
        self.assertEqual(scene.content, "A carefully structured scene.")
        self.assertEqual(scene.metadata["provider"], "test-provider")

    def test_runtime_connects_creative_to_ai_module(self):
        runtime = idiot.create()
        runtime.modules.get("ai").service.register_provider(FakeProvider(), default=True)
        runtime.start()
        creative = runtime.modules.get("creative").service
        project = creative.create_project("Runtime Story")
        scene = creative.draft_scene(project, "A short opening.")
        self.assertEqual(scene.content, "A carefully structured scene.")
        runtime.stop()

    def test_scene_drafting_requires_configured_ai_provider(self):
        service = CreativeService(idiot.create().modules.get("ai").service)
        project = service.create_project("Unconfigured")
        with self.assertRaises(ProviderNotConfiguredError):
            service.draft_scene(project, "Write a scene.")

    def test_project_round_trip_preserves_ids_and_references(self):
        service = CreativeService()
        project = service.create_project("Round Trip")
        character = service.add_character(project, "Mira", "Engineer")
        location = service.add_location(project, "Signal Room")
        scene = service.add_scene(
            project, "INT. SIGNAL ROOM - NIGHT", "Mira enters.",
            location_id=location.location_id,
            character_ids=(character.character_id,),
        )
        restored = service.load_project(service.save_project(project))
        self.assertEqual(project_to_dict(restored), project_to_dict(project))
        self.assertEqual(restored.scenes[0].scene_id, scene.scene_id)
        self.assertEqual(restored.scenes[0].character_ids, (character.character_id,))

    def test_project_import_rejects_unknown_schema(self):
        with self.assertRaises(ValueError):
            project_from_json(json.dumps({"schema_version": 99, "project": {}}))

    def test_fountain_export_contains_title_and_scenes(self):
        service = CreativeService()
        project = service.create_project("Night Signal")
        service.add_scene(project, "INT. SIGNAL ROOM - NIGHT", "A light flickers.")
        screenplay = service.export_screenplay(project)
        self.assertIn("NIGHT SIGNAL", screenplay)
        self.assertIn("INT. SIGNAL ROOM - NIGHT", screenplay)
        self.assertTrue(screenplay.endswith("\n"))


if __name__ == "__main__":
    unittest.main()
