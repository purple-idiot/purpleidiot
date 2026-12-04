import math
from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, Optional, Protocol

from ..core.registry import ProviderRegistry
from ..exceptions import ProviderNotConfiguredError
from .contracts import freeze_json_value


_ALLOWED_MIME_TYPES = {
    "image/png": (b"\\x89PNG\\r\\n\\x1a\\n",),
    "image/jpeg": (b"\\xff\\xd8\\xff",),
    "image/webp": (b"RIFF",),
}
_MAX_PROMPT_LENGTH = 16000
_MAX_OUTPUTS = 4
_MAX_DIMENSION = 4096


@dataclass(frozen=True)
class ImageGenerationRequest:
    prompt: str
    negative_prompt: Optional[str] = None
    model: Optional[str] = None
    count: int = 1
    width: Optional[int] = None
    height: Optional[int] = None
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        if not isinstance(self.prompt, str) or not self.prompt.strip():
            raise ValueError("prompt must be a non-empty string")
        if len(self.prompt) > _MAX_PROMPT_LENGTH:
            raise ValueError("prompt exceeds the maximum length")
        for name, value in (("negative_prompt", self.negative_prompt), ("model", self.model)):
            if value is not None and (not isinstance(value, str) or not value.strip()):
                raise ValueError("{} must be a non-empty string or None".format(name))
        if self.negative_prompt is not None and len(self.negative_prompt) > _MAX_PROMPT_LENGTH:
            raise ValueError("negative_prompt exceeds the maximum length")
        if isinstance(self.count, bool) or not isinstance(self.count, int) or not 1 <= self.count <= _MAX_OUTPUTS:
            raise ValueError("count must be an integer between 1 and {}".format(_MAX_OUTPUTS))
        for name, value in (("width", self.width), ("height", self.height)):
            if value is not None and (
                isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= _MAX_DIMENSION
            ):
                raise ValueError("{} must be an integer between 1 and {}".format(name, _MAX_DIMENSION))
        if not isinstance(self.metadata, Mapping):
            raise TypeError("metadata must be a mapping")
        object.__setattr__(self, "metadata", freeze_json_value(self.metadata))


@dataclass(frozen=True)
class GeneratedImage:
    content: bytes
    mime_type: str
    width: Optional[int] = None
    height: Optional[int] = None

    def __post_init__(self):
        if not isinstance(self.content, bytes) or not self.content:
            raise ValueError("image content must be non-empty bytes")
        if self.mime_type not in _ALLOWED_MIME_TYPES:
            raise ValueError("mime_type must be image/png, image/jpeg, or image/webp")
        signature = _ALLOWED_MIME_TYPES[self.mime_type]
        if not any(self.content.startswith(item) for item in signature):
            raise ValueError("image content does not match its declared MIME type")
        if self.mime_type == "image/webp" and (
            len(self.content) < 12 or self.content[8:12] != b"WEBP"
        ):
            raise ValueError("image content does not contain a valid WebP signature")
        for name, value in (("width", self.width), ("height", self.height)):
            if value is not None and (
                isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= _MAX_DIMENSION
            ):
                raise ValueError("{} must be an integer between 1 and {}".format(name, _MAX_DIMENSION))


@dataclass(frozen=True)
class ImageGenerationResponse:
    images: tuple
    provider: str
    model: Optional[str] = None
    usage: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        images = tuple(self.images)
        if not images:
            raise ValueError("images must contain at least one generated image")
        if any(not isinstance(item, GeneratedImage) for item in images):
            raise TypeError("images must contain GeneratedImage instances")
        if not isinstance(self.provider, str) or not self.provider.strip():
            raise ValueError("provider must be a non-empty string")
        if self.model is not None and (not isinstance(self.model, str) or not self.model.strip()):
            raise ValueError("model must be a non-empty string or None")
        if not isinstance(self.usage, Mapping):
            raise TypeError("usage must be a mapping")
        object.__setattr__(self, "images", images)
        object.__setattr__(self, "usage", freeze_json_value(self.usage))


class ImageGenerationProvider(Protocol):
    name: str

    def generate_image(self, request: ImageGenerationRequest) -> ImageGenerationResponse:
        ...


class ImageGenerationService:
    """Explicitly routes image requests to registered image-capable providers.

    Image generation is kept separate from text-provider routing. Requests are
    not retried automatically because generation may be billable/non-idempotent.
    """

    def __init__(self, provider_registry=None, *, max_response_bytes=20 * 1024 * 1024):
        if isinstance(max_response_bytes, bool) or not isinstance(max_response_bytes, int) or max_response_bytes < 1:
            raise ValueError("max_response_bytes must be a positive integer")
        self._providers = provider_registry if provider_registry is not None else ProviderRegistry()
        self._default_provider = None
        self.max_response_bytes = max_response_bytes

    @property
    def provider_names(self):
        return tuple(
            provider.name for provider in self._providers.list()
            if callable(getattr(provider, "generate_image", None))
        )

    @property
    def default_provider(self):
        return self._default_provider

    def register_provider(self, provider, *, default=False):
        if not callable(getattr(provider, "generate_image", None)):
            raise TypeError("image provider must implement generate_image")
        self._providers.register(provider)
        if default or self._default_provider is None:
            self._default_provider = provider.name
        return provider

    def use_provider(self, name):
        try:
            provider = self._providers.get(name)
        except KeyError as exc:
            raise ProviderNotConfiguredError("image provider '{}' is not registered".format(name)) from exc
        if not callable(getattr(provider, "generate_image", None)):
            raise ProviderNotConfiguredError("provider '{}' does not support image generation".format(name))
        self._default_provider = name
        return self

    def generate(self, prompt, *, negative_prompt=None, model=None, count=1,
                 width=None, height=None, metadata=None):
        request = ImageGenerationRequest(
            prompt=prompt, negative_prompt=negative_prompt, model=model, count=count,
            width=width, height=height, metadata=metadata or {},
        )
        if self._default_provider is None:
            raise ProviderNotConfiguredError("no image-generation provider has been configured")
        provider = self._providers.get(self._default_provider)
        response = provider.generate_image(request)
        if not isinstance(response, ImageGenerationResponse):
            raise TypeError("image providers must return ImageGenerationResponse")
        if len(response.images) != request.count:
            raise ValueError(
                "image provider returned {} images for a request of {}".format(
                    len(response.images), request.count
                )
            )
        total_bytes = sum(len(item.content) for item in response.images)
        if total_bytes > self.max_response_bytes:
            raise ValueError("generated image response exceeds the configured byte limit")
        return response
