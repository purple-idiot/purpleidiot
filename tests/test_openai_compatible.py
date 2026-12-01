import json
import unittest
from unittest.mock import patch

from idiot.ai import OpenAICompatibleProvider, TextGenerationRequest
from idiot.exceptions import ProviderRequestError


class FakeResponse:
    def __init__(self, payload):
        self.payload = json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def read(self):
        return self.payload


class OpenAICompatibleProviderTests(unittest.TestCase):
    def test_request_and_response_mapping(self):
        response_payload = {
            "model": "test-model",
            "choices": [{"message": {"content": "Generated result"}}],
            "usage": {"total_tokens": 12},
        }
        provider = OpenAICompatibleProvider(
            "test-model",
            api_key="test-secret",
            base_url="https://models.example/v1",
        )
        request = TextGenerationRequest(
            prompt="Create a short concept",
            system_prompt="Be concise",
            temperature=0.2,
            max_tokens=64,
        )
        with patch(
            "idiot.ai.providers.openai_compatible.urlopen",
            return_value=FakeResponse(response_payload),
        ) as open_url:
            result = provider.generate_text(request)
        sent = open_url.call_args.args[0]
        payload = json.loads(sent.data.decode("utf-8"))
        self.assertEqual(sent.full_url, "https://models.example/v1/chat/completions")
        self.assertEqual(sent.headers["Authorization"], "Bearer test-secret")
        self.assertEqual(payload["messages"][0]["role"], "system")
        self.assertEqual(payload["max_tokens"], 64)
        self.assertEqual(result.text, "Generated result")
        self.assertEqual(result.usage["total_tokens"], 12)

    def test_local_endpoint_can_omit_api_key(self):
        provider = OpenAICompatibleProvider(
            "local-model",
            base_url="http://127.0.0.1:1234/v1",
        )
        with patch(
            "idiot.ai.providers.openai_compatible.urlopen",
            return_value=FakeResponse({
                "choices": [{"message": {"content": "Local result"}}]
            }),
        ) as open_url:
            result = provider.generate_text(TextGenerationRequest("Hello"))
        sent = open_url.call_args.args[0]
        self.assertNotIn("Authorization", sent.headers)
        self.assertEqual(result.text, "Local result")

    def test_invalid_provider_response_is_rejected(self):
        provider = OpenAICompatibleProvider("test-model")
        with patch(
            "idiot.ai.providers.openai_compatible.urlopen",
            return_value=FakeResponse({"choices": []}),
        ):
            with self.assertRaises(ProviderRequestError):
                provider.generate_text(TextGenerationRequest("Hello"))


if __name__ == "__main__":
    unittest.main()
