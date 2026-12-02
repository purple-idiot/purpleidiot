from typing import Optional

from ..core.registry import ProviderRegistry
from ..exceptions import (
    DuplicateProviderError,
    ProviderCapabilityError,
    ProviderNotConfiguredError,
    ProviderRouteError,
    StructuredOutputValidationError,
    ToolCallingProtocolError,
)
from .contracts import (
    StructuredGenerationRequest,
    StructuredGenerationResponse,
    ToolCallingRequest,
    ToolCallingResponse,
    TextGenerationRequest,
    TextGenerationResponse,
)
from .embeddings import EmbeddingService
from .schema_validation import BuiltinJSONSchemaValidator
from .routing import ProviderOperation, ProviderRouter


class AIService:
    def __init__(
        self,
        provider_registry=None,
        *,
        structured_output_validator=None,
        provider_router=None,
    ):
        if provider_router is not None and not isinstance(provider_router, ProviderRouter):
            raise TypeError("provider_router must be a ProviderRouter or None")
        self._providers = provider_registry or ProviderRegistry()
        self._provider_router = provider_router
        self._default_provider = None
        self.embeddings = EmbeddingService()
        self.structured_output_validator = (
            structured_output_validator
            if structured_output_validator is not None
            else BuiltinJSONSchemaValidator()
        )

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

    @property
    def provider_router(self):
        return self._provider_router

    def _select_provider(self, operation):
        capability = {
            ProviderOperation.TEXT: "generate_text",
            ProviderOperation.STRUCTURED: "generate_structured",
            ProviderOperation.TOOL_CALLING: "generate_with_tools",
        }[operation]

        if self._provider_router is None:
            if self._default_provider is None:
                raise ProviderNotConfiguredError("no AI provider has been configured")
            provider = self._providers.get(self._default_provider)
            if not callable(getattr(provider, capability, None)):
                raise ProviderCapabilityError(
                    "provider '{}' does not support '{}'".format(
                        provider.name, operation.value
                    )
                )
            return provider

        route = self._provider_router.get_route(operation)
        for provider_name in route.provider_names:
            try:
                provider = self._providers.get(provider_name)
            except KeyError as exc:
                raise ProviderRouteError(
                    "route '{}' references unregistered provider '{}'".format(
                        operation.value, provider_name
                    )
                ) from exc
            if callable(getattr(provider, capability, None)):
                return provider
        raise ProviderCapabilityError(
            "no provider in the '{}' route supports this operation".format(operation.value)
        )

    def bind_provider_registry(self, registry):
        if registry is self._providers:
            return self
        for provider in self._providers.list():
            name = provider.name
            if name in registry.names():
                if registry.get(name) is not provider:
                    raise DuplicateProviderError("provider '{}' is already registered".format(name))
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
            raise ProviderNotConfiguredError("AI provider '{}' is not registered".format(name)) from exc
        if not callable(getattr(provider, "generate_text", None)):
            raise ProviderNotConfiguredError("provider '{}' does not support text generation".format(name))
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
        provider = self._select_provider(ProviderOperation.TEXT)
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

    def generate_structured(
        self,
        prompt: str,
        *,
        schema,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        metadata=None,
    ) -> StructuredGenerationResponse:
        provider = self._select_provider(ProviderOperation.STRUCTURED)
        request = StructuredGenerationRequest(
            prompt=prompt,
            system_prompt=system_prompt,
            schema=schema,
            temperature=temperature,
            max_tokens=max_tokens,
            metadata=metadata or {},
        )
        validator = self.structured_output_validator
        if not callable(getattr(validator, "validate_schema", None)) or not callable(
            getattr(validator, "validate", None)
        ):
            raise TypeError("structured_output_validator must implement validate_schema and validate")
        validator.validate_schema(request.schema)
        generate = getattr(provider, "generate_structured", None)
        if not callable(generate):
            raise ProviderCapabilityError(
                "provider '{}' does not support structured output".format(provider.name)
            )
        response = generate(request)
        if not isinstance(response, StructuredGenerationResponse):
            raise TypeError("structured output providers must return StructuredGenerationResponse")
        try:
            validator.validate(response.value, request.schema)
        except StructuredOutputValidationError:
            raise
        return StructuredGenerationResponse(
            value=response.value,
            provider=response.provider,
            model=response.model,
            usage=response.usage,
        )


    def generate_with_tools(
        self,
        messages,
        *,
        tools,
        temperature: float = 0.0,
        max_tokens: Optional[int] = None,
        metadata=None,
    ) -> ToolCallingResponse:
        provider = self._select_provider(ProviderOperation.TOOL_CALLING)
        request = ToolCallingRequest(
            messages=messages,
            tools=tools,
            temperature=temperature,
            max_tokens=max_tokens,
            metadata=metadata or {},
        )
        validator = self.structured_output_validator
        if not callable(getattr(validator, "validate_schema", None)) or not callable(
            getattr(validator, "validate", None)
        ):
            raise TypeError("structured_output_validator must implement validate_schema and validate")
        definitions = {tool.name: tool for tool in request.tools}
        for tool in request.tools:
            validator.validate_schema(tool.parameters)
        for message in request.messages:
            for call in message.tool_calls:
                definition = definitions.get(call.name)
                if definition is None:
                    raise ToolCallingProtocolError(
                        "message history contains unknown tool '{}'".format(call.name)
                    )
                try:
                    validator.validate(call.arguments, definition.parameters)
                except StructuredOutputValidationError as exc:
                    raise ToolCallingProtocolError(
                        "message history contains invalid arguments for tool '{}'".format(
                            call.name
                        )
                    ) from exc

        generate = getattr(provider, "generate_with_tools", None)
        if not callable(generate):
            raise ProviderCapabilityError(
                "provider '{}' does not support native tool calling".format(provider.name)
            )
        response = generate(request)
        if not isinstance(response, ToolCallingResponse):
            raise TypeError("tool-calling providers must return ToolCallingResponse")
        for call in response.tool_calls:
            definition = definitions.get(call.name)
            if definition is None:
                raise ToolCallingProtocolError(
                    "provider requested unknown tool '{}'".format(call.name)
                )
            try:
                validator.validate(call.arguments, definition.parameters)
            except StructuredOutputValidationError as exc:
                raise ToolCallingProtocolError(
                    "provider returned invalid arguments for tool '{}'".format(call.name)
                ) from exc
        return response
