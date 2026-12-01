from typing import Optional

from ..core.registry import ProviderRegistry
from ..exceptions import DuplicateProviderError, ProviderNotConfiguredError
from .contracts import TextGenerationRequest, TextGenerationResponse
from .embeddings import EmbeddingService


class AIService:
    def __init__(self, provider_registry=None):
        self._providers = provider_registry or ProviderRegistry()
        self._default_provider = None
        self.embeddings = EmbeddingService()

    @property
    def provider_names(self):
        return tuple(
            provider.name
            for provider in self._providers.list()
            if callable(getattr(provider, "generate_text", None))
        )

    @property
    def default_provider(self):
        return self._default_provider

    def bind_provider_registry(self, registry):
        if registry is self._providers:
            return self
        for provider in self._providers.list():
            name = provider.name
            if name in registry.names():
                if registry.get(name) is not provider:
                    raise DuplicateProviderError(f"provider '{name}' is already registered")
            else:
                registry.register(provider)
        self._providers = registry
        if self._default_provider is None:
            available = [
                provider.name
                for provider in registry.list()
                if callable(getattr(provider, "generate_text", None))
            ]
            if available:
                self._default_provider = available[0]
        return self

    def register_provider(self, provider, *, default=False):
        if not callable(getattr(provider, "generate_text", None)):
            raise TypeError("AI provider must implement generate_text")
        self._providers.register(provider)
        if default or self._default_provider is None:
            self._default_provider = provider.name
        return provider

    def use_provider(self, name: str):
        try:
            provider = self._providers.get(name)
        except KeyError as exc:
            raise ProviderNotConfiguredError(f"AI provider '{name}' is not registered") from exc
        if not callable(getattr(provider, "generate_text", None)):
            raise ProviderNotConfiguredError(f"provider '{name}' does not support text generation")
        self._default_provider = name
        return self

    def generate_text(
        self,
        prompt: str,
        *,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        metadata=None,
    ) -> TextGenerationResponse:
        if self._default_provider is None:
            raise ProviderNotConfiguredError("no AI provider has been configured")
        provider = self._providers.get(self._default_provider)
        request = TextGenerationRequest(
            prompt=prompt,
            system_prompt=system_prompt,
            temperature=temperature,
            max_tokens=max_tokens,
            metadata=metadata or {},
        )
        response = provider.generate_text(request)
        if not isinstance(response, TextGenerationResponse):
            raise TypeError("AI providers must return TextGenerationResponse")
        return response
