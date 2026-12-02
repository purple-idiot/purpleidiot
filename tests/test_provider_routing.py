import math
import unittest

from idiot.ai import (
    ProviderFailureKind,
    ProviderOperation,
    ProviderRoute,
    ProviderRouter,
    RetryPolicy,
)
from idiot.exceptions import ProviderRouteError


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


if __name__ == "__main__":
    unittest.main()
