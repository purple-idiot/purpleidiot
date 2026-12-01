import unittest

import idiot
from idiot.ai import AIService, TextGenerationResponse
from idiot.exceptions import DuplicateProviderError, ProviderNotConfiguredError


class FakeProvider:
    name = "fake"

    def generate_text(self, request):
        return TextGenerationResponse(
            text="Generated content",
            provider=self.name,
            model="fake-model",
        )


class AITests(unittest.TestCase):
    def test_provider_registration_and_generation(self):
        service = AIService()
        service.register_provider(FakeProvider(), default=True)
        response = service.generate_text("Create a concept")
        self.assertEqual(response.text, "Generated content")
        self.assertEqual(response.provider, "fake")

    def test_generation_requires_a_provider(self):
        with self.assertRaises(ProviderNotConfiguredError):
            AIService().generate_text("Create a concept")

    def test_provider_can_be_selected(self):
        service = AIService()
        service.register_provider(FakeProvider())
        self.assertEqual(service.use_provider("fake").default_provider, "fake")

    def test_duplicate_provider_is_rejected(self):
        service = AIService()
        service.register_provider(FakeProvider())
        with self.assertRaises(DuplicateProviderError):
            service.register_provider(FakeProvider())

    def test_runtime_provider_registry_is_shared_with_ai(self):
        runtime = idiot.create()
        runtime.providers.register(FakeProvider())
        runtime.start()
        response = runtime.modules.get("ai").service.generate_text("Use shared registry")
        self.assertEqual(response.provider, "fake")
        runtime.stop()


if __name__ == "__main__":
    unittest.main()
