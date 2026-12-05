import unittest

from idiot.ai import (
    AIService,
    GeneratedImage,
    ImageGenerationRequest,
    ImageGenerationResponse,
    ImageGenerationService,
)
from idiot.exceptions import ProviderCapabilityError, ProviderNotConfiguredError


PNG = b"\x89PNG\r\n\x1a\n" + b"test-image"


class FakeImageProvider:
    name = "fake-images"

    supports_reference_images = True

    def __init__(self, response=None):
        self.response = response
        self.last_request = None

    def generate_image(self, request):
        self.last_request = request
        if self.response is not None:
            return self.response
        return ImageGenerationResponse(
            images=tuple(GeneratedImage(PNG, "image/png", 64, 64) for _ in range(request.count)),
            provider=self.name,
            model=request.model or "fake-model",
        )


class ImageGenerationContractTests(unittest.TestCase):
    def test_request_validates_prompt_and_bounds(self):
        for prompt in ("", "  ", None):
            with self.subTest(prompt=prompt), self.assertRaises(ValueError):
                ImageGenerationRequest(prompt=prompt)
        for kwargs in ({"count": 0}, {"count": 5}, {"count": True},
                       {"width": 0}, {"height": 4097}, {"width": True}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                ImageGenerationRequest(prompt="portrait", **kwargs)

    def test_request_metadata_is_deeply_immutable(self):
        metadata = {"context": {"scene": "night"}}
        request = ImageGenerationRequest(prompt="portrait", metadata=metadata)
        metadata["context"]["scene"] = "day"
        self.assertEqual(request.metadata["context"]["scene"], "night")
        with self.assertRaises(TypeError):
            request.metadata["context"]["scene"] = "changed"

    def test_generated_image_checks_mime_and_signature(self):
        image = GeneratedImage(PNG, "image/png", 100, 200)
        self.assertEqual(image.mime_type, "image/png")
        with self.assertRaises(ValueError):
            GeneratedImage(b"not-an-image", "image/png")
        with self.assertRaises(ValueError):
            GeneratedImage(PNG, "image/gif")
        with self.assertRaises(ValueError):
            GeneratedImage(PNG, "image/png", width=0)

    def test_response_requires_valid_images_and_provider(self):
        with self.assertRaises(ValueError):
            ImageGenerationResponse(images=[], provider="fake")
        with self.assertRaises(TypeError):
            ImageGenerationResponse(images=[b"raw"], provider="fake")
        with self.assertRaises(ValueError):
            ImageGenerationResponse(images=[GeneratedImage(PNG, "image/png")], provider=" ")

    def test_service_requires_explicit_image_provider(self):
        with self.assertRaises(ProviderNotConfiguredError):
            ImageGenerationService().generate("portrait")

    def test_service_registers_provider_and_generates(self):
        service = ImageGenerationService()
        provider = FakeImageProvider()
        service.register_provider(provider)
        response = service.generate("portrait", count=2, width=64, height=64)
        self.assertEqual(service.provider_names, ("fake-images",))
        self.assertEqual(service.default_provider, "fake-images")
        self.assertEqual(len(response.images), 2)
        self.assertEqual(provider.last_request.width, 64)

    def test_service_rejects_provider_returning_wrong_count(self):
        provider = FakeImageProvider(ImageGenerationResponse(
            images=(GeneratedImage(PNG, "image/png"),), provider="fake-images"
        ))
        service = ImageGenerationService()
        service.register_provider(provider)
        with self.assertRaisesRegex(ValueError, "returned 1 images for a request of 2"):
            service.generate("portrait", count=2)

    def test_service_rejects_oversized_response(self):
        service = ImageGenerationService(max_response_bytes=8)
        service.register_provider(FakeImageProvider())
        with self.assertRaisesRegex(ValueError, "byte limit"):
            service.generate("portrait")

    def test_reference_images_are_bounded_and_immutable(self):
        from idiot.ai import ImageGenerationReference
        reference = ImageGenerationReference(PNG, "image/png")
        request = ImageGenerationRequest(prompt="variation", reference_images=[reference])
        self.assertEqual(request.reference_images, (reference,))
        with self.assertRaises(ValueError):
            ImageGenerationRequest(
                prompt="variation",
                reference_images=[reference] * 5,
            )
        with self.assertRaises(ValueError):
            ImageGenerationReference(b"not-png", "image/png")

    def test_service_requires_explicit_reference_image_capability(self):
        class NoReferenceProvider(FakeImageProvider):
            supports_reference_images = False
        service = ImageGenerationService()
        service.register_provider(NoReferenceProvider())
        from idiot.ai import ImageGenerationReference
        with self.assertRaisesRegex(ProviderCapabilityError, "does not support reference-image conditioning"):
            service.generate(
                "variation",
                reference_images=[ImageGenerationReference(PNG, "image/png")],
            )
        self.assertIsNone(service._providers.get("fake-images").last_request)

    def test_service_rejects_non_response(self):
        class InvalidProvider:
            name = "invalid"
            def generate_image(self, request):
                return [PNG]
        service = ImageGenerationService()
        service.register_provider(InvalidProvider())
        with self.assertRaises(TypeError):
            service.generate("portrait")

    def test_unknown_provider_is_rejected(self):
        with self.assertRaises(ProviderNotConfiguredError):
            ImageGenerationService().use_provider("missing")

    def test_ai_service_exposes_separate_image_service(self):
        ai = AIService()
        provider = FakeImageProvider()
        ai.images.register_provider(provider)
        result = ai.images.generate("portrait")
        self.assertEqual(result.provider, "fake-images")


if __name__ == "__main__":
    unittest.main()
