"""HTTP integration tests for Character Studio visual proposals."""
import io
import tempfile
import unittest

from fastapi.testclient import TestClient
from PIL import Image

from idiot.ai import AIService, GeneratedImage, ImageGenerationResponse
from idiot.studio.server import create_app


def png_bytes():
    stream = io.BytesIO()
    Image.new("RGB", (18, 26), (60, 110, 160)).save(stream, format="PNG")
    return stream.getvalue()


class FakeImageProvider:
    name = "studio-test-images"
    supports_reference_images = True

    def __init__(self):
        self.requests = []

    def generate_image(self, request):
        self.requests.append(request)
        return ImageGenerationResponse(
            images=tuple(
                GeneratedImage(png_bytes(), "image/png", 18, 26)
                for _ in range(request.count)
            ),
            provider=self.name,
            model=request.model or "test-model",
        )


class StudioVisualProposalApiTests(unittest.TestCase):
    def test_create_preview_approve_and_list_visual_proposal(self):
        ai = AIService()
        ai.images.register_provider(FakeImageProvider())
        with tempfile.TemporaryDirectory() as directory:
            client = TestClient(create_app(directory, ai_service=ai))
            created = client.post("/api/characters", json={"name": "Mira"})
            self.assertEqual(created.status_code, 200)
            character_id = created.json()["character_id"]

            response = client.post(
                "/api/characters/{}/visual-proposals".format(character_id),
                json={"brief": "A restrained cinematic portrait", "count": 1},
            )
            self.assertEqual(response.status_code, 200)
            proposal = response.json()
            self.assertEqual(proposal["status"], "ready")
            self.assertEqual(proposal["provider"], "studio-test-images")
            candidate = proposal["candidates"][0]

            preview = client.get(
                "/api/visual-candidates/{}/preview".format(candidate["candidate_id"])
            )
            self.assertEqual(preview.status_code, 200)
            self.assertEqual(preview.headers["content-type"], "image/png")
            self.assertEqual(preview.content, png_bytes())
            self.assertEqual(preview.headers["cache-control"], "no-store")

            approved = client.post(
                "/api/visual-proposals/{}/candidates/{}/approve".format(
                    proposal["proposal_id"], candidate["candidate_id"]
                )
            )
            self.assertEqual(approved.status_code, 200)
            self.assertEqual(approved.json()["character_id"], character_id)
            self.assertEqual(approved.json()["purpose"], "character_reference")
            approved_preview = client.get(
                "/api/visual-candidates/{}/preview".format(candidate["candidate_id"])
            )
            self.assertEqual(approved_preview.status_code, 200)
            self.assertEqual(approved_preview.content, png_bytes())

            variation = client.post(
                "/api/characters/{}/visual-proposals".format(character_id),
                json={
                    "brief": "Same character, new lighting",
                    "source_candidate_id": candidate["candidate_id"],
                },
            )
            self.assertEqual(variation.status_code, 200)
            self.assertEqual(variation.json()["source_candidate_id"], candidate["candidate_id"])
            self.assertEqual(ai.images._providers.get("studio-test-images").requests[-1].reference_images[0].content, png_bytes())

            listed = client.get(
                "/api/characters/{}/visual-proposals".format(character_id)
            )
            self.assertEqual(listed.status_code, 200)
            self.assertEqual(listed.json()[0]["status"], "accepted")
            self.assertEqual(listed.json()[0]["candidates"][0]["status"], "approved")

            cleanup = client.post("/api/visual-proposals/cleanup")
            self.assertEqual(cleanup.status_code, 200)
            self.assertEqual(cleanup.json(), {"expired_candidate_ids": []})


if __name__ == "__main__":
    unittest.main()
