import unittest

from idiot.eda import (
    ApiVersion,
    DeprecationNotice,
    UEIF_API_VERSION,
    evaluate_deprecation,
    negotiate_api_compatibility,
)


class ApiVersionTests(unittest.TestCase):
    def test_current_api_version_is_explicit(self):
        self.assertEqual(UEIF_API_VERSION, "1.0.0")

    def test_parse_and_order_versions(self):
        self.assertEqual(str(ApiVersion.parse("1.2.3")), "1.2.3")
        self.assertLess(ApiVersion.parse("1.2.3"), ApiVersion.parse("1.2.4"))
        self.assertLess(ApiVersion.parse("1.9.9"), ApiVersion.parse("2.0.0"))

    def test_rejects_malformed_versions_and_leading_zeroes(self):
        for value in ("1", "1.2", "01.2.3", "1.02.3", "1.2.3-beta", "v1.2.3"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    ApiVersion.parse(value)

    def test_rejects_non_string_version(self):
        with self.assertRaises(TypeError):
            ApiVersion.parse(1)

    def test_version_components_must_be_non_negative_integers(self):
        with self.assertRaises(ValueError):
            ApiVersion(True, 0, 0)
        with self.assertRaises(ValueError):
            ApiVersion(1, -1, 0)


class ApiNegotiationTests(unittest.TestCase):
    def test_host_inside_inclusive_adapter_range_is_compatible(self):
        result = negotiate_api_compatibility("1.2.0", "1.1.0", "1.2.0")
        self.assertTrue(result.compatible)
        self.assertEqual(result.as_dict()["host_version"], "1.2.0")

    def test_host_below_minimum_is_incompatible(self):
        result = negotiate_api_compatibility("1.0.9", "1.1.0", "1.4.0")
        self.assertFalse(result.compatible)
        self.assertIn("below", result.reason)

    def test_host_above_maximum_is_incompatible(self):
        result = negotiate_api_compatibility("1.5.0", "1.1.0", "1.4.9")
        self.assertFalse(result.compatible)
        self.assertIn("exceeds", result.reason)

    def test_major_mismatch_is_incompatible(self):
        result = negotiate_api_compatibility("2.0.0", "1.0.0", "1.9.9")
        self.assertFalse(result.compatible)
        self.assertIn("major", result.reason)

    def test_rejects_reversed_or_cross_major_ranges(self):
        with self.assertRaisesRegex(ValueError, "minimum_version"):
            negotiate_api_compatibility("1.0.0", "1.2.0", "1.1.0")
        with self.assertRaisesRegex(ValueError, "one major"):
            negotiate_api_compatibility("1.0.0", "1.0.0", "2.0.0")


class DeprecationPolicyTests(unittest.TestCase):
    def setUp(self):
        self.notice = DeprecationNotice(
            "legacy_submit", "1.2.0", "1.5.0", "submit",
        )

    def test_notice_is_active_before_deprecation_version(self):
        state = evaluate_deprecation(self.notice, "1.1.9")
        self.assertEqual(state.status, "active")

    def test_notice_is_deprecated_until_removal_version(self):
        state = evaluate_deprecation(self.notice, "1.4.9")
        self.assertEqual(state.status, "deprecated")
        self.assertEqual(state.replacement, "submit")

    def test_notice_reaches_removal_due_at_target_version(self):
        state = evaluate_deprecation(self.notice, "1.5.0")
        self.assertEqual(state.status, "removal_due")
        self.assertEqual(state.as_dict()["symbol"], "legacy_submit")

    def test_invalid_notice_schedule_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "later"):
            DeprecationNotice("legacy", "1.5.0", "1.5.0")
        with self.assertRaisesRegex(ValueError, "one major"):
            DeprecationNotice("legacy", "1.5.0", "2.0.0")

    def test_evaluator_requires_typed_notice(self):
        with self.assertRaises(TypeError):
            evaluate_deprecation({}, "1.0.0")


if __name__ == "__main__":
    unittest.main()
