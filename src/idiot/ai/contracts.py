from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, Mapping, Optional, Protocol


@dataclass(frozen=True)
class TextGenerationRequest:
    prompt: str
    system_prompt: Optional[str] = None
    temperature: float = 0.7
    max_tokens: Optional[int] = None
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        if not self.prompt or not self.prompt.strip():
            raise ValueError("prompt must not be empty")
        if not 0.0 <= self.temperature <= 2.0:
            raise ValueError("temperature must be between 0.0 and 2.0")
        if self.max_tokens is not None and self.max_tokens < 1:
            raise ValueError("max_tokens must be positive")
        object.__setattr__(self, "metadata", MappingProxyType(dict(self.metadata)))


@dataclass(frozen=True)
class TextGenerationResponse:
    text: str
    provider: str
    model: Optional[str] = None
    usage: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        if not self.text or not self.text.strip():
            raise ValueError("response text must not be empty")
        if not self.provider or not self.provider.strip():
            raise ValueError("provider must not be empty")
        object.__setattr__(self, "usage", MappingProxyType(dict(self.usage)))


class TextGenerationProvider(Protocol):
    name: str

    def generate_text(self, request: TextGenerationRequest) -> TextGenerationResponse:
        ...
