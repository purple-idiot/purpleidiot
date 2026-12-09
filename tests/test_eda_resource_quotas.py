import unittest

from idiot.eda import (
    RESOURCE_QUOTA_SCHEMA_VERSION,
    ResourceQuota,
    ResourceUsage,
    ResourceQuotaDecision,
    evaluate_resource_quota,
)


def make_quota(**kwargs):
    values = {
        "wall_time_seconds": 3600,
        "memory_bytes": 2_000_000_000,
        "disk_bytes": 10_000_000_000,
        "output_bytes": 500_000_000,
        "concurrency": 4,
        "cancellation_grace_seconds": 30,
    }
    values.update(kwargs)
    return ResourceQuota(**values)


def make_usage(**kwargs):
    values = {
        "elapsed_seconds": 120,
        "memory_bytes": 500_000_000,
        "disk_bytes": 1_000_000_000,
        "output_bytes": 10_000_000,
        "active_jobs": 2,
    }
    values.update(kwargs)
    return ResourceUsage(**values)


class ResourceQuotaContractTests(unittest.TestCase):
    def test_public_exports_and_schema_version(self):
        self.assertEqual(RESOURCE_QUOTA_SCHEMA_VERSION, "1.0")
        self.assertIs(ResourceQuota, type(make_quota()))
        self.assertIs(ResourceUsage, type(make_usage()))
        self.assertTrue(callable(evaluate_resource_quota))

    def test_quota_is_immutable_and_digest_is_stable(self):
        quota = make_quota()
        self.assertEqual(quota.digest(), make_quota().digest())
        self.assertEqual(len(quota.digest()), 64)
        self.assertEqual(quota.as_dict()["concurrency"], 4)
        with self.assertRaises(AttributeError):
            quota.concurrency = 9
        self.assertNotEqual(quota.digest(), make_quota(concurrency=5).digest())

    def test_quota_rejects_zero_negative_bool_float_and_unknown_schema(self):
        for field in (
            "wall_time_seconds", "memory_bytes", "disk_bytes",
            "output_bytes", "concurrency",
        ):
            for value in (0, -1, True, 1.5):
                with self.subTest(field=field, value=value):
                    with self.assertRaises(ValueError):
                        make_quota(**{field: value})
        for value in (-1, True, 1.5):
            with self.assertRaises(ValueError):
                make_quota(cancellation_grace_seconds=value)
        with self.assertRaises(ValueError):
            make_quota(schema_version="99")

    def test_usage_rejects_invalid_measurements(self):
        for field in (
            "elapsed_seconds", "memory_bytes", "disk_bytes",
            "output_bytes", "active_jobs",
        ):
            for value in (-1, True, 1.5):
                with self.subTest(field=field, value=value):
                    with self.assertRaises(ValueError):
                        make_usage(**{field: value})

    def test_cancellation_measurement_must_match_cancellation_state(self):
        with self.assertRaises(ValueError):
            make_usage(cancellation_elapsed_seconds=1)
        with self.assertRaises(ValueError):
            make_usage(cancellation_requested=True)
        with self.assertRaises(TypeError):
            make_usage(cancellation_requested=1)
        with self.assertRaises(ValueError):
            make_usage(cancellation_requested=True, cancellation_elapsed_seconds=-1)

    def test_usage_and_quota_acceptance_at_exact_limits(self):
        quota = make_quota(
            wall_time_seconds=10, memory_bytes=100, disk_bytes=200,
            output_bytes=50, concurrency=2, cancellation_grace_seconds=3,
        )
        usage = make_usage(
            elapsed_seconds=10, memory_bytes=100, disk_bytes=200,
            output_bytes=50, active_jobs=2,
        )
        decision = evaluate_resource_quota(quota, usage)
        self.assertTrue(decision.within_limits)
        self.assertTrue(decision.admission_allowed)
        self.assertFalse(decision.terminate_execution)
        self.assertEqual(decision.quota_digest, quota.digest())

    def test_each_consumption_limit_is_reported_and_requires_termination(self):
        quota = make_quota(
            wall_time_seconds=10, memory_bytes=100, disk_bytes=200,
            output_bytes=50, concurrency=2,
        )
        cases = (
            ("elapsed_seconds", 11, "wall_time_seconds"),
            ("memory_bytes", 101, "memory_bytes"),
            ("disk_bytes", 201, "disk_bytes"),
            ("output_bytes", 51, "output_bytes"),
        )
        for field, value, expected in cases:
            with self.subTest(limit=expected):
                usage_values = {
                    "elapsed_seconds": 1, "memory_bytes": 10, "disk_bytes": 20,
                    "output_bytes": 5, "active_jobs": 1,
                }
                usage_values[field] = value
                decision = evaluate_resource_quota(
                    quota, make_usage(**usage_values)
                )
                self.assertEqual(decision.exceeded_limits, (expected,))
                self.assertFalse(decision.within_limits)
                self.assertTrue(decision.terminate_execution)

    def test_concurrency_excess_denies_admission_without_killing_running_jobs(self):
        decision = evaluate_resource_quota(
            make_quota(concurrency=2), make_usage(active_jobs=3)
        )
        self.assertEqual(decision.exceeded_limits, ("concurrency",))
        self.assertFalse(decision.admission_allowed)
        self.assertFalse(decision.terminate_execution)

    def test_cancel_grace_is_enforced_only_after_cancellation_request(self):
        quota = make_quota(cancellation_grace_seconds=5)
        at_grace = make_usage(
            cancellation_requested=True, cancellation_elapsed_seconds=5
        )
        self.assertTrue(evaluate_resource_quota(quota, at_grace).within_limits)
        after_grace = make_usage(
            cancellation_requested=True, cancellation_elapsed_seconds=6
        )
        decision = evaluate_resource_quota(quota, after_grace)
        self.assertEqual(decision.exceeded_limits, ("cancellation_grace_seconds",))
        self.assertTrue(decision.terminate_execution)

    def test_zero_cancellation_grace_is_valid_and_immediate(self):
        decision = evaluate_resource_quota(
            make_quota(cancellation_grace_seconds=0),
            make_usage(cancellation_requested=True, cancellation_elapsed_seconds=1),
        )
        self.assertTrue(decision.terminate_execution)

    def test_multiple_exceeded_limits_are_deterministic(self):
        decision = evaluate_resource_quota(
            make_quota(wall_time_seconds=1, memory_bytes=1, concurrency=1),
            make_usage(elapsed_seconds=2, memory_bytes=2, active_jobs=2),
        )
        self.assertEqual(
            decision.exceeded_limits,
            ("wall_time_seconds", "memory_bytes", "concurrency"),
        )
        self.assertTrue(decision.terminate_execution)
        self.assertFalse(decision.admission_allowed)

    def test_decision_is_immutable_and_serializable(self):
        decision = evaluate_resource_quota(make_quota(), make_usage())
        self.assertTrue(decision.as_dict()["admission_allowed"])
        with self.assertRaises(AttributeError):
            decision.terminate_execution = True
        with self.assertRaises(ValueError):
            ResourceQuotaDecision("bad", (), False)
        with self.assertRaises(ValueError):
            ResourceQuotaDecision(make_quota().digest(), ("unknown",), True)

    def test_evaluator_rejects_untyped_inputs(self):
        with self.assertRaises(TypeError):
            evaluate_resource_quota({}, make_usage())
        with self.assertRaises(TypeError):
            evaluate_resource_quota(make_quota(), {})


if __name__ == "__main__":
    unittest.main()
