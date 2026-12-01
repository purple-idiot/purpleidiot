import unittest

import idiot
from idiot.ai import TextGenerationResponse
from idiot.creative import CreativeService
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
        scene = service.add_scene(project, "INT. STUDIO - DAY", "The story begins.")
        self.assertEqual(project.title, "The First Story")
        self.assertEqual(project.scenes, [scene])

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


if __name__ == "__main__":
    unittest.main()
