from typing import Optional

from ..core.registry import ProviderRegistry
from ..exceptions import ProviderNotConfiguredError
from .contracts import TextGenerationRequest, TextGenerationResponse


class AIService:
    def __init__(self):
        self._providers = ProviderRegistry()
        self._default_provider = None

    @property
    def provider_names(self):
        return self._providers.names()

    @property
    def default_provider(self):
        return self._default_provider

    def register_provider(self, provider, *, default=False):
        if not callable(getattr(provider, "generate_text", None)):
            raise TypeError("AI provider must implement generate_text")
        self._providers.register(provider)
        if default or self._default_provider is None:
            self._default_provider = provider.name
        return provider

    def use_provider(self, name: str):
        if name not in self._providers.names():
            raise ProviderNotConfiguredError(f"AI provider '{name}' is not registered")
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
        request = TextGenerationRequest(
            prompt=prompt,
            system_prompt=system_prompt,
            temperature=temperature,
            max_tokens=max_tokens,
            metadata=metadata or {},
        )
        provider = self._providers.get(self._default_provider)
        response = provider.generate_text(request)
        if not isinstance(response, TextGenerationResponse):
            raise TypeError("AI providers must return TextGenerationResponse")
        return response
