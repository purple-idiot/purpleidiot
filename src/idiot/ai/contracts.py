import math
from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, Optional, Protocol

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
