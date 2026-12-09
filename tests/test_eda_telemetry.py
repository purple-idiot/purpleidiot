import unittest

from idiot.eda import (
    TELEMETRY_SCHEMA_VERSION, TelemetryEvent, MetricDescriptor,
    MetricObservation, AdapterHealthSnapshot, HealthDiagnostic,
    DiagnosticsReport, MemoryTelemetrySink, build_diagnostics_report,
)


NOW = "2026-12-09T12:00:00+00:00"


class TelemetryContractTests(unittest.TestCase):
    def test_public_exports_and_schema_version(self):
        self.assertEqual(TELEMETRY_SCHEMA_VERSION, "1.0")
        self.assertTrue(callable(build_diagnostics_report))
        self.assertIsInstance(MemoryTelemetrySink(), MemoryTelemetrySink)

    def test_event_redacts_sensitive_keys_and_inline_credentials(self):
        event = TelemetryEvent.create(
            "job.failed", NOW, "error", "eda.jobs",
            attributes={
                "password": "do-not-leak",
                "nested": {"access_token": "also-secret"},
                "message": "provider returned Bearer abc.def.ghi",
                "api_key_note": "credential",
            },
        )
        encoded = str(event.as_dict())
        self.assertNotIn("do-not-leak", encoded)
        self.assertNotIn("also-secret", encoded)
        self.assertNotIn("abc.def.ghi", encoded)
        self.assertIn("[REDACTED]", encoded)

    def test_event_attribute_access_returns_detached_copy(self):
        event = TelemetryEvent.create(
            "job.started", NOW, "info", "eda.jobs", {"safe": "value"}
        )
        attributes = event.attributes
        attributes["safe"] = "mutated"
        self.assertEqual(event.attributes["safe"], "value")
        with self.assertRaises(AttributeError):
            event.severity = "critical"

    def test_event_rejects_invalid_schema_severity_timestamp_and_component(self):
        with self.assertRaises(ValueError):
            TelemetryEvent("job.started", NOW, "trace", "eda.jobs")
        with self.assertRaises(ValueError):
            TelemetryEvent("job.started", "2026-12-09T12:00:00", "info", "eda.jobs")
        with self.assertRaises(ValueError):
            TelemetryEvent("job started", NOW, "info", "eda.jobs")
        with self.assertRaises(ValueError):
            TelemetryEvent("job.started", NOW, "info", "bad component", schema_version="2")

    def test_event_rejects_non_json_and_oversized_attributes(self):
        with self.assertRaises(ValueError):
            TelemetryEvent.create("event", NOW, "info", "core", {"bad": object()})
        with self.assertRaises(ValueError):
            TelemetryEvent.create("event", NOW, "info", "core", {"n": float("nan")})
        bounded = TelemetryEvent.create(
            "event", NOW, "info", "core", {"large": "x" * 9000}
        )
        self.assertLessEqual(len(bounded.attributes["large"]), 4096)

    def test_metric_descriptor_validates_kind_and_bounded_labels(self):
        descriptor = MetricDescriptor(
            "adapter.calls", "counter", "calls", label_keys=("adapter", "operation")
        )
        self.assertEqual(descriptor.label_keys, ("adapter", "operation"))
        with self.assertRaises(ValueError):
            MetricDescriptor("calls", "unknown", "calls")
        with self.assertRaises(ValueError):
            MetricDescriptor("calls", "counter", "calls", label_keys=("job_id",))
        with self.assertRaises(ValueError):
            MetricDescriptor("calls", "counter", "calls", label_keys=tuple("l{}".format(i) for i in range(6)))

    def test_metric_observations_require_finite_values_and_safe_labels(self):
        with self.assertRaises(ValueError):
            MetricObservation("calls", "counter", "calls", float("inf"), NOW)
        with self.assertRaises(ValueError):
            MetricObservation("calls", "counter", "calls", -1, NOW)
        with self.assertRaises(ValueError):
            MetricObservation("calls", "gauge", "items", True, NOW)
        with self.assertRaises(ValueError):
            MetricObservation("calls", "gauge", "items", 1, NOW, (("job_id", "123"),))

    def test_sink_enforces_descriptor_label_contract(self):
        sink = MemoryTelemetrySink()
        descriptor = MetricDescriptor(
            "adapter.calls", "counter", "calls", label_keys=("adapter",)
        )
        with self.assertRaises(ValueError):
            sink.record_metric(descriptor, 1, NOW, {})
        observation = sink.record_metric(descriptor, 2, NOW, {"adapter": "kicad"})
        self.assertEqual(observation.value, 2)
        self.assertEqual(dict(observation.labels), {"adapter": "kicad"})

    def test_health_snapshot_is_explicit_and_immutable(self):
        health = AdapterHealthSnapshot(
            "kicad", "1.0", NOW, "degraded",
            capabilities=("erc", "export"), reason_codes=("license_missing",),
        )
        self.assertEqual(health.status, "degraded")
        with self.assertRaises(AttributeError):
            health.status = "healthy"
        with self.assertRaises(ValueError):
            AdapterHealthSnapshot("kicad", "1.0", NOW, "online")

    def test_diagnostics_distinguishes_fresh_stale_and_future(self):
        fresh = AdapterHealthSnapshot("fresh", "1", NOW, "healthy")
        stale = AdapterHealthSnapshot("stale", "1", "2026-12-09T11:00:00+00:00", "degraded")
        future = AdapterHealthSnapshot("future", "1", "2026-12-09T13:00:00+00:00", "unknown")
        report = build_diagnostics_report(
            [], [], [future, stale, fresh], NOW, max_health_age_seconds=60
        )
        result = report.as_dict()
        self.assertEqual(result["health_freshness_counts"], {
            "fresh": 1, "stale": 1, "future": 1,
        })
        self.assertEqual(result["health_status_counts"]["degraded"], 1)
        self.assertEqual([item["health"]["adapter_id"] for item in result["health"]], [
            "fresh", "future", "stale",
        ])

    def test_diagnostics_rejects_invalid_records_and_age(self):
        with self.assertRaises(ValueError):
            build_diagnostics_report([], [], [], NOW, max_health_age_seconds=-1)
        with self.assertRaises(TypeError):
            build_diagnostics_report([{}], [], [], NOW)
        with self.assertRaises(TypeError):
            build_diagnostics_report([], [{}], [], NOW)
        with self.assertRaises(TypeError):
            build_diagnostics_report([], [], [{}], NOW)

    def test_memory_sink_is_bounded_and_returns_detached_tuples(self):
        sink = MemoryTelemetrySink(max_records=2)
        for index in range(3):
            sink.record_event(TelemetryEvent.create(
                "job.progress", NOW, "info", "eda.jobs", {"step": index}
            ))
        snapshot = sink.snapshot()
        self.assertEqual(len(snapshot["events"]), 2)
        self.assertEqual(snapshot["events"][0].attributes["step"], 1)
        with self.assertRaises(ValueError):
            MemoryTelemetrySink(max_records=0)

    def test_sink_replaces_health_by_adapter_and_bounds_entries(self):
        sink = MemoryTelemetrySink(max_records=2)
        sink.set_adapter_health(AdapterHealthSnapshot("a", "1", NOW, "healthy"))
        sink.set_adapter_health(AdapterHealthSnapshot("a", "2", NOW, "degraded"))
        sink.set_adapter_health(AdapterHealthSnapshot("b", "1", NOW, "unknown"))
        sink.set_adapter_health(AdapterHealthSnapshot("c", "1", NOW, "healthy"))
        snapshot = sink.snapshot()
        self.assertEqual(len(snapshot["health"]), 2)
        self.assertEqual(snapshot["health"][0].adapter_id, "b")
        self.assertEqual(snapshot["health"][1].adapter_id, "c")

    def test_health_report_preserves_unknown_status_even_when_stale(self):
        health = AdapterHealthSnapshot(
            "remote", "2", "2026-12-09T10:00:00+00:00", "unknown",
            reason_codes=("heartbeat_missing",),
        )
        report = build_diagnostics_report([], [], [health], NOW, 10)
        item = report.as_dict()["health"][0]
        self.assertEqual(item["health"]["status"], "unknown")
        self.assertEqual(item["freshness"], "stale")

    def test_metric_observation_rejects_unsorted_or_duplicate_labels(self):
        with self.assertRaises(ValueError):
            MetricObservation("calls", "gauge", "count", 1, NOW, (("z", "1"), ("a", "2")))
        with self.assertRaises(ValueError):
            MetricObservation("calls", "gauge", "count", 1, NOW, (("a", "1"), ("a", "2")))


if __name__ == "__main__":
    unittest.main()
