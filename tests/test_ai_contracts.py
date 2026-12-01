import unittest

from idiot.ai import TextGenerationRequest, TextGenerationResponse


class TextGenerationContractTests(unittest.TestCase):
    def test_request_validates_prompt_and_system_prompt(self):
        for prompt in ("", "  ", None):
            with self.subTest(prompt=prompt):
                with self.assertRaises(ValueError):
                    TextGenerationRequest(prompt=prompt)
        with self.assertRaises(TypeError):
            TextGenerationRequest(prompt="Hello", system_prompt=42)

    def test_request_validates_temperature(self):
        for value in (-0.1, 2.1, float("nan"), float("inf"), True, "0.5"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    TextGenerationRequest(prompt="Hello", temperature=value)

    def test_request_validates_max_tokens(self):
        for value in (0, -1, 1.5, True, "10"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    TextGenerationRequest(prompt="Hello", max_tokens=value)

    def test_request_metadata_must_be_a_mapping_and_is_immutable(self):
        with self.assertRaises(TypeError):
            TextGenerationRequest(prompt="Hello", metadata=["not", "a", "mapping"])
        request = TextGenerationRequest(prompt="Hello", metadata={"source": "test"})
        with self.assertRaises(TypeError):
            request.metadata["source"] = "changed"

    def test_response_validates_fields_and_usage(self):
        for kwargs in (
            {"text": "", "provider": "test"},
            {"text": "ok", "provider": ""},
            {"text": "ok", "provider": "test", "model": 42},
            {"text": "ok", "provider": "test", "usage": []},
        ):
            with self.subTest(kwargs=kwargs):
                with self.assertRaises((TypeError, ValueError)):
                    TextGenerationResponse(**kwargs)

    def test_response_usage_is_immutable(self):
        response = TextGenerationResponse(
            text="ok",
            provider="test",
            usage={"total_tokens": 2},
        )
        with self.assertRaises(TypeError):
            response.usage["total_tokens"] = 3


if __name__ == "__main__":
    unittest.main()
