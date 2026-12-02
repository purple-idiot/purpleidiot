import unittest

from idiot.ai import (
    AIService,
    BuiltinJSONSchemaValidator,
    StructuredGenerationRequest,
    StructuredGenerationResponse,
    TextGenerationResponse,
)
from idiot.exceptions import (
    ProviderCapabilityError,
    ProviderNotConfiguredError,
    StructuredOutputValidationError,
)


SCHEMA = {
    "type": "object",
    "properties": {
        "name": {"type": "string", "minLength": 1},
        "score": {"type": "number", "minimum": 0, "maximum": 10},
        "tags": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["name", "score"],
    "additionalProperties": False,
}


class StructuredProvider:
    name = "structured"

    def __init__(self, value=None):
        self.value = value if value is not None else {"name": "test", "score": 8}
        self.called = 0

    def generate_text(self, request):
        return TextGenerationResponse(text="legacy", provider=self.name)

    def generate_structured(self, request):
        self.called += 1
        return StructuredGenerationResponse(value=self.value, provider=self.name)


class TextOnlyProvider:
    name = "text-only"

    def generate_text(self, request):
        return TextGenerationResponse(text="legacy", provider=self.name)


class StructuredOutputTests(unittest.TestCase):
    def test_request_schema_is_recursively_immutable_and_defensively_copied(self):
        source = {"type": "object", "properties": {"name": {"type": "string"}}}
        request = StructuredGenerationRequest(prompt="test", schema=source)
        source["properties"]["name"]["type"] = "integer"
        self.assertEqual(request.schema["properties"]["name"]["type"], "string")
        with self.assertRaises(TypeError):
            request.schema["properties"]["name"]["type"] = "integer"

    def test_response_value_is_recursively_immutable(self):
        response = StructuredGenerationResponse(
            value={"items": [{"name": "one"}]}, provider="test"
        )
        with self.assertRaises(TypeError):
            response.value["items"][0]["name"] = "two"
        self.assertIsInstance(response.value["items"], tuple)

    def test_rejects_non_json_and_circular_schema_values(self):
        with self.assertRaises(StructuredOutputValidationError):
            StructuredGenerationRequest(prompt="test", schema={"x": object()})
        circular = {}
        circular["self"] = circular
        with self.assertRaises(StructuredOutputValidationError):
            StructuredGenerationRequest(prompt="test", schema=circular)

    def test_schema_validation_supports_documented_subset(self):
        validator = BuiltinJSONSchemaValidator()
        validator.validate({"name": "A", "score": 5, "tags": ["x"]}, SCHEMA)
        with self.assertRaises(StructuredOutputValidationError):
            validator.validate({"name": "", "score": 12}, SCHEMA)

    def test_unsupported_schema_keywords_fail_closed(self):
        validator = BuiltinJSONSchemaValidator()
        with self.assertRaises(StructuredOutputValidationError):
            validator.validate_schema({"type": "object", "$ref": "#/definitions/x"})

    def test_invalid_schema_fails_before_provider_call(self):
        provider = StructuredProvider()
        service = AIService()
        service.register_provider(provider, default=True)
        with self.assertRaises(StructuredOutputValidationError):
            service.generate_structured("test", schema={"type": "nonsense"})
        self.assertEqual(provider.called, 0)

    def test_unsupported_provider_capability_fails_before_generation(self):
        service = AIService()
        service.register_provider(TextOnlyProvider(), default=True)
        with self.assertRaises(ProviderCapabilityError):
            service.generate_structured("test", schema={"type": "object"})
        self.assertEqual(service.generate_text("test").text, "legacy")

    def test_valid_result_is_validated_and_returned_immutable(self):
        service = AIService()
        service.register_provider(StructuredProvider(), default=True)
        result = service.generate_structured("test", schema=SCHEMA)
        self.assertEqual(result.value["name"], "test")
        with self.assertRaises(TypeError):
            result.value["name"] = "changed"

    def test_invalid_result_is_rejected(self):
        service = AIService()
        service.register_provider(
            StructuredProvider({"name": "bad", "score": 99}), default=True
        )
        with self.assertRaises(StructuredOutputValidationError):
            service.generate_structured("test", schema=SCHEMA)

    def test_schema_types_and_enum_values_preserve_json_type_semantics(self):
        validator = BuiltinJSONSchemaValidator()
        for schema in ({"type": None}, {"type": ["string", "null"]}):
            with self.subTest(schema=schema):
                with self.assertRaises(StructuredOutputValidationError):
                    validator.validate_schema(schema)
        with self.assertRaises(StructuredOutputValidationError):
            validator.validate(True, {"enum": [1]})

    def test_required_can_name_a_property_without_a_property_schema(self):
        BuiltinJSONSchemaValidator().validate(
            {"present": "any JSON value"},
            {"type": "object", "required": ["present"]},
        )

    def test_missing_provider_is_reported(self):
        with self.assertRaises(ProviderNotConfiguredError):
            AIService().generate_structured("test", schema={"type": "object"})


if __name__ == "__main__":
    unittest.main()
