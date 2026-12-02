import math
import unittest

from idiot.ai import (
    AIService,
    StructuredGenerationResponse,
    ToolCallingMessage,
    ToolCallingResponse,
    ToolDefinition,
    TextGenerationResponse,
    ProviderFailureKind,
    ProviderOperation,
    ProviderRoute,
    ProviderRouter,
    RetryPolicy,
    CircuitBreakerPolicy,
    ProviderLifecycleEvent,
)
from idiot.exceptions import (
    ProviderCapabilityError,
    ProviderRequestError,
    ProviderAuthenticationError,
    ProviderTimeoutError,
    StructuredOutputValidationError,
    ProviderRouteError,
    ProviderCircuitOpenError,
)
from idiot.core.registry import ProviderRegistry


class ProviderRoutingContractTests(unittest.TestCase):
    def test_retry_policy_defaults_to_one_attempt_and_transient_failures(self):
        policy = RetryPolicy()
        self.assertEqual(policy.max_attempts, 1)
        self.assertEqual(
            policy.retryable_failures,
            (
                ProviderFailureKind.TIMEOUT,
                ProviderFailureKind.TRANSPORT,
                ProviderFailureKind.RATE_LIMITED,
                ProviderFailureKind.UNAVAILABLE,
            ),
        )

    def test_retry_policy_normalizes_string_failure_kinds(self):
        policy = RetryPolicy(
            max_attempts=3,
            retryable_failures=("timeout", "rate_limited"),
        )
        self.assertEqual(
            policy.retryable_failures,
            (ProviderFailureKind.TIMEOUT, ProviderFailureKind.RATE_LIMITED),
        )

    def test_retry_policy_rejects_unbounded_or_invalid_values(self):
        invalid = (
            {"max_attempts": 0},
            {"max_attempts": 11},
            {"max_attempts": True},
            {"retryable_failures": ("not-a-failure-kind",)},
            {"retryable_failures": ("timeout", "timeout")},
            {"base_delay_seconds": -0.1},
            {"base_delay_seconds": math.nan},
            {"max_delay_seconds": math.inf},
            {"base_delay_seconds": 2, "max_delay_seconds": 1},
            {"multiplier": 0.5},
            {"jitter_ratio": 1.1},
            {"jitter_ratio": True},
        )
        for kwargs in invalid:
            with self.subTest(kwargs=kwargs):
                with self.assertRaises((TypeError, ValueError)):
                    RetryPolicy(**kwargs)

    def test_provider_route_normalizes_operation_and_preserves_candidate_order(self):
        route = ProviderRoute(
            operation="text",
            provider_names=("primary",),
        )
        self.assertIs(route.operation, ProviderOperation.TEXT)
        self.assertEqual(route.provider_names, ("primary",))
        self.assertFalse(route.fallback_enabled)

    def test_fallback_route_requires_explicit_bounded_attempts(self):
        policy = RetryPolicy(max_attempts=2)
        route = ProviderRoute(
            operation=ProviderOperation.STRUCTURED,
            provider_names=("primary", "backup", "last-resort"),
            fallback_enabled=True,
            retry_policy=policy,
        )
        self.assertEqual(route.provider_names, ("primary", "backup", "last-resort"))
        self.assertTrue(route.fallback_enabled)

        with self.assertRaises(ValueError):
            ProviderRoute(
                operation="text",
                provider_names=("primary", "backup"),
                fallback_enabled=True,
            )
        with self.assertRaises(ValueError):
            ProviderRoute(
                operation="text",
                provider_names=("primary", "backup"),
                fallback_enabled=True,
                retry_policy=RetryPolicy(max_attempts=3),
            )

    def test_route_rejects_ambiguous_or_untrimmed_candidates(self):
        invalid = (
            {"operation": "other", "provider_names": ("primary",)},
            {"operation": "text", "provider_names": ()},
            {"operation": "text", "provider_names": "primary"},
            {"operation": "text", "provider_names": ("primary", "primary"), "fallback_enabled": True,
             "retry_policy": RetryPolicy(max_attempts=2)},
            {"operation": "text", "provider_names": (" primary ",)},
            {"operation": "text", "provider_names": ("primary", "backup")},
            {"operation": "text", "provider_names": ("primary",), "fallback_enabled": 1},
        )
        for kwargs in invalid:
            with self.subTest(kwargs=kwargs):
                with self.assertRaises((TypeError, ValueError)):
                    ProviderRoute(**kwargs)

    def test_router_maps_one_immutable_route_per_operation(self):
        text_route = ProviderRoute("text", ("text-primary",))
        tool_route = ProviderRoute("tool_calling", ("tools-primary",))
        router = ProviderRouter((text_route, tool_route))
        self.assertEqual(router.operations, ("text", "tool_calling"))
        self.assertIs(router.get_route("text"), text_route)
        self.assertIs(router.get_route(ProviderOperation.TOOL_CALLING), tool_route)
        with self.assertRaises(TypeError):
            router._routes[ProviderOperation.TEXT] = tool_route

    def test_router_rejects_duplicate_and_missing_routes(self):
        route = ProviderRoute("text", ("primary",))
        with self.assertRaises(ValueError):
            ProviderRouter((route, route))
        with self.assertRaises(TypeError):
            ProviderRouter(())
        router = ProviderRouter((route,))
        with self.assertRaises(ProviderRouteError):
            router.get_route("structured")
        with self.assertRaises(ProviderRouteError):
            router.get_route("unknown")


class TextOnlyProvider:
    def __init__(self, name, error=None):
        self.name = name
        self.error = error
        self.calls = 0

    def generate_text(self, request):
        self.calls += 1
        if self.error is not None:
            raise self.error
        return TextGenerationResponse(text=self.name, provider=self.name)


class StructuredProvider(TextOnlyProvider):
    def generate_structured(self, request):
        self.calls += 1
        return StructuredGenerationResponse(
            value={"ok": True},
            provider=self.name,
        )


class ToolCallingProviderStub(TextOnlyProvider):
    def generate_with_tools(self, request):
        self.calls += 1
        return ToolCallingResponse(provider=self.name, content="tool route selected")


class AIServiceRoutingIntegrationTests(unittest.TestCase):
    def test_router_selects_distinct_provider_for_each_operation(self):
        text_provider = TextOnlyProvider("text-primary")
        structured_provider = StructuredProvider("structured-primary")
        tool_provider = ToolCallingProviderStub("tool-primary")
        registry = ProviderRegistry()
        for provider in (text_provider, structured_provider, tool_provider):
            registry.register(provider)
        router = ProviderRouter((
            ProviderRoute("text", ("text-primary",)),
            ProviderRoute("structured", ("text-primary", "structured-primary"), fallback_enabled=True, retry_policy=RetryPolicy(max_attempts=2)),
            ProviderRoute("tool_calling", ("tool-primary",)),
        ))
        service = AIService(provider_registry=registry, provider_router=router)

        text_result = service.generate_text("hello")
        structured_result = service.generate_structured(
            "structured", schema={"type": "object", "properties": {"ok": {"type": "boolean"}}}
        )
        tool_result = service.generate_with_tools(
            (ToolCallingMessage(role="user", content="call a tool"),),
            tools=(
                ToolDefinition(
                    "lookup",
                    "Look up a value",
                    {"type": "object", "properties": {}, "additionalProperties": False},
                ),
            ),
        )
        self.assertEqual(text_result.provider, "text-primary")
        self.assertEqual(structured_result.provider, "structured-primary")
        self.assertEqual(tool_result.provider, "tool-primary")
        self.assertEqual(text_provider.calls, 1)
        self.assertEqual(structured_provider.calls, 1)
        self.assertEqual(tool_provider.calls, 1)
        self.assertIsNone(service.default_provider)

    def test_router_takes_precedence_over_default_provider(self):
        default_provider = TextOnlyProvider("default")
        routed_provider = TextOnlyProvider("routed")
        service = AIService(
            provider_router=ProviderRouter((ProviderRoute("text", ("routed",)),))
        )
        service.register_provider(default_provider, default=True)
        service.register_provider(routed_provider)
        result = service.generate_text("route me")
        self.assertEqual(result.provider, "routed")
        self.assertEqual(default_provider.calls, 0)
        self.assertEqual(routed_provider.calls, 1)

    def test_router_skips_registered_candidates_without_required_capability(self):
        text_provider = TextOnlyProvider("text-only")
        structured_provider = StructuredProvider("structured")
        service = AIService(
            provider_router=ProviderRouter((
                ProviderRoute("structured", ("text-only", "structured"), fallback_enabled=True, retry_policy=RetryPolicy(max_attempts=2)),
            ))
        )
        service.register_provider(text_provider)
        service.register_provider(structured_provider)
        result = service.generate_structured(
            "structured", schema={"type": "object", "properties": {"ok": {"type": "boolean"}}}
        )
        self.assertEqual(result.provider, "structured")
        self.assertEqual(text_provider.calls, 0)

    def test_missing_route_and_unregistered_candidate_fail_explicitly(self):
        service = AIService(
            provider_router=ProviderRouter((ProviderRoute("text", ("primary",)),))
        )
        service.register_provider(TextOnlyProvider("primary"))
        with self.assertRaises(ProviderRouteError):
            service.generate_structured("structured", schema={"type": "object"})
        missing = AIService(
            provider_router=ProviderRouter((ProviderRoute("text", ("not-registered",)),))
        )
        with self.assertRaises(ProviderRouteError):
            missing.generate_text("hello")

    def test_route_with_no_capable_provider_fails_before_provider_call(self):
        provider = TextOnlyProvider("text-only")
        service = AIService(
            provider_router=ProviderRouter((ProviderRoute("structured", ("text-only",)),))
        )
        service.register_provider(provider)
        with self.assertRaises(ProviderCapabilityError):
            service.generate_structured("structured", schema={"type": "object"})
        self.assertEqual(provider.calls, 0)

    def test_runtime_failures_use_explicit_fallback(self):
        primary = SequenceTextProvider("primary", (ProviderTimeoutError("timeout"),))
        backup = TextOnlyProvider("backup")
        service = AIService(
            provider_router=ProviderRouter((
                ProviderRoute(
                    "text",
                    ("primary", "backup"),
                    fallback_enabled=True,
                    retry_policy=RetryPolicy(max_attempts=2),
                ),
            ))
        )
        service.register_provider(primary)
        service.register_provider(backup)
        result = service.generate_text("hello")
        self.assertEqual(result.provider, "backup")
        self.assertEqual(primary.calls, 1)
        self.assertEqual(backup.calls, 1)

    def test_invalid_router_type_is_rejected(self):
        with self.assertRaises(TypeError):
            AIService(provider_router=object())



class SequenceTextProvider(TextOnlyProvider):
    def __init__(self, name, outcomes):
        super().__init__(name)
        self.outcomes = list(outcomes)

    def generate_text(self, request):
        self.calls += 1
        if self.outcomes:
            outcome = self.outcomes.pop(0)
            if isinstance(outcome, Exception):
                raise outcome
            return outcome
        return TextGenerationResponse(text=self.name, provider=self.name)


class ProviderRetryExecutionTests(unittest.TestCase):
    def test_retries_same_provider_with_bounded_exponential_backoff(self):
        provider = SequenceTextProvider("primary", (ProviderTimeoutError("timeout"), ProviderTimeoutError("timeout")))
        delays = []
        policy = RetryPolicy(max_attempts=3, base_delay_seconds=0.25, max_delay_seconds=0.3, multiplier=2.0)
        service = AIService(provider_router=ProviderRouter((ProviderRoute("text", ("primary",), retry_policy=policy),)), retry_sleep=delays.append)
        service.register_provider(provider)
        result = service.generate_text("retry")
        self.assertEqual(result.provider, "primary")
        self.assertEqual(provider.calls, 3)
        self.assertEqual(delays, [0.25, 0.3])

    def test_non_retryable_failure_stops_without_sleep_or_fallback(self):
        primary = SequenceTextProvider("primary", (ProviderAuthenticationError("denied"),))
        backup = TextOnlyProvider("backup")
        delays = []
        service = AIService(provider_router=ProviderRouter((ProviderRoute("text", ("primary", "backup"), fallback_enabled=True, retry_policy=RetryPolicy(max_attempts=2)),)), retry_sleep=delays.append)
        service.register_provider(primary)
        service.register_provider(backup)
        with self.assertRaises(ProviderAuthenticationError):
            service.generate_text("do not retry")
        self.assertEqual(primary.calls, 1)
        self.assertEqual(backup.calls, 0)
        self.assertEqual(delays, [])

    def test_fallback_advances_after_retryable_failure(self):
        primary = SequenceTextProvider("primary", (ProviderTimeoutError("timeout"),))
        backup = TextOnlyProvider("backup")
        delays = []
        policy = RetryPolicy(max_attempts=2, base_delay_seconds=0.1)
        service = AIService(provider_router=ProviderRouter((ProviderRoute("text", ("primary", "backup"), fallback_enabled=True, retry_policy=policy),)), retry_sleep=delays.append)
        service.register_provider(primary)
        service.register_provider(backup)
        result = service.generate_text("fallback")
        self.assertEqual(result.provider, "backup")
        self.assertEqual(primary.calls, 1)
        self.assertEqual(backup.calls, 1)
        self.assertEqual(delays, [0.1])

    def test_jitter_is_deterministic_when_random_source_is_injected(self):
        provider = SequenceTextProvider("primary", (ProviderTimeoutError("timeout"),))
        delays = []
        policy = RetryPolicy(max_attempts=2, base_delay_seconds=1.0, max_delay_seconds=2.0, jitter_ratio=0.5)
        service = AIService(provider_router=ProviderRouter((ProviderRoute("text", ("primary",), retry_policy=policy),)), retry_sleep=delays.append, retry_random=lambda: 0.75)
        service.register_provider(provider)
        service.generate_text("jitter")
        self.assertEqual(delays, [1.25])

    def test_legacy_default_provider_path_does_not_retry(self):
        provider = SequenceTextProvider("legacy", (ProviderTimeoutError("timeout"),))
        service = AIService(retry_sleep=lambda delay: self.fail("legacy path must not sleep"))
        service.register_provider(provider, default=True)
        with self.assertRaises(ProviderTimeoutError):
            service.generate_text("legacy")
        self.assertEqual(provider.calls, 1)


class SequenceStructuredProvider(StructuredProvider):
    def __init__(self, name, outcomes):
        super().__init__(name)
        self.outcomes = list(outcomes)

    def generate_structured(self, request):
        self.calls += 1
        if self.outcomes:
            outcome = self.outcomes.pop(0)
            if isinstance(outcome, Exception):
                raise outcome
            return outcome
        return StructuredGenerationResponse(value={"ok": True}, provider=self.name)


class SequenceToolCallingProvider(ToolCallingProviderStub):
    def __init__(self, name, outcomes):
        super().__init__(name)
        self.outcomes = list(outcomes)

    def generate_with_tools(self, request):
        self.calls += 1
        if self.outcomes:
            outcome = self.outcomes.pop(0)
            if isinstance(outcome, Exception):
                raise outcome
            return outcome
        return ToolCallingResponse(provider=self.name, content="tool route selected")


class ProviderRetryOperationCoverageTests(unittest.TestCase):
    def test_structured_output_falls_back_after_transient_provider_failure(self):
        primary = SequenceStructuredProvider("primary", (ProviderTimeoutError("timeout"),))
        backup = StructuredProvider("backup")
        service = AIService(provider_router=ProviderRouter((
            ProviderRoute("structured", ("primary", "backup"), fallback_enabled=True, retry_policy=RetryPolicy(max_attempts=2)),
        )))
        service.register_provider(primary)
        service.register_provider(backup)
        result = service.generate_structured("structured", schema={"type": "object", "properties": {"ok": {"type": "boolean"}}})
        self.assertEqual(result.provider, "backup")
        self.assertEqual(primary.calls, 1)
        self.assertEqual(backup.calls, 1)

    def test_native_tool_calling_falls_back_after_transient_provider_failure(self):
        primary = SequenceToolCallingProvider("primary", (ProviderTimeoutError("timeout"),))
        backup = ToolCallingProviderStub("backup")
        service = AIService(provider_router=ProviderRouter((
            ProviderRoute("tool_calling", ("primary", "backup"), fallback_enabled=True, retry_policy=RetryPolicy(max_attempts=2)),
        )))
        service.register_provider(primary)
        service.register_provider(backup)
        result = service.generate_with_tools(
            (ToolCallingMessage(role="user", content="call a tool"),),
            tools=(ToolDefinition("lookup", "Look up a value", {"type": "object", "properties": {}, "additionalProperties": False}),),
        )
        self.assertEqual(result.provider, "backup")
        self.assertEqual(primary.calls, 1)
        self.assertEqual(backup.calls, 1)

    def test_structured_validation_failure_does_not_trigger_fallback(self):
        primary = SequenceStructuredProvider("primary", (
            StructuredGenerationResponse(value={"ok": "not-a-boolean"}, provider="primary"),
        ))
        backup = StructuredProvider("backup")
        service = AIService(provider_router=ProviderRouter((
            ProviderRoute("structured", ("primary", "backup"), fallback_enabled=True, retry_policy=RetryPolicy(max_attempts=2)),
        )))
        service.register_provider(primary)
        service.register_provider(backup)
        with self.assertRaises(StructuredOutputValidationError):
            service.generate_structured("structured", schema={"type": "object", "properties": {"ok": {"type": "boolean"}}})
        self.assertEqual(primary.calls, 1)
        self.assertEqual(backup.calls, 0)


class ProviderCircuitBreakerAndTelemetryTests(unittest.TestCase):
    def test_circuit_opens_after_threshold_and_rejects_until_cooldown(self):
        now = [10.0]
        events = []
        provider = SequenceTextProvider("flaky", (ProviderTimeoutError("one"), ProviderTimeoutError("two")))
        policy = CircuitBreakerPolicy(failure_threshold=2, reset_timeout_seconds=5)
        service = AIService(
            provider_router=ProviderRouter((ProviderRoute("text", ("flaky",), retry_policy=RetryPolicy(max_attempts=1), circuit_breaker=policy),)),
            monotonic=lambda: now[0],
            event_callback=events.append,
        )
        service.register_provider(provider)
        for _ in range(2):
            with self.assertRaises(ProviderTimeoutError):
                service.generate_text("request")
        with self.assertRaises(ProviderCircuitOpenError):
            service.generate_text("blocked")
        self.assertEqual(provider.calls, 2)
        self.assertIn("circuit_opened", [event.event_type for event in events])
        self.assertIn("circuit_rejected", [event.event_type for event in events])
        now[0] += 5
        result = service.generate_text("probe")
        self.assertEqual(result.provider, "flaky")
        self.assertIn("circuit_half_open", [event.event_type for event in events])
        self.assertIn("circuit_closed", [event.event_type for event in events])

    def test_breaker_isolated_per_operation(self):
        now = [0.0]
        text_provider = SequenceTextProvider("shared", (ProviderTimeoutError("timeout"),))
        structured_provider = StructuredProvider("shared")
        service = AIService(
            provider_router=ProviderRouter((
                ProviderRoute("text", ("shared",), circuit_breaker=CircuitBreakerPolicy(failure_threshold=1)),
                ProviderRoute("structured", ("shared",), circuit_breaker=CircuitBreakerPolicy(failure_threshold=1)),
            )),
            monotonic=lambda: now[0],
        )
        service.register_provider(text_provider)
        # Replace the registry's provider with a combined provider exposing both capabilities.
        class CombinedProvider(SequenceTextProvider):
            def generate_structured(self, request):
                self.structured_calls += 1
                return StructuredGenerationResponse(value={"ok": True}, provider=self.name)
        combined = CombinedProvider("shared", (ProviderTimeoutError("timeout"),))
        combined.structured_calls = 0
        service = AIService(
            provider_router=ProviderRouter((
                ProviderRoute("text", ("shared",), circuit_breaker=CircuitBreakerPolicy(failure_threshold=1)),
                ProviderRoute("structured", ("shared",), circuit_breaker=CircuitBreakerPolicy(failure_threshold=1)),
            )),
            monotonic=lambda: now[0],
        )
        service.register_provider(combined)
        with self.assertRaises(ProviderTimeoutError):
            service.generate_text("fail text")
        result = service.generate_structured("ok", schema={"type": "object", "properties": {"ok": {"type": "boolean"}}})
        self.assertEqual(result.provider, "shared")
        self.assertEqual(combined.structured_calls, 1)

    def test_fallback_skips_open_provider_and_uses_backup(self):
        primary = SequenceTextProvider("primary", (ProviderTimeoutError("one"),))
        backup = TextOnlyProvider("backup")
        events = []
        breaker = CircuitBreakerPolicy(failure_threshold=1)
        service = AIService(
            provider_router=ProviderRouter((ProviderRoute("text", ("primary", "backup"), fallback_enabled=True, retry_policy=RetryPolicy(max_attempts=2), circuit_breaker=breaker),)),
            event_callback=events.append,
        )
        service.register_provider(primary)
        service.register_provider(backup)
        result = service.generate_text("fallback")
        self.assertEqual(result.provider, "backup")
        self.assertEqual(primary.calls, 1)
        self.assertEqual(backup.calls, 1)

    def test_lifecycle_events_are_safe_and_callback_errors_are_isolated(self):
        events = []
        provider = TextOnlyProvider("safe-provider")
        service = AIService(
            provider_router=ProviderRouter((ProviderRoute("text", ("safe-provider",)),)),
            event_callback=events.append,
        )
        service.register_provider(provider)
        service.generate_text("private prompt")
        self.assertEqual([e.event_type for e in events], ["route_selected", "attempt_started", "attempt_succeeded"])
        for event in events:
            self.assertIsInstance(event, ProviderLifecycleEvent)
            self.assertFalse(hasattr(event, "prompt"))
            self.assertFalse(hasattr(event, "request"))
        broken = AIService(
            provider_router=ProviderRouter((ProviderRoute("text", ("safe-provider",)),)),
            event_callback=lambda event: (_ for _ in ()).throw(RuntimeError("telemetry down")),
        )
        broken.register_provider(TextOnlyProvider("safe-provider"))
        self.assertEqual(broken.generate_text("still works").provider, "safe-provider")

    def test_half_open_allows_only_one_probe(self):
        now = [100.0]
        provider = TextOnlyProvider("probe")
        policy = CircuitBreakerPolicy(failure_threshold=1, reset_timeout_seconds=1)
        service = AIService(
            provider_router=ProviderRouter((ProviderRoute("text", ("probe",), circuit_breaker=policy),)),
            monotonic=lambda: now[0],
        )
        service.register_provider(provider)
        service._breaker_states[("probe", ProviderOperation.TEXT)] = {
            "state": "open", "failures": 1, "opened_at": 98.0, "probe_in_flight": False
        }
        self.assertTrue(service._breaker_allow(provider, ProviderOperation.TEXT, policy))
        self.assertFalse(service._breaker_allow(provider, ProviderOperation.TEXT, policy))

    def test_invalid_breaker_configuration_is_rejected(self):
        for kwargs in (
            {"failure_threshold": 0},
            {"failure_threshold": True},
            {"reset_timeout_seconds": 0},
            {"reset_timeout_seconds": float("nan")},
            {"failure_kinds": ("unknown-kind",)},
        ):
            with self.subTest(kwargs=kwargs):
                with self.assertRaises((TypeError, ValueError)):
                    CircuitBreakerPolicy(**kwargs)


if __name__ == "__main__":
    unittest.main()
