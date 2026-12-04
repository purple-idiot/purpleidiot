import random
import time
import threading
from typing import Optional

from ..core.registry import ProviderRegistry
from ..exceptions import (
    DuplicateProviderError,
    ProviderCapabilityError,
    ProviderCircuitOpenError,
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
from .embeddings import EmbeddingService\nfrom .image_generation import ImageGenerationService
from .schema_validation import BuiltinJSONSchemaValidator
from .routing import (ProviderOperation, ProviderRouter, ProviderLifecycleEvent, classify_provider_failure)


class AIService:
    def __init__(
        self,
        provider_registry=None,
        *,
        structured_output_validator=None,
        provider_router=None,
        retry_sleep=None,
        retry_random=None,
        event_callback=None,
        monotonic=None,
    ):
        if provider_router is not None and not isinstance(provider_router, ProviderRouter):
            raise TypeError("provider_router must be a ProviderRouter or None")
        self._providers = provider_registry or ProviderRegistry()
        self._provider_router = provider_router
        if retry_sleep is not None and not callable(retry_sleep):
            raise TypeError("retry_sleep must be callable or None")
        if retry_random is not None and not callable(retry_random):
            raise TypeError("retry_random must be callable or None")
        self._retry_sleep = retry_sleep if retry_sleep is not None else time.sleep
        self._retry_random = retry_random if retry_random is not None else random.random
        if event_callback is not None and not callable(event_callback):
            raise TypeError("event_callback must be callable or None")
        if monotonic is not None and not callable(monotonic):
            raise TypeError("monotonic must be callable or None")
        self._event_callback = event_callback
        self._monotonic = monotonic if monotonic is not None else time.monotonic
        self._breaker_states = {}
        self._breaker_lock = threading.RLock()
        self._default_provider = None
        self.embeddings = EmbeddingService()\n        self.images = ImageGenerationService()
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

    def _resolve_route(self, operation):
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
                    "provider '{}' does not support '{}'".format(provider.name, operation.value)
                )
            return (provider,), None
        route = self._provider_router.get_route(operation)
        candidates = []
        for provider_name in route.provider_names:
            try:
                provider = self._providers.get(provider_name)
            except KeyError as exc:
                raise ProviderRouteError(
                    "route '{}' references unregistered provider '{}'".format(operation.value, provider_name)
                ) from exc
            if callable(getattr(provider, capability, None)):
                candidates.append(provider)
        if not candidates:
            raise ProviderCapabilityError(
                "no provider in the '{}' route supports this operation".format(operation.value)
            )
        return tuple(candidates), route

    def _retry_delay(self, policy, retry_number):
        delay = policy.base_delay_seconds
        for _ in range(retry_number - 1):
            delay = min(policy.max_delay_seconds, delay * policy.multiplier)
        if policy.jitter_ratio:
            sample = self._retry_random()
            if isinstance(sample, bool) or not isinstance(sample, (int, float)) or not 0.0 <= sample <= 1.0:
                raise ValueError("retry_random must return a number between 0 and 1")
            factor = 1.0 - policy.jitter_ratio + (2.0 * policy.jitter_ratio * sample)
            delay = min(policy.max_delay_seconds, max(0.0, delay * factor))
        return delay

    def _emit(self, event_type, operation, provider_name=None, attempt=None, duration=None, failure_kind=None):
        if self._event_callback is None:
            return
        event = ProviderLifecycleEvent(
            event_type=event_type,
            operation=operation,
            provider_name=provider_name,
            attempt=attempt,
            duration_seconds=duration,
            failure_kind=failure_kind,
        )
        try:
            self._event_callback(event)
        except Exception:
            # Observability integrations must never change provider request behavior.
            pass

    def _breaker_state(self, provider, operation):
        return self._breaker_states.setdefault(
            (provider.name, operation),
            {"state": "closed", "failures": 0, "opened_at": None, "probe_in_flight": False},
        )

    def _breaker_allow(self, provider, operation, policy):
        if policy is None:
            return True
        event = None
        with self._breaker_lock:
            state = self._breaker_state(provider, operation)
            now = self._monotonic()
            if state["state"] == "open":
                if now - state["opened_at"] < policy.reset_timeout_seconds:
                    allowed = False
                else:
                    state["state"] = "half_open"
                    state["probe_in_flight"] = False
                    event = "circuit_half_open"
                    allowed = True
            elif state["state"] == "half_open":
                allowed = not state["probe_in_flight"]
            else:
                allowed = True
            if allowed and state["state"] == "half_open":
                if state["probe_in_flight"]:
                    allowed = False
                else:
                    state["probe_in_flight"] = True
        if event:
            self._emit(event, operation, provider.name)
        if not allowed:
            self._emit("circuit_rejected", operation, provider.name)
        return allowed

    def _breaker_success(self, provider, operation, policy):
        if policy is None:
            return
        was_open = False
        with self._breaker_lock:
            state = self._breaker_state(provider, operation)
            was_open = state["state"] != "closed"
            state.update(state="closed", failures=0, opened_at=None, probe_in_flight=False)
        if was_open:
            self._emit("circuit_closed", operation, provider.name)

    def _breaker_failure(self, provider, operation, policy, failure_kind):
        if policy is None:
            return
        if failure_kind not in policy.failure_kinds:
            reopened = False
            with self._breaker_lock:
                state = self._breaker_state(provider, operation)
                if state["state"] == "half_open":
                    state.update(state="open", opened_at=self._monotonic(), probe_in_flight=False)
                    reopened = True
                elif state["state"] == "closed":
                    state["failures"] = 0
            if reopened:
                self._emit("circuit_opened", operation, provider.name, failure_kind=failure_kind)
            return
        opened = False
        with self._breaker_lock:
            state = self._breaker_state(provider, operation)
            if state["state"] == "half_open":
                opened = True
            else:
                state["failures"] += 1
                opened = state["failures"] >= policy.failure_threshold
            if opened:
                state.update(state="open", opened_at=self._monotonic(), probe_in_flight=False)
        if opened:
            self._emit("circuit_opened", operation, provider.name, failure_kind=failure_kind)

    def _invoke_provider(self, operation, request):
        providers, route = self._resolve_route(operation)
        self._emit("route_selected", operation)
        if route is None:
            return self._call_provider(providers[0], operation, request)
        policy = route.retry_policy
        breaker_policy = route.circuit_breaker
        attempt_budget = min(policy.max_attempts, len(providers)) if route.fallback_enabled else policy.max_attempts
        last_error = None
        for attempt in range(1, attempt_budget + 1):
            provider = providers[attempt - 1] if route.fallback_enabled else providers[0]
            if not self._breaker_allow(provider, operation, breaker_policy):
                continue
            if route.fallback_enabled and attempt > 1:
                self._emit("fallback_selected", operation, provider.name, attempt)
            self._emit("attempt_started", operation, provider.name, attempt)
            started = self._monotonic()
            try:
                response = self._call_provider(provider, operation, request)
            except Exception as exc:
                duration = max(0.0, self._monotonic() - started)
                failure_kind = classify_provider_failure(exc)
                self._emit("attempt_failed", operation, provider.name, attempt, duration, failure_kind)
                self._breaker_failure(provider, operation, breaker_policy, failure_kind)
                last_error = exc
                if failure_kind not in policy.retryable_failures or attempt >= attempt_budget:
                    raise
                self._emit("retry_scheduled", operation, provider.name, attempt, duration, failure_kind)
                delay = self._retry_delay(policy, attempt)
                if delay > 0:
                    self._retry_sleep(delay)
            else:
                duration = max(0.0, self._monotonic() - started)
                self._breaker_success(provider, operation, breaker_policy)
                self._emit("attempt_succeeded", operation, provider.name, attempt, duration)
                return response
        if last_error is not None:
            raise last_error
        raise ProviderCircuitOpenError(
            "all configured providers for '{}' are currently circuit-open".format(operation.value)
        )


    @staticmethod
    def _call_provider(provider, operation, request):
        method_name = {
            ProviderOperation.TEXT: "generate_text",
            ProviderOperation.STRUCTURED: "generate_structured",
            ProviderOperation.TOOL_CALLING: "generate_with_tools",
        }[operation]
        return getattr(provider, method_name)(request)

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
        request = TextGenerationRequest(
            prompt=prompt,
            system_prompt=system_prompt,
            temperature=temperature,
            max_tokens=max_tokens,
            metadata=metadata or {},
        )
        response = self._invoke_provider(ProviderOperation.TEXT, request)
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
        response = self._invoke_provider(ProviderOperation.STRUCTURED, request)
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

        response = self._invoke_provider(ProviderOperation.TOOL_CALLING, request)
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
