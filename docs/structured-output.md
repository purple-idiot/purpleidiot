# Structured output contracts

M23.2 adds an opt-in structured-output capability without changing text generation.

## Public contracts

- `StructuredGenerationRequest` contains prompt, optional system prompt, generation settings, metadata, and a JSON Schema object. The schema is recursively copied and frozen when the request is created.
- `StructuredGenerationResponse` contains a parsed JSON value plus provider, model, and usage metadata. The value is recursively frozen.
- `StructuredOutputProvider` is an optional capability protocol. A provider must still implement `TextGenerationProvider`; providers without `generate_structured` remain valid for text generation.
- `AIService.generate_structured(..., schema=...)` checks the selected provider's capability, validates the schema before provider invocation, then validates the returned value before exposing it.
- `StructuredOutputValidator` is injectable through `AIService(structured_output_validator=...)`.

Providers implementing `generate_structured` must return a `StructuredGenerationResponse` whose `value` is already parsed from exactly one JSON value. Provider adapters must reject malformed JSON, trailing prose, markdown fences, and non-standard constants such as NaN and Infinity. The service independently validates the parsed value against the request schema.

## Built-in JSON Schema subset

The default `BuiltinJSONSchemaValidator` uses only the Python standard library. It intentionally supports a bounded subset:

- Types: `object`, `array`, `string`, `integer`, `number`, `boolean`, and `null`.
- Object keywords: `properties`, `required`, and boolean `additionalProperties`.
- Array keyword: `items`.
- Value constraints: `enum` and `const`.
- String constraints: `minLength` and `maxLength`.
- Numeric constraints: `minimum` and `maximum`.
- Array constraints: `minItems` and `maxItems`.
- Object constraints: `minProperties` and `maxProperties`.

All other keywords, including `$ref`, `$defs`, `oneOf`, `anyOf`, `allOf`, pattern matching, formats, and schema composition, are rejected as unsupported. The validator does not claim full JSON Schema or JSON Schema Draft compatibility. Applications requiring broader dialect support can inject an adapter around a dedicated validator package; no third-party validator is installed or required by core.

Invalid schemas and schema mismatches raise `StructuredOutputValidationError`. A selected provider without structured-output support raises `ProviderCapabilityError` before its generation method is called. Structured output is not proof of factual correctness, user intent, or authorization.

## Example provider capability

```python
from idiot.ai import (
    AIService,
    StructuredGenerationResponse,
    TextGenerationResponse,
)

class LocalProvider:
    name = "local"

    def generate_text(self, request):
        return TextGenerationResponse(text="plain text", provider=self.name)

    def generate_structured(self, request):
        # Parse and reject invalid/trailing JSON in the provider adapter.
        parsed = {"title": "Example", "steps": ["one", "two"]}
        return StructuredGenerationResponse(value=parsed, provider=self.name)

ai = AIService()
ai.register_provider(LocalProvider(), default=True)
result = ai.generate_structured(
    "Create a short plan",
    schema={
        "type": "object",
        "properties": {
            "title": {"type": "string"},
            "steps": {"type": "array", "items": {"type": "string"}},
        },
        "required": ["title", "steps"],
        "additionalProperties": False,
    },
)
print(result.value["title"])
```


## OpenAI-compatible chat-completions adapter

The `OpenAICompatibleProvider` implements the optional structured-output capability using the chat-completions `response_format` field. The default mode is `json_schema`, with `strict=False` by default so endpoints can apply best-effort schema guidance while Purple Idiot still validates the returned value locally.

    from idiot.ai import OpenAICompatibleProvider

    provider = OpenAICompatibleProvider(
        model="your-model",
        structured_output_mode="json_schema",
        structured_output_strict=True,
    )

Set `structured_output_strict=True` only when the selected model and endpoint support strict Structured Outputs and the supplied schema meets that endpoint's strict-schema requirements. For older or more limited OpenAI-compatible servers, use `structured_output_mode="json_object"`; this asks for valid JSON but does not constrain the model to the schema, so local validation remains essential. Strictness is never inferred from a model name and unsupported endpoint behavior is surfaced as `ProviderRequestError`.

The adapter parses exactly one JSON value. It rejects markdown fences, trailing commentary, duplicate object keys, NaN/Infinity constants, empty content, refusals, and incomplete length/content-filter responses. The parsed value is returned in `StructuredGenerationResponse`; `AIService.generate_structured()` then applies the configured local schema validator. Existing `generate_text()` request and response behavior is unchanged.

OpenAI's Chat Completions API distinguishes JSON mode (`json_object`, valid JSON without schema adherence) from Structured Outputs (`json_schema`, schema-constrained output when supported). See the [Chat Completions response-format reference](https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create) and [Structured Outputs guide](https://developers.openai.com/api/docs/guides/structured-outputs?api-mode=chat). OpenAI-compatible local servers may support only one of these modes or neither.
