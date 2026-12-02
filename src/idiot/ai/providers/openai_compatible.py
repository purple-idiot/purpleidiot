import json
import math
import os
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from ...exceptions import ProviderMalformedResponseError, provider_connection_error, provider_http_error
from ..contracts import (
    StructuredGenerationRequest,
    StructuredGenerationResponse,
    ToolCall,
    ToolCallingRequest,
    ToolCallingResponse,
    TextGenerationRequest,
    TextGenerationResponse,
    thaw_json_value,
)


class OpenAICompatibleProvider:
    def __init__(
        self,
        model,
        *,
        api_key=None,
        api_key_env="OPENAI_API_KEY",
        base_url="https://api.openai.com/v1",
        name="openai-compatible",
        timeout=60,
        structured_output_mode="json_schema",
        structured_output_strict=False,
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
            raise ValueError("base_url must be an HTTP(S) URL without credentials, query or fragment")
        if (
            isinstance(timeout, bool)
            or not isinstance(timeout, (int, float))
            or not math.isfinite(timeout)
            or timeout <= 0
        ):
            raise ValueError("timeout must be a finite positive number")

        self.name = name.strip()
        self.model = model.strip()
        self.api_key = api_key if api_key is not None else os.getenv(api_key_env)
        self.base_url = base_url.rstrip("/")
        if structured_output_mode not in ("json_schema", "json_object"):
            raise ValueError("structured_output_mode must be 'json_schema' or 'json_object'")
        if not isinstance(structured_output_strict, bool):
            raise TypeError("structured_output_strict must be a boolean")
        if structured_output_strict and structured_output_mode != "json_schema":
            raise ValueError("strict structured output requires json_schema mode")

        self.timeout = float(timeout)
        self.structured_output_mode = structured_output_mode
        self.structured_output_strict = structured_output_strict

    def generate_text(self, request):
        if not isinstance(request, TextGenerationRequest):
            raise TypeError("request must be a TextGenerationRequest")

        messages = []
        if request.system_prompt:
            messages.append({"role": "system", "content": request.system_prompt})
        messages.append({"role": "user", "content": request.prompt})
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": request.temperature,
        }
        if request.max_tokens is not None:
            payload["max_tokens"] = request.max_tokens

        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = "Bearer " + self.api_key
        http_request = Request(
            self.base_url + "/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
            method="POST",
        )

        try:
            with urlopen(http_request, timeout=self.timeout) as response:
                raw_response = response.read()
            result = json.loads(raw_response.decode("utf-8"))
        except HTTPError as exc:
            raise provider_http_error(exc.code, "AI provider") from exc
        except (URLError, TimeoutError, OSError) as exc:
            raise provider_connection_error(exc, "AI provider") from exc
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ProviderMalformedResponseError("AI provider returned invalid JSON or text encoding") from exc

        if not isinstance(result, dict):
            raise ProviderMalformedResponseError("AI provider response must be a JSON object")
        try:
            choices = result["choices"]
            first_choice = choices[0]
            message = first_choice["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderMalformedResponseError(
                "AI provider response did not contain a completion message"
            ) from exc

        if isinstance(message, list):
            text_parts = []
            for item in message:
                if not isinstance(item, dict):
                    raise ProviderMalformedResponseError("AI provider returned an invalid content part")
                if item.get("type") == "text":
                    part_text = item.get("text")
                    if not isinstance(part_text, str):
                        raise ProviderMalformedResponseError("AI provider returned an invalid text content part")
                    text_parts.append(part_text)
            message = "".join(text_parts)

        if not isinstance(message, str) or not message.strip():
            raise ProviderMalformedResponseError("AI provider returned empty or unsupported generated content")

        response_model = result.get("model", self.model)
        usage = result.get("usage", {})
        if response_model is not None and not isinstance(response_model, str):
            raise ProviderMalformedResponseError("AI provider returned an invalid model identifier")
        if not isinstance(usage, dict):
            raise ProviderMalformedResponseError("AI provider returned invalid usage metadata")

        return TextGenerationResponse(
            text=message,
            provider=self.name,
            model=response_model,
            usage=usage,
        )


    def generate_structured(self, request):
        if not isinstance(request, StructuredGenerationRequest):
            raise TypeError("request must be a StructuredGenerationRequest")

        instruction = (
            "Return exactly one valid JSON value matching the supplied JSON schema. "
            "Do not use markdown fences or add commentary."
        )
        if self.structured_output_mode == "json_object":
            instruction += (
                "\\n\\nJSON schema:\\n"
                + json.dumps(thaw_json_value(request.schema), ensure_ascii=False)
            )
        system_prompt = request.system_prompt
        if system_prompt:
            system_prompt = system_prompt.rstrip() + "\n\n" + instruction
        else:
            system_prompt = instruction
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": request.prompt},
        ]

        if self.structured_output_mode == "json_schema":
            response_format = {
                "type": "json_schema",
                "json_schema": {
                    "name": "structured_response",
                    "strict": self.structured_output_strict,
                    "schema": thaw_json_value(request.schema),
                },
            }
        else:
            response_format = {"type": "json_object"}

        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": request.temperature,
            "response_format": response_format,
        }
        if request.max_tokens is not None:
            payload["max_tokens"] = request.max_tokens

        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = "Bearer " + self.api_key
        http_request = Request(
            self.base_url + "/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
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
            raise ProviderMalformedResponseError(
                "AI provider returned HTTP {}".format(exc.code)
            ) from exc
        except (URLError, TimeoutError, OSError) as exc:
            raise ProviderMalformedResponseError("AI provider connection failed") from exc
        except (UnicodeDecodeError, ValueError) as exc:
            raise ProviderMalformedResponseError(
                "AI provider returned invalid JSON or text encoding"
            ) from exc

        if not isinstance(result, dict):
            raise ProviderMalformedResponseError("AI provider response must be a JSON object")
        try:
            choices = result["choices"]
            if not isinstance(choices, list) or len(choices) != 1:
                raise ProviderMalformedResponseError("AI provider must return exactly one completion choice")
            first_choice = choices[0]
            message_object = first_choice["message"]
            finish_reason = first_choice.get("finish_reason")
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderMalformedResponseError(
                "AI provider response did not contain a completion message"
            ) from exc
        if not isinstance(message_object, dict):
            raise ProviderMalformedResponseError("AI provider returned an invalid completion message")
        if message_object.get("refusal"):
            raise ProviderMalformedResponseError("AI provider refused the structured output request")
        if finish_reason in ("length", "content_filter"):
            raise ProviderMalformedResponseError(
                "AI provider did not complete the structured output response"
            )

        message = message_object.get("content")
        if isinstance(message, list):
            text_parts = []
            for item in message:
                if not isinstance(item, dict):
                    raise ProviderMalformedResponseError("AI provider returned an invalid content part")
                if item.get("type") == "text":
                    part_text = item.get("text")
                    if not isinstance(part_text, str):
                        raise ProviderMalformedResponseError(
                            "AI provider returned an invalid text content part"
                        )
                    text_parts.append(part_text)
            message = "".join(text_parts)
        if not isinstance(message, str) or not message.strip():
            raise ProviderMalformedResponseError(
                "AI provider returned empty or unsupported structured content"
            )

        try:
            value = json.loads(
                message,
                parse_constant=self._reject_json_constant,
                object_pairs_hook=self._reject_duplicate_json_keys,
            )
        except (json.JSONDecodeError, TypeError, ValueError) as exc:
            raise ProviderMalformedResponseError(
                "AI provider returned invalid structured JSON"
            ) from exc

        response_model = result.get("model", self.model)
        usage = result.get("usage", {})
        if response_model is not None and not isinstance(response_model, str):
            raise ProviderMalformedResponseError("AI provider returned an invalid model identifier")
        if not isinstance(usage, dict):
            raise ProviderMalformedResponseError("AI provider returned invalid usage metadata")

        return StructuredGenerationResponse(
            value=value,
            provider=self.name,
            model=response_model,
            usage=usage,
        )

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


    def generate_with_tools(self, request):
        if not isinstance(request, ToolCallingRequest):
            raise TypeError("request must be a ToolCallingRequest")

        messages = []
        for item in request.messages:
            if item.role == "assistant":
                message = {"role": "assistant", "content": item.content}
                if item.tool_calls:
                    message["tool_calls"] = [
                        {
                            "id": call.id,
                            "type": "function",
                            "function": {
                                "name": call.name,
                                "arguments": json.dumps(
                                    thaw_json_value(call.arguments),
                                    ensure_ascii=False,
                                ),
                            },
                        }
                        for call in item.tool_calls
                    ]
                messages.append(message)
            elif item.role == "tool":
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": item.tool_call_id,
                        "content": item.content,
                    }
                )
            else:
                messages.append({"role": item.role, "content": item.content})

        tools = [
            {
                "type": "function",
                "function": {
                    "name": tool.name,
                    "description": tool.description,
                    "parameters": thaw_json_value(tool.parameters),
                },
            }
            for tool in request.tools
        ]
        payload = {
            "model": self.model,
            "messages": messages,
            "tools": tools,
            "tool_choice": "auto",
            "temperature": request.temperature,
        }
        if request.max_tokens is not None:
            payload["max_tokens"] = request.max_tokens

        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = "Bearer " + self.api_key
        http_request = Request(
            self.base_url + "/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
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
            raise ProviderMalformedResponseError(
                "AI provider returned HTTP {}".format(exc.code)
            ) from exc
        except (URLError, TimeoutError, OSError) as exc:
            raise ProviderMalformedResponseError("AI provider connection failed") from exc
        except (UnicodeDecodeError, ValueError) as exc:
            raise ProviderMalformedResponseError(
                "AI provider returned invalid JSON or text encoding"
            ) from exc

        if not isinstance(result, dict):
            raise ProviderMalformedResponseError("AI provider response must be a JSON object")
        try:
            choices = result["choices"]
            if not isinstance(choices, list) or len(choices) != 1:
                raise ProviderMalformedResponseError("AI provider must return exactly one completion choice")
            first_choice = choices[0]
            message_object = first_choice["message"]
            finish_reason = first_choice.get("finish_reason")
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderMalformedResponseError(
                "AI provider response did not contain a completion message"
            ) from exc
        if not isinstance(message_object, dict):
            raise ProviderMalformedResponseError("AI provider returned an invalid completion message")
        if finish_reason in ("length", "content_filter"):
            raise ProviderMalformedResponseError(
                "AI provider did not complete the tool-calling response"
            )

        content = message_object.get("content")
        if content is not None and not isinstance(content, str):
            raise ProviderMalformedResponseError("AI provider returned invalid assistant content")
        refusal = message_object.get("refusal")
        raw_calls = message_object.get("tool_calls", [])
        if not isinstance(raw_calls, list):
            raise ProviderMalformedResponseError("AI provider returned an invalid tool_calls collection")
        if refusal and raw_calls:
            raise ProviderMalformedResponseError("AI provider returned both a refusal and tool calls")
        if refusal and not content:
            content = refusal
        if refusal and not isinstance(content, str):
            raise ProviderMalformedResponseError("AI provider returned an invalid refusal")

        calls = []
        for raw_call in raw_calls:
            if not isinstance(raw_call, dict) or raw_call.get("type") != "function":
                raise ProviderMalformedResponseError("AI provider returned an invalid function tool call")
            function = raw_call.get("function")
            if not isinstance(function, dict):
                raise ProviderMalformedResponseError("AI provider returned an invalid function definition")
            call_id = raw_call.get("id")
            name = function.get("name")
            arguments_text = function.get("arguments")
            if not isinstance(arguments_text, str):
                raise ProviderMalformedResponseError("AI provider returned non-string tool arguments")
            try:
                arguments = json.loads(
                    arguments_text,
                    parse_constant=self._reject_json_constant,
                    object_pairs_hook=self._reject_duplicate_json_keys,
                )
            except (json.JSONDecodeError, TypeError, ValueError) as exc:
                raise ProviderMalformedResponseError(
                    "AI provider returned invalid JSON tool arguments"
                ) from exc
            if not isinstance(arguments, dict):
                raise ProviderMalformedResponseError("tool call arguments must decode to a JSON object")
            try:
                calls.append(ToolCall(call_id, name, arguments))
            except (TypeError, ValueError) as exc:
                raise ProviderMalformedResponseError("AI provider returned an invalid tool call") from exc

        response_model = result.get("model", self.model)
        usage = result.get("usage", {})
        if response_model is not None and not isinstance(response_model, str):
            raise ProviderMalformedResponseError("AI provider returned an invalid model identifier")
        if not isinstance(usage, dict):
            raise ProviderMalformedResponseError("AI provider returned invalid usage metadata")
        try:
            return ToolCallingResponse(
                provider=self.name,
                content=content,
                tool_calls=tuple(calls),
                finish_reason=finish_reason,
                model=response_model,
                usage=usage,
            )
        except (TypeError, ValueError) as exc:
            raise ProviderMalformedResponseError("AI provider returned an invalid tool-calling response") from exc
