import math
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, Optional, Protocol, Tuple

from ..exceptions import StructuredOutputValidationError


def freeze_json_value(value, *, _seen=None):
    """Return a recursively immutable copy of a JSON-compatible value."""
    if _seen is None:
        _seen = set()
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("JSON numbers must be finite")
        return value
    identity = id(value)
    if identity in _seen:
        raise ValueError("JSON values must not contain circular references")
    if isinstance(value, Mapping):
        _seen.add(identity)
        try:
            frozen = {}
            for key, item in value.items():
                if not isinstance(key, str):
                    raise TypeError("JSON object keys must be strings")
                frozen[key] = freeze_json_value(item, _seen=_seen)
            return MappingProxyType(frozen)
        finally:
            _seen.remove(identity)
    if isinstance(value, (list, tuple)):
        _seen.add(identity)
        try:
            return tuple(freeze_json_value(item, _seen=_seen) for item in value)
        finally:
            _seen.remove(identity)
    raise TypeError("value must contain only JSON-compatible types")


def thaw_json_value(value):
    """Return a mutable JSON-compatible copy of an immutable JSON value."""
    if isinstance(value, Mapping):
        return {key: thaw_json_value(item) for key, item in value.items()}
    if isinstance(value, tuple):
        return [thaw_json_value(item) for item in value]
    return value


@dataclass(frozen=True)
class TextGenerationRequest:
    prompt: str
    system_prompt: Optional[str] = None
    temperature: float = 0.7
    max_tokens: Optional[int] = None
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        if not isinstance(self.prompt, str) or not self.prompt.strip():
            raise ValueError("prompt must be a non-empty string")
        if self.system_prompt is not None and not isinstance(self.system_prompt, str):
            raise TypeError("system_prompt must be a string or None")
        if (
            isinstance(self.temperature, bool)
            or not isinstance(self.temperature, (int, float))
            or not math.isfinite(self.temperature)
            or not 0.0 <= self.temperature <= 2.0
        ):
            raise ValueError("temperature must be a finite number between 0.0 and 2.0")
        if self.max_tokens is not None and (
            isinstance(self.max_tokens, bool)
            or not isinstance(self.max_tokens, int)
            or self.max_tokens < 1
        ):
            raise ValueError("max_tokens must be a positive integer")
        if not isinstance(self.metadata, Mapping):
            raise TypeError("metadata must be a mapping")
        object.__setattr__(self, "metadata", MappingProxyType(dict(self.metadata)))


@dataclass(frozen=True)
class TextGenerationResponse:
    text: str
    provider: str
    model: Optional[str] = None
    usage: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        if not isinstance(self.text, str) or not self.text.strip():
            raise ValueError("response text must be a non-empty string")
        if not isinstance(self.provider, str) or not self.provider.strip():
            raise ValueError("provider must be a non-empty string")
        if self.model is not None and not isinstance(self.model, str):
            raise TypeError("model must be a string or None")
        if not isinstance(self.usage, Mapping):
            raise TypeError("usage must be a mapping")
        object.__setattr__(self, "usage", MappingProxyType(dict(self.usage)))


@dataclass(frozen=True)
class StructuredGenerationRequest:
    prompt: str
    schema: Mapping[str, Any]
    system_prompt: Optional[str] = None
    temperature: float = 0.7
    max_tokens: Optional[int] = None
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        if not isinstance(self.prompt, str) or not self.prompt.strip():
            raise ValueError("prompt must be a non-empty string")
        if self.system_prompt is not None and not isinstance(self.system_prompt, str):
            raise TypeError("system_prompt must be a string or None")
        if (
            isinstance(self.temperature, bool)
            or not isinstance(self.temperature, (int, float))
            or not math.isfinite(self.temperature)
            or not 0.0 <= self.temperature <= 2.0
        ):
            raise ValueError("temperature must be a finite number between 0.0 and 2.0")
        if self.max_tokens is not None and (
            isinstance(self.max_tokens, bool)
            or not isinstance(self.max_tokens, int)
            or self.max_tokens < 1
        ):
            raise ValueError("max_tokens must be a positive integer")
        if not isinstance(self.schema, Mapping):
            raise StructuredOutputValidationError("schema must be a JSON object")
        if not isinstance(self.metadata, Mapping):
            raise TypeError("metadata must be a mapping")
        try:
            frozen_schema = freeze_json_value(self.schema)
        except (TypeError, ValueError) as exc:
            raise StructuredOutputValidationError(
                "schema must contain only finite, acyclic JSON values"
            ) from exc
        object.__setattr__(self, "schema", frozen_schema)
        object.__setattr__(self, "metadata", MappingProxyType(dict(self.metadata)))


@dataclass(frozen=True)
class StructuredGenerationResponse:
    value: Any
    provider: str
    model: Optional[str] = None
    usage: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        if not isinstance(self.provider, str) or not self.provider.strip():
            raise ValueError("provider must be a non-empty string")
        if self.model is not None and not isinstance(self.model, str):
            raise TypeError("model must be a string or None")
        if not isinstance(self.usage, Mapping):
            raise TypeError("usage must be a mapping")
        object.__setattr__(self, "value", freeze_json_value(self.value))
        object.__setattr__(self, "usage", MappingProxyType(dict(self.usage)))


class TextGenerationProvider(Protocol):
    name: str

    def generate_text(self, request: TextGenerationRequest) -> TextGenerationResponse:
        ...


class StructuredOutputProvider(Protocol):
    name: str

    def generate_structured(
        self, request: StructuredGenerationRequest
    ) -> StructuredGenerationResponse:
        ...


class StructuredOutputValidator(Protocol):
    def validate_schema(self, schema: Mapping[str, Any]) -> None:
        ...

    def validate(self, value: Any, schema: Mapping[str, Any]) -> None:
        ...


@dataclass(frozen=True)
class ToolDefinition:
    name: str
    description: str
    parameters: Mapping[str, Any]

    def __post_init__(self):
        if not isinstance(self.name, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", self.name):
            raise ValueError("tool name must contain 1-64 letters, numbers, underscores, or hyphens")
        if not isinstance(self.description, str) or not self.description.strip():
            raise ValueError("tool description must be a non-empty string")
        if not isinstance(self.parameters, Mapping):
            raise StructuredOutputValidationError("tool parameters must be a JSON Schema object")
        try:
            parameters = freeze_json_value(self.parameters)
        except (TypeError, ValueError) as exc:
            raise StructuredOutputValidationError(
                "tool parameters must contain only finite, acyclic JSON values"
            ) from exc
        if parameters.get("type") != "object":
            raise StructuredOutputValidationError(
                "tool parameter schema must declare type 'object'"
            )
        object.__setattr__(self, "parameters", parameters)


@dataclass(frozen=True)
class ToolCall:
    id: str
    name: str
    arguments: Mapping[str, Any]

    def __post_init__(self):
        if not isinstance(self.id, str) or not self.id.strip():
            raise ValueError("tool call id must be a non-empty string")
        if not isinstance(self.name, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", self.name):
            raise ValueError("tool call name must contain 1-64 letters, numbers, underscores, or hyphens")
        if not isinstance(self.arguments, Mapping):
            raise TypeError("tool call arguments must be a JSON object")
        object.__setattr__(self, "arguments", freeze_json_value(self.arguments))


@dataclass(frozen=True)
class ToolCallingMessage:
    role: str
    content: Optional[str] = None
    tool_call_id: Optional[str] = None
    tool_calls: Tuple[ToolCall, ...] = ()

    def __post_init__(self):
        if self.role not in ("system", "user", "assistant", "tool"):
            raise ValueError("message role must be system, user, assistant, or tool")
        if self.content is not None and not isinstance(self.content, str):
            raise TypeError("message content must be a string or None")
        calls = tuple(self.tool_calls)
        if any(not isinstance(call, ToolCall) for call in calls):
            raise TypeError("tool_calls must contain ToolCall instances")
        if self.role == "tool":
            if not isinstance(self.tool_call_id, str) or not self.tool_call_id.strip():
                raise ValueError("tool messages require a non-empty tool_call_id")
            if self.content is None:
                raise ValueError("tool messages require content")
            if calls:
                raise ValueError("tool messages cannot contain tool_calls")
        else:
            if self.tool_call_id is not None:
                raise ValueError("tool_call_id is only valid on tool messages")
            if self.role in ("system", "user") and (
                self.content is None or not self.content.strip() or calls
            ):
                raise ValueError("system and user messages require content and cannot contain tool_calls")
            if self.role == "assistant" and (
                (self.content is None or not self.content.strip()) and not calls
            ):
                raise ValueError("assistant messages require content or tool_calls")
        object.__setattr__(self, "tool_calls", calls)


@dataclass(frozen=True)
class ToolCallingRequest:
    messages: Tuple[ToolCallingMessage, ...]
    tools: Tuple[ToolDefinition, ...]
    temperature: float = 0.0
    max_tokens: Optional[int] = None
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        messages = tuple(self.messages)
        tools = tuple(self.tools)
        if not messages or any(not isinstance(item, ToolCallingMessage) for item in messages):
            raise TypeError("messages must be a non-empty sequence of ToolCallingMessage instances")
        if not any(item.role == "user" for item in messages):
            raise ValueError("tool-calling messages must include at least one user message")
        if not tools or any(not isinstance(item, ToolDefinition) for item in tools):
            raise TypeError("tools must be a non-empty sequence of ToolDefinition instances")
        names = [tool.name for tool in tools]
        if len(set(names)) != len(names):
            raise ValueError("tool names must be unique within a request")
        if (
            isinstance(self.temperature, bool)
            or not isinstance(self.temperature, (int, float))
            or not math.isfinite(self.temperature)
            or not 0.0 <= self.temperature <= 2.0
        ):
            raise ValueError("temperature must be a finite number between 0.0 and 2.0")
        if self.max_tokens is not None and (
            isinstance(self.max_tokens, bool)
            or not isinstance(self.max_tokens, int)
            or self.max_tokens < 1
        ):
            raise ValueError("max_tokens must be a positive integer")
        if not isinstance(self.metadata, Mapping):
            raise TypeError("metadata must be a mapping")

        pending_call_ids = set()
        completed_call_ids = set()
        for message in messages:
            if message.role == "assistant":
                for call in message.tool_calls:
                    if call.id in pending_call_ids or call.id in completed_call_ids:
                        raise ValueError("tool call IDs must be unique within the message history")
                    pending_call_ids.add(call.id)
            elif message.role == "tool":
                if message.tool_call_id not in pending_call_ids:
                    raise ValueError("tool message must reference a preceding assistant tool call")
                pending_call_ids.remove(message.tool_call_id)
                completed_call_ids.add(message.tool_call_id)
        if pending_call_ids:
            raise ValueError("every assistant tool call in the message history requires a tool result")

        object.__setattr__(self, "messages", messages)
        object.__setattr__(self, "tools", tools)
        object.__setattr__(self, "metadata", MappingProxyType(dict(self.metadata)))


@dataclass(frozen=True)
class ToolCallingResponse:
    provider: str
    content: Optional[str] = None
    tool_calls: Tuple[ToolCall, ...] = ()
    finish_reason: Optional[str] = None
    model: Optional[str] = None
    usage: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        if not isinstance(self.provider, str) or not self.provider.strip():
            raise ValueError("provider must be a non-empty string")
        if self.model is not None and not isinstance(self.model, str):
            raise TypeError("model must be a string or None")
        if self.content is not None and not isinstance(self.content, str):
            raise TypeError("content must be a string or None")
        if self.finish_reason is not None and not isinstance(self.finish_reason, str):
            raise TypeError("finish_reason must be a string or None")
        if self.finish_reason is not None and not self.finish_reason.strip():
            raise ValueError("finish_reason must not be empty")
        calls = tuple(self.tool_calls)
        if any(not isinstance(call, ToolCall) for call in calls):
            raise TypeError("tool_calls must contain ToolCall instances")
        call_ids = [call.id for call in calls]
        if len(set(call_ids)) != len(call_ids):
            raise ValueError("tool call IDs must be unique in a response")
        if not calls and (self.content is None or not self.content.strip()):
            raise ValueError("tool-calling response must contain content or tool_calls")
        if not isinstance(self.usage, Mapping):
            raise TypeError("usage must be a mapping")
        frozen_usage = freeze_json_value(self.usage)
        if not isinstance(frozen_usage, Mapping):
            raise TypeError("usage must be a JSON object")
        object.__setattr__(self, "tool_calls", calls)
        object.__setattr__(self, "usage", frozen_usage)


class ToolCallingProvider(Protocol):
    name: str

    def generate_with_tools(self, request: ToolCallingRequest) -> ToolCallingResponse:
        ...
