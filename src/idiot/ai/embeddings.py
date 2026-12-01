import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, Optional, Protocol

from ..core.registry import ProviderRegistry
from ..exceptions import ProviderNotConfiguredError, ProviderNotFoundError


@dataclass(frozen=True)
class EmbeddingRequest:
    texts: Sequence[str]
    model: Optional[str] = None
    dimensions: Optional[int] = None
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        if isinstance(self.texts, (str, bytes)) or not isinstance(self.texts, Sequence):
            raise TypeError("texts must be a sequence of strings")
        normalized_texts = tuple(self.texts)
        if not normalized_texts:
            raise ValueError("texts must contain at least one item")
        if any(not isinstance(text, str) or not text.strip() for text in normalized_texts):
            raise ValueError("each text must be a non-empty string")
        object.__setattr__(self, "texts", normalized_texts)
        if self.model is not None and (
            not isinstance(self.model, str) or not self.model.strip()
        ):
            raise ValueError("model must be a non-empty string or None")
        if self.dimensions is not None and (
            isinstance(self.dimensions, bool)
            or not isinstance(self.dimensions, int)
            or self.dimensions < 1
        ):
            raise ValueError("dimensions must be a positive integer or None")
        if not isinstance(self.metadata, Mapping):
            raise TypeError("metadata must be a mapping")
        object.__setattr__(self, "metadata", MappingProxyType(dict(self.metadata)))


@dataclass(frozen=True)
class EmbeddingResponse:
    vectors: Sequence[Sequence[float]]
    provider: str
    model: Optional[str] = None
    usage: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        if isinstance(self.vectors, (str, bytes)) or not isinstance(self.vectors, Sequence):
            raise TypeError("vectors must be a sequence of numeric vectors")
        if not self.vectors:
            raise ValueError("vectors must contain at least one vector")

        normalized_vectors = []
        expected_dimensions = None
        for vector in self.vectors:
            if isinstance(vector, (str, bytes)) or not isinstance(vector, Sequence):
                raise TypeError("each embedding must be a sequence of numbers")
            if not vector:
                raise ValueError("embedding vectors must not be empty")
            normalized = []
            for value in vector:
                if (
                    isinstance(value, bool)
                    or not isinstance(value, (int, float))
                    or not math.isfinite(value)
                ):
                    raise ValueError("embedding values must be finite numbers")
                normalized.append(float(value))
            if expected_dimensions is None:
                expected_dimensions = len(normalized)
            elif len(normalized) != expected_dimensions:
                raise ValueError("all embedding vectors must have the same dimensions")
            normalized_vectors.append(tuple(normalized))

        object.__setattr__(self, "vectors", tuple(normalized_vectors))
        if not isinstance(self.provider, str) or not self.provider.strip():
            raise ValueError("provider must be a non-empty string")
        if self.model is not None and (
            not isinstance(self.model, str) or not self.model.strip()
        ):
            raise ValueError("model must be a non-empty string or None")
        if not isinstance(self.usage, Mapping):
            raise TypeError("usage must be a mapping")
        object.__setattr__(self, "usage", MappingProxyType(dict(self.usage)))

    @property
    def dimensions(self):
        return len(self.vectors[0])


class EmbeddingProvider(Protocol):
    name: str

    def embed(self, request: EmbeddingRequest) -> EmbeddingResponse:
        ...



class EmbeddingService:
    """Routes embedding requests to an explicitly registered provider."""

    def __init__(self, provider_registry=None):
        self._providers = provider_registry if provider_registry is not None else ProviderRegistry()
        self._default_provider = None

    @property
    def provider_names(self):
        return tuple(
            provider.name
            for provider in self._providers.list()
            if callable(getattr(provider, "embed", None))
        )

    @property
    def default_provider(self):
        return self._default_provider

    def register_provider(self, provider, *, default=False):
        if not callable(getattr(provider, "embed", None)):
            raise TypeError("embedding provider must implement embed")
        self._providers.register(provider)
        if default or self._default_provider is None:
            self._default_provider = provider.name
        return provider

    def use_provider(self, name):
        try:
            provider = self._providers.get(name)
        except ProviderNotFoundError as exc:
            raise ProviderNotConfiguredError(
                "embedding provider '{}' is not registered".format(name)
            ) from exc
        if not callable(getattr(provider, "embed", None)):
            raise ProviderNotConfiguredError(
                "provider '{}' does not support embeddings".format(name)
            )
        self._default_provider = name
        return self

    def embed(self, texts, *, model=None, dimensions=None, metadata=None):
        if self._default_provider is None:
            raise ProviderNotConfiguredError(
                "no embedding provider has been configured"
            )
        request = EmbeddingRequest(
            texts=texts,
            model=model,
            dimensions=dimensions,
            metadata={} if metadata is None else metadata,
        )
        provider = self._providers.get(self._default_provider)
        response = provider.embed(request)
        if not isinstance(response, EmbeddingResponse):
            raise TypeError("embedding providers must return EmbeddingResponse")
        if len(response.vectors) != len(request.texts):
            raise ValueError(
                "embedding provider returned {} vectors for {} input texts".format(
                    len(response.vectors), len(request.texts)
                )
            )
        if request.dimensions is not None and response.dimensions != request.dimensions:
            raise ValueError(
                "embedding provider returned {} dimensions; {} were requested".format(
                    response.dimensions, request.dimensions
                )
            )
        return response
