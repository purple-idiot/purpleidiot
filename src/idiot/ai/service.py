from typing import Optional

from ..exceptions import ProviderNotConfiguredError
from .contracts import TextGenerationRequest


class AIService:
    def __init__(self):
        self._providers = {}
        self._default_provider = None

    @property
    def provider_names(self):
        return tuple(self._providers)

    @property
    def default_provider(self):
        return self._default_provider

    def register_provider(self, provider, *, default=False):
        name = getattr(provider, "name", None)
        if not name:
            raise ValueError("AI provider must expose a name")
        if name in self._providers:
            raise ValueError(f"AI provider '{name}' is already registered")
        if not callable(getattr(provider, "generate_text", None)):
            raise TypeError("AI provider must implement generate_text")
        self._providers[name] = provider
        if default or self._default_provider is None:
            self._default_provider = name
        return provider

    def use_provider(self, name: str):
        if name not in self._providers:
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
    ):
        if self._default_provider is None:
            raise ProviderNotConfiguredError("no AI provider has been configured")
        request = TextGenerationRequest(
            prompt=prompt,
            system_prompt=system_prompt,
            temperature=temperature,
            max_tokens=max_tokens,
            metadata=metadata or {},
        )
        provider = self._providers[self._default_provider]
        return provider.generate_text(request)
