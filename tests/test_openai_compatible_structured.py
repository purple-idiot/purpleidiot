import json
import unittest
from urllib.error import HTTPError
from unittest.mock import patch

from idiot.ai import AIService, OpenAICompatibleProvider, StructuredGenerationRequest
from idiot.exceptions import ProviderRequestError


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload if isinstance(payload, bytes) else json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def read(self):
        return self.payload


SCHEMA = {
    "type": "object",
    "properties": {"answer": {"type": "integer"}},
    "required": ["answer"],
    "additionalProperties": False,
}


def completion(content, **kwargs):
    result = {
        "model": "structured-model",
        "choices": [{"finish_reason": "stop", "message": {"content": content}}],
        "usage": {"total_tokens": 9},
    }
    result.update(kwargs)
    return result


class OpenAICompatibleStructuredOutputTests(unittest.TestCase):
    def test_json_schema_request_and_response_mapping(self):
        provider = OpenAICompatibleProvider(
            "structured-model",
            api_key="test-secret",
            base_url="https://models.example/v1",
            structured_output_strict=True,
        )
        request = StructuredGenerationRequest(
            prompt="Calculate the answer",
            system_prompt="Be concise",
            schema=SCHEMA,
            temperature=0.2,
            max_tokens=64,
        )
        with patch(
            "idiot.ai.providers.openai_compatible.urlopen",
            return_value=FakeResponse(completion('{"answer": 42}')),
        ) as open_url:
            response = provider.generate_structured(request)

        sent = open_url.call_args.args[0]
        payload = json.loads(sent.data.decode("utf-8"))
        self.assertEqual(sent.full_url, "https://models.example/v1/chat/completions")
        self.assertEqual(sent.headers["Authorization"], "Bearer test-secret")
        self.assertEqual(payload["response_format"]["type"], "json_schema")
        self.assertTrue(payload["response_format"]["json_schema"]["strict"])
        self.assertEqual(payload["response_format"]["json_schema"]["schema"], SCHEMA)
        self.assertIn("Be concise", payload["messages"][0]["content"])
        self.assertIn("JSON", payload["messages"][0]["content"])
        self.assertEqual(payload["max_tokens"], 64)
        self.assertEqual(response.value["answer"], 42)
        self.assertEqual(response.provider, "openai-compatible")
        self.assertEqual(response.model, "structured-model")
        self.assertEqual(response.usage["total_tokens"], 9)

    def test_json_object_mode_sends_json_instruction_and_format(self):
        provider = OpenAICompatibleProvider(
            "local-model",
            structured_output_mode="json_object",
            base_url="http://127.0.0.1:1234/v1",
        )
        with patch(
            "idiot.ai.providers.openai_compatible.urlopen",
            return_value=FakeResponse(completion('{"answer": 7}')),
        ) as open_url:
            response = provider.generate_structured(
                StructuredGenerationRequest(prompt="Return seven", schema=SCHEMA)
            )
        payload = json.loads(open_url.call_args.args[0].data.decode("utf-8"))
        self.assertEqual(payload["response_format"], {"type": "json_object"})
        self.assertIn("JSON", payload["messages"][0]["content"])
        self.assertIn(json.dumps(SCHEMA), payload["messages"][0]["content"])
        self.assertEqual(response.value["answer"], 7)
        self.assertNotIn("Authorization", open_url.call_args.args[0].headers)

    def test_ai_service_validates_provider_result_locally(self):
        service = AIService()
        service.register_provider(OpenAICompatibleProvider("model"), default=True)
        with patch(
            "idiot.ai.providers.openai_compatible.urlopen",
            return_value=FakeResponse(completion('{"answer": 42}')),
        ):
            result = service.generate_structured("Return answer", schema=SCHEMA)
        self.assertEqual(result.value["answer"], 42)

    def test_invalid_json_content_is_rejected(self):
        provider = OpenAICompatibleProvider("model")
        invalid = (
            "not-json",
            '{"answer": 42} trailing commentary',
            '\x60\x60\x60json\\n{"answer": 42}\\n\x60\x60\x60',
            '{"answer": NaN}',
            '{"answer": Infinity}',
            '{"answer": 1, "answer": 2}',
        )
        for content in invalid:
            with self.subTest(content=content):
                with patch(
                    "idiot.ai.providers.openai_compatible.urlopen",
                    return_value=FakeResponse(completion(content)),
                ):
                    with self.assertRaisesRegex(ProviderRequestError, "invalid structured JSON"):
                        provider.generate_structured(
                            StructuredGenerationRequest(prompt="test", schema=SCHEMA)
                        )

    def test_refusal_and_incomplete_responses_fail_closed(self):
        provider = OpenAICompatibleProvider("model")
        payloads = (
            {
                "choices": [{
                    "finish_reason": "stop",
                    "message": {"content": None, "refusal": "not allowed"},
                }]
            },
            {
                "choices": [{
                    "finish_reason": "length",
                    "message": {"content": '{"answer":'},
                }]
            },
            {
                "choices": [{
                    "finish_reason": "content_filter",
                    "message": {"content": '{"answer": 1}'},
                }]
            },
        )
        for payload in payloads:
            with self.subTest(payload=payload):
                with patch(
                    "idiot.ai.providers.openai_compatible.urlopen",
                    return_value=FakeResponse(payload),
                ):
                    with self.assertRaises(ProviderRequestError):
                        provider.generate_structured(
                            StructuredGenerationRequest(prompt="test", schema=SCHEMA)
                        )

    def test_malformed_response_and_metadata_are_rejected(self):
        provider = OpenAICompatibleProvider("model")
        payloads = (
            {"choices": []},
            {"choices": [{"message": {"content": '{"answer": 1}'}}], "model": 42},
            {"choices": [{"message": {"content": '{"answer": 1}'}}], "usage": []},
            {"choices": [{"message": {"content": [{"type": "text", "text": 4}]}}]},
        )
        for payload in payloads:
            with self.subTest(payload=payload):
                with patch(
                    "idiot.ai.providers.openai_compatible.urlopen",
                    return_value=FakeResponse(payload),
                ):
                    with self.assertRaises(ProviderRequestError):
                        provider.generate_structured(
                            StructuredGenerationRequest(prompt="test", schema=SCHEMA)
                        )

    def test_multiple_completion_choices_are_rejected(self):
        provider = OpenAICompatibleProvider("model")
        payload = completion('{"answer": 42}')
        payload["choices"].append(payload["choices"][0])
        with patch(
            "idiot.ai.providers.openai_compatible.urlopen",
            return_value=FakeResponse(payload),
        ):
            with self.assertRaisesRegex(ProviderRequestError, "exactly one completion choice"):
                provider.generate_structured(
                    StructuredGenerationRequest(prompt="test", schema=SCHEMA)
                )

    def test_http_errors_are_normalized(self):
        provider = OpenAICompatibleProvider("model")
        error = HTTPError("https://example.test", 400, "bad request", hdrs=None, fp=None)
        with patch("idiot.ai.providers.openai_compatible.urlopen", side_effect=error):
            with self.assertRaisesRegex(ProviderRequestError, "HTTP 400"):
                provider.generate_structured(
                    StructuredGenerationRequest(prompt="test", schema=SCHEMA)
                )

    def test_structured_mode_configuration_is_validated(self):
        invalid = (
            {"structured_output_mode": "unknown"},
            {"structured_output_mode": "json_object", "structured_output_strict": True},
            {"structured_output_strict": 1},
        )
        for kwargs in invalid:
            with self.subTest(kwargs=kwargs):
                with self.assertRaises((TypeError, ValueError)):
                    OpenAICompatibleProvider("model", **kwargs)

    def test_request_type_is_checked(self):
        with self.assertRaises(TypeError):
            OpenAICompatibleProvider("model").generate_structured("not a request")


if __name__ == "__main__":
    unittest.main()
