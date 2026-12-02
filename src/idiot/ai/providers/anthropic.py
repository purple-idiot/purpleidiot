import json
import math
import os
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from ...exceptions import (
    ProviderMalformedResponseError,
    provider_connection_error,
    provider_http_error,
)
from ..contracts import (
    StructuredGenerationRequest,
    StructuredGenerationResponse,
    TextGenerationRequest,
    TextGenerationResponse,
    ToolCall,
    ToolCallingRequest,
    ToolCallingResponse,
    thaw_json_value,
)


class AnthropicProvider:
    """Native Anthropic Messages API adapter for text generation."""

    def __init__(
        self,
        model,
        *,
        api_key=None,
        api_key_env="ANTHROPIC_API_KEY",
        base_url="https://api.anthropic.com",
        name="anthropic",
        timeout=60,
        api_version="2026-10-21",
        default_max_tokens=1024,
    ):
        if not isinstance(model, str) or not model.strip():
            raise ValueError("model must be a non-empty string")
        if not isinstance(name, str) or not name.strip():
            raise ValueError("provider name must be a non-empty string")
        if not isinstance(api_key_env, str) or not api_key_env.strip():
            raise ValueError("api_key_env must be a non-empty string")
        if api_key is not None and not isinstance(api_key, str):
            raise TypeError("api_key must be a string or None")
        if not isinstance(base_url, str) or not base_url.strip():
            raise ValueError("base_url must be a non-empty URL")
        parsed_url = urlsplit(base_url)
        if (
            parsed_url.scheme not in ("http", "https")
            or not parsed_url.netloc
            or parsed_url.username is not None
            or parsed_url.password is not None
            or parsed_url.query
            or parsed_url.fragment
        ):
            raise ValueError(
                "base_url must be an HTTP(S) URL without credentials, query or fragment"
            )
        if (
            isinstance(timeout, bool)
            or not isinstance(timeout, (int, float))
            or not math.isfinite(timeout)
            or timeout <= 0
        ):
            raise ValueError("timeout must be a finite positive number")
        if not isinstance(api_version, str) or not api_version.strip():
            raise ValueError("api_version must be a non-empty string")
        if (
            isinstance(default_max_tokens, bool)
            or not isinstance(default_max_tokens, int)
            or default_max_tokens < 1
        ):
            raise ValueError("default_max_tokens must be a positive integer")

        self.name = name.strip()
        self.model = model.strip()
        self.api_key = api_key if api_key is not None else os.getenv(api_key_env)
        self.base_url = base_url.rstrip("/")
        self.timeout = float(timeout)
        self.api_version = api_version.strip()
        self.default_max_tokens = default_max_tokens

    def generate_text(self, request):
        if not isinstance(request, TextGenerationRequest):
            raise TypeError("request must be a TextGenerationRequest")

        payload = {
            "model": self.model,
            "max_tokens": (
                request.max_tokens
                if request.max_tokens is not None
                else self.default_max_tokens
            ),
            "messages": [{"role": "user", "content": request.prompt}],
        }
        if request.system_prompt:
            payload["system"] = request.system_prompt

        # The shared contract retains a temperature field for provider portability.
        # Anthropic API version 2026-10-21 rejects sampling parameters, so this
        # adapter deliberately omits temperature rather than silently remapping it.
        headers = {
            "Content-Type": "application/json",
            "anthropic-version": self.api_version,
        }
        if self.api_key:
            headers["x-api-key"] = self.api_key

        http_request = Request(
            self.base_url + "/v1/messages",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers=headers,
            method="POST",
        )

        try:
            with urlopen(http_request, timeout=self.timeout) as response:
                raw_response = response.read()
            result = json.loads(
                raw_response.decode("utf-8"),
                parse_constant=self._reject_json_constant,
                object_pairs_hook=self._reject_duplicate_json_keys,
            )
        except HTTPError as exc:
            raise provider_http_error(exc.code, "Anthropic") from exc
        except (URLError, TimeoutError, OSError) as exc:
            raise provider_connection_error(exc, "Anthropic") from exc
        except (UnicodeDecodeError, ValueError) as exc:
            raise ProviderMalformedResponseError(
                "Anthropic returned invalid JSON or text encoding"
            ) from exc

        if not isinstance(result, dict):
            raise ProviderMalformedResponseError(
                "Anthropic response must be a JSON object"
            )
        if result.get("type") != "message" or result.get("role") != "assistant":
            raise ProviderMalformedResponseError(
                "Anthropic response did not contain an assistant message"
            )

        stop_reason = result.get("stop_reason")
        if stop_reason in (
            "max_tokens",
            "refusal",
            "pause_turn",
            "model_context_window_exceeded",
        ):
            raise ProviderMalformedResponseError(
                "Anthropic did not complete the text generation response"
            )
        if stop_reason not in ("end_turn", "stop_sequence"):
            raise ProviderMalformedResponseError(
                "Anthropic returned an unsupported or missing stop reason"
            )

        content = result.get("content")
        if not isinstance(content, list):
            raise ProviderMalformedResponseError(
                "Anthropic returned an invalid content collection"
            )
        text_parts = []
        for item in content:
            if not isinstance(item, dict):
                raise ProviderMalformedResponseError(
                    "Anthropic returned an invalid content block"
                )
            if item.get("type") == "text":
                part_text = item.get("text")
                if not isinstance(part_text, str):
                    raise ProviderMalformedResponseError(
                        "Anthropic returned an invalid text content block"
                    )
                text_parts.append(part_text)

        generated_text = "".join(text_parts)
        if not generated_text.strip():
            raise ProviderMalformedResponseError(
                "Anthropic returned empty or unsupported generated content"
            )

        response_model = result.get("model")
        usage = result.get("usage", {})
        if not isinstance(response_model, str) or not response_model.strip():
            raise ProviderMalformedResponseError(
                "Anthropic returned an invalid model identifier"
            )
        if not isinstance(usage, dict):
            raise ProviderMalformedResponseError(
                "Anthropic returned invalid usage metadata"
            )

        return TextGenerationResponse(
            text=generated_text,
            provider=self.name,
            model=response_model,
            usage=usage,
        )


    def generate_structured(self, request):
        if not isinstance(request, StructuredGenerationRequest):
            raise TypeError("request must be a StructuredGenerationRequest")

        payload = {
            "model": self.model,
            "max_tokens": (
                request.max_tokens
                if request.max_tokens is not None
                else self.default_max_tokens
            ),
            "messages": [{"role": "user", "content": request.prompt}],
            "output_config": {
                "format": {
                    "type": "json_schema",
                    "schema": thaw_json_value(request.schema),
                }
            },
        }
        if request.system_prompt:
            payload["system"] = request.system_prompt

        # API version 2026-10-21 does not accept sampling parameters.
        headers = {
            "Content-Type": "application/json",
            "anthropic-version": self.api_version,
        }
        if self.api_key:
            headers["x-api-key"] = self.api_key

        http_request = Request(
            self.base_url + "/v1/messages",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers=headers,
            method="POST",
        )

        try:
            with urlopen(http_request, timeout=self.timeout) as response:
                raw_response = response.read()
            result = json.loads(
                raw_response.decode("utf-8"),
                parse_constant=self._reject_json_constant,
                object_pairs_hook=self._reject_duplicate_json_keys,
            )
        except HTTPError as exc:
            raise provider_http_error(exc.code, "Anthropic") from exc
        except (URLError, TimeoutError, OSError) as exc:
            raise provider_connection_error(exc, "Anthropic") from exc
        except (UnicodeDecodeError, ValueError) as exc:
            raise ProviderMalformedResponseError(
                "Anthropic returned invalid JSON or text encoding"
            ) from exc

        if not isinstance(result, dict):
            raise ProviderMalformedResponseError(
                "Anthropic response must be a JSON object"
            )
        if result.get("type") != "message" or result.get("role") != "assistant":
            raise ProviderMalformedResponseError(
                "Anthropic response did not contain an assistant message"
            )

        stop_reason = result.get("stop_reason")
        if stop_reason in (
            "max_tokens",
            "refusal",
            "pause_turn",
            "model_context_window_exceeded",
        ):
            raise ProviderMalformedResponseError(
                "Anthropic did not complete the structured generation response"
            )
        if stop_reason not in ("end_turn", "stop_sequence"):
            raise ProviderMalformedResponseError(
                "Anthropic returned an unsupported or missing stop reason"
            )

        content = result.get("content")
        if not isinstance(content, list):
            raise ProviderMalformedResponseError(
                "Anthropic returned an invalid content collection"
            )
        text_parts = []
        for item in content:
            if not isinstance(item, dict):
                raise ProviderMalformedResponseError(
                    "Anthropic returned an invalid content block"
                )
            if item.get("type") == "text":
                part_text = item.get("text")
                if not isinstance(part_text, str):
                    raise ProviderMalformedResponseError(
                        "Anthropic returned an invalid text content block"
                    )
                text_parts.append(part_text)

        structured_text = "".join(text_parts)
        if not structured_text.strip():
            raise ProviderMalformedResponseError(
                "Anthropic returned empty or unsupported structured content"
            )
        try:
            value = json.loads(
                structured_text,
                parse_constant=self._reject_json_constant,
                object_pairs_hook=self._reject_duplicate_json_keys,
            )
        except (json.JSONDecodeError, TypeError, ValueError) as exc:
            raise ProviderMalformedResponseError(
                "Anthropic returned invalid structured JSON"
            ) from exc

        response_model = result.get("model")
        usage = result.get("usage", {})
        if not isinstance(response_model, str) or not response_model.strip():
            raise ProviderMalformedResponseError(
                "Anthropic returned an invalid model identifier"
            )
        if not isinstance(usage, dict):
            raise ProviderMalformedResponseError(
                "Anthropic returned invalid usage metadata"
            )

        return StructuredGenerationResponse(
            value=value,
            provider=self.name,
            model=response_model,
            usage=usage,
        )


    def generate_with_tools(self, request):
        if not isinstance(request, ToolCallingRequest):
            raise TypeError("request must be a ToolCallingRequest")

        system_parts = []
        messages = []
        for item in request.messages:
            if item.role == "system":
                system_parts.append(item.content)
            elif item.role == "user":
                messages.append({"role": "user", "content": item.content})
            elif item.role == "assistant":
                blocks = []
                if item.content and item.content.strip():
                    blocks.append({"type": "text", "text": item.content})
                for call in item.tool_calls:
                    blocks.append({
                        "type": "tool_use",
                        "id": call.id,
                        "name": call.name,
                        "input": thaw_json_value(call.arguments),
                    })
                messages.append({"role": "assistant", "content": blocks})
            elif item.role == "tool":
                tool_result = {
                    "type": "tool_result",
                    "tool_use_id": item.tool_call_id,
                    "content": item.content,
                }
                if (
                    messages
                    and messages[-1]["role"] == "user"
                    and isinstance(messages[-1]["content"], list)
                    and all(
                        block.get("type") == "tool_result"
                        for block in messages[-1]["content"]
                    )
                ):
                    messages[-1]["content"].append(tool_result)
                else:
                    messages.append({
                        "role": "user",
                        "content": [tool_result],
                    })

        payload = {
            "model": self.model,
            "max_tokens": (
                request.max_tokens
                if request.max_tokens is not None
                else self.default_max_tokens
            ),
            "messages": messages,
            "tools": [
                {
                    "name": tool.name,
                    "description": tool.description,
                    "input_schema": thaw_json_value(tool.parameters),
                }
                for tool in request.tools
            ],
            "tool_choice": {"type": "auto"},
        }
        if system_parts:
            payload["system"] = "\n\n".join(system_parts)

        # The shared contract retains temperature for provider portability.
        # API version 2026-10-21 does not accept sampling parameters.
        headers = {
            "Content-Type": "application/json",
            "anthropic-version": self.api_version,
        }
        if self.api_key:
            headers["x-api-key"] = self.api_key

        http_request = Request(
            self.base_url + "/v1/messages",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers=headers,
            method="POST",
        )

        try:
            with urlopen(http_request, timeout=self.timeout) as response:
                raw_response = response.read()
            result = json.loads(
                raw_response.decode("utf-8"),
                parse_constant=self._reject_json_constant,
                object_pairs_hook=self._reject_duplicate_json_keys,
            )
        except HTTPError as exc:
            raise provider_http_error(exc.code, "Anthropic") from exc
        except (URLError, TimeoutError, OSError) as exc:
            raise provider_connection_error(exc, "Anthropic") from exc
        except (UnicodeDecodeError, ValueError) as exc:
            raise ProviderMalformedResponseError(
                "Anthropic returned invalid JSON or text encoding"
            ) from exc

        if not isinstance(result, dict):
            raise ProviderMalformedResponseError(
                "Anthropic response must be a JSON object"
            )
        if result.get("type") != "message" or result.get("role") != "assistant":
            raise ProviderMalformedResponseError(
                "Anthropic response did not contain an assistant message"
            )

        stop_reason = result.get("stop_reason")
        if stop_reason in (
            "max_tokens",
            "refusal",
            "pause_turn",
            "model_context_window_exceeded",
        ):
            raise ProviderMalformedResponseError(
                "Anthropic did not complete the tool-calling response"
            )
        if stop_reason not in ("end_turn", "stop_sequence", "tool_use"):
            raise ProviderMalformedResponseError(
                "Anthropic returned an unsupported or missing stop reason"
            )

        content_blocks = result.get("content")
        if not isinstance(content_blocks, list):
            raise ProviderMalformedResponseError(
                "Anthropic returned an invalid content collection"
            )
        text_parts = []
        calls = []
        for item in content_blocks:
            if not isinstance(item, dict):
                raise ProviderMalformedResponseError(
                    "Anthropic returned an invalid content block"
                )
            block_type = item.get("type")
            if block_type == "text":
                part_text = item.get("text")
                if not isinstance(part_text, str):
                    raise ProviderMalformedResponseError(
                        "Anthropic returned an invalid text content block"
                    )
                text_parts.append(part_text)
            elif block_type == "tool_use":
                call_id = item.get("id")
                name = item.get("name")
                arguments = item.get("input")
                if not isinstance(arguments, dict):
                    raise ProviderMalformedResponseError(
                        "Anthropic returned non-object tool input"
                    )
                try:
                    calls.append(ToolCall(call_id, name, arguments))
                except (TypeError, ValueError) as exc:
                    raise ProviderMalformedResponseError(
                        "Anthropic returned an invalid tool-use block"
                    ) from exc

        if stop_reason == "tool_use" and not calls:
            raise ProviderMalformedResponseError(
                "Anthropic indicated tool use without a tool-use block"
            )
        if calls and stop_reason != "tool_use":
            raise ProviderMalformedResponseError(
                "Anthropic returned tool-use blocks with an inconsistent stop reason"
            )

        content = "".join(text_parts) if text_parts else None
        response_model = result.get("model")
        usage = result.get("usage", {})
        if not isinstance(response_model, str) or not response_model.strip():
            raise ProviderMalformedResponseError(
                "Anthropic returned an invalid model identifier"
            )
        if not isinstance(usage, dict):
            raise ProviderMalformedResponseError(
                "Anthropic returned invalid usage metadata"
            )
        try:
            return ToolCallingResponse(
                provider=self.name,
                content=content,
                tool_calls=tuple(calls),
                finish_reason=stop_reason,
                model=response_model,
                usage=usage,
            )
        except (TypeError, ValueError) as exc:
            raise ProviderMalformedResponseError(
                "Anthropic returned an invalid tool-calling response"
            ) from exc

    @staticmethod
    def _reject_json_constant(value):
        raise ValueError("non-standard JSON constant {!r}".format(value))

    @staticmethod
    def _reject_duplicate_json_keys(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate JSON object key")
            result[key] = value
        return result
