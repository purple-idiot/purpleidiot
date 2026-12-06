import json
import unittest

from idiot import quenting


class SyntheticBenchmarkPlugin:
    def __init__(self):
        self.calls = 0
        self._capabilities = quenting.PlatformModelCapabilities(
            "benchmark-model", "1.0", "superconducting", (),
            (quenting.ModelOutputSpec("frequency", "GHz"),),
        )

    @property
    def capabilities(self):
        return self._capabilities

    def validate(self, device):
        return quenting.PlatformModelValidationReport(
            self.capabilities.model_id, device.device_id
        )

    def evaluate(self, device):
        self.calls += 1
        return quenting.PlatformModelResult(
            self.capabilities.model_id, self.capabilities.version,
            device.device_id, device.platform,
            (quenting.PlatformModelOutput("frequency", 5.01, "GHz"),),
        )


class ReferenceValidationBenchmarkTests(unittest.TestCase):
    def setUp(self):
        self.plugin = SyntheticBenchmarkPlugin()
        self.device = quenting.DeviceDigitalTwin("device-1", "superconducting", 1)
        self.dataset = quenting.ReferenceDataset(
            "benchmark-reference", "v1", "superconducting", "synthetic fixture",
            (quenting.DeviceParameter("frequency_ref", 5.0, "GHz", "fixture"),),
        )
        self.manifest = quenting.ReferenceDatasetManifest(
            self.dataset, evidence_classification="synthetic"
        )
        self.mapping = (
            quenting.ReferenceOutputMapping(
                "frequency_ref", "frequency", "GHz", absolute_tolerance=0.02
            ),
        )

    def make_case(self, **overrides):
        values = dict(
            case_id="case-a", plugin=self.plugin, device=self.device,
            manifest=self.manifest, mappings=self.mapping, repetitions=3,
        )
        values.update(overrides)
        return quenting.ReferenceValidationBenchmarkCase(**values)

    def test_repeated_execution_retains_provenance_and_machine_report(self):
        report = self.make_case().run()
        self.assertEqual(self.plugin.calls, 3)
        self.assertEqual(report.repetitions, 3)
        self.assertEqual(report.dataset_id, "benchmark-reference")
        self.assertEqual(report.manifest_digest, self.manifest.content_digest)
        self.assertEqual(report.evidence_classification, "synthetic")
        self.assertTrue(report.all_contracts_valid)
        self.assertTrue(report.tolerance_passed)
        self.assertEqual(len(report.durations_seconds), 3)
        self.assertTrue(all(value >= 0 for value in report.durations_seconds))
        json.dumps(report.as_dict(), allow_nan=False)

    def test_suite_preserves_case_order_and_aggregates_results(self):
        second_plugin = SyntheticBenchmarkPlugin()
        second = self.make_case(case_id="case-b", plugin=second_plugin, repetitions=1)
        suite = quenting.ReferenceValidationBenchmarkSuite((self.make_case(), second))
        report = suite.run()
        self.assertEqual(report.case_count, 2)
        self.assertEqual([item.case_id for item in report.results], ["case-a", "case-b"])
        self.assertTrue(report.all_contracts_valid)
        self.assertTrue(report.tolerance_passed)
        json.dumps(report.as_dict(), allow_nan=False)

    def test_missing_tolerance_is_not_promoted_to_pass(self):
        mapping = (quenting.ReferenceOutputMapping("frequency_ref", "frequency", "GHz"),)
        report = self.make_case(mappings=mapping, repetitions=1).run()
        self.assertIsNone(report.tolerance_passed)

    def test_failed_tolerance_is_preserved_across_repetitions(self):
        plugin = SyntheticBenchmarkPlugin()
        report = self.make_case(
            plugin=plugin,
            mappings=(quenting.ReferenceOutputMapping(
                "frequency_ref", "frequency", "GHz", absolute_tolerance=0.001
            ),),
            repetitions=2,
        ).run()
        self.assertFalse(report.tolerance_passed)

    def test_invalid_inputs_and_duplicate_case_ids_are_rejected(self):
        with self.assertRaises(ValueError):
            self.make_case(repetitions=0)
        with self.assertRaises(ValueError):
            self.make_case(repetitions=True)
        case = self.make_case()
        with self.assertRaises(ValueError):
            quenting.ReferenceValidationBenchmarkSuite((case, case))

    def test_incompatible_device_fails_before_evaluation(self):
        plugin = SyntheticBenchmarkPlugin()
        case = self.make_case(
            plugin=plugin,
            device=quenting.DeviceDigitalTwin("device-b", "photonic", 1),
        )
        with self.assertRaisesRegex(ValueError, "incompatible inputs"):
            case.run()
        self.assertEqual(plugin.calls, 0)

    def test_invalid_plugin_validation_report_is_rejected(self):
        class BadPlugin(SyntheticBenchmarkPlugin):
            def validate(self, device):
                return object()
        with self.assertRaises(TypeError):
            self.make_case(plugin=BadPlugin(), repetitions=1).run()

    def test_timing_is_observational_and_no_performance_threshold_is_applied(self):
        report = self.make_case(repetitions=2).run()
        self.assertEqual(len(report.durations_seconds), 2)
        self.assertIsInstance(report.durations_seconds[0], float)


if __name__ == "__main__":
    unittest.main()
