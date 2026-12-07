import unittest

from idiot.quenting.multiphysics import (
    MultiphysicsArtifact, MultiphysicsCapabilities, MultiphysicsRequest,
    MultiphysicsResult, MultiphysicsRunner,
)


D = "a" * 64
P = "b" * 64


def request(kind="thermal", inputs=None, package_profile=None):
    return MultiphysicsRequest(
        "analysis-1", kind, "chip-1", "rev-3", D, P,
        inputs if inputs is not None else {"ambient_k": 300.0},
        {"source": "synthetic-test-fixture", "revision": "1"},
        package_profile if package_profile is not None else
        ({"stackup": "test-stackup", "revision": "A"} if kind == "packaging" else {}),
    )


class FakeAdapter:
    capabilities = MultiphysicsCapabilities(
        "test-adapter", "1.2", "synthetic-solver", "0.9",
        ("electromagnetic", "optical", "thermal", "packaging"),
        {"thermal": ["ambient_k"], "packaging": ["board_outline"]},
    )

    def __init__(self, result_factory=None):
        self.result_factory = result_factory

    def run(self, req):
        if self.result_factory:
            return self.result_factory(req)
        return MultiphysicsResult(
            req.analysis_kind, "test-adapter", "1.2", "synthetic-solver", "0.9",
            req.digest(), "completed",
            (
                MultiphysicsArtifact("report.json", "package_report" if req.analysis_kind == "packaging" else "report",
                                    "artifact://report", "application/json", D),
                MultiphysicsArtifact("run.log", "log", "artifact://log", "text/plain", P),
            ), "Synthetic contract fixture completed",
        )


class MultiphysicsContractTests(unittest.TestCase):
    def test_all_analysis_domains_accept_explicit_requests(self):
        for kind in ("electromagnetic", "optical", "thermal", "packaging"):
            req = request(kind)
            self.assertEqual(req.analysis_kind, kind)
            self.assertEqual(len(req.digest()), 64)

    def test_packaging_requires_explicit_profile(self):
        with self.assertRaises(ValueError):
            request("packaging", package_profile={})

    def test_non_packaging_rejects_package_profile(self):
        with self.assertRaises(ValueError):
            MultiphysicsRequest("a", "thermal", "d", "r", D, P, {}, {"src": "x"},
                                {"stackup": "not-applicable"})

    def test_invalid_digest_rejected(self):
        with self.assertRaises(ValueError):
            MultiphysicsRequest("a", "thermal", "d", "r", "bad", P, {}, {"src": "x"})

    def test_empty_provenance_rejected(self):
        with self.assertRaises(ValueError):
            MultiphysicsRequest("a", "thermal", "d", "r", D, P, {}, {})

    def test_non_finite_input_rejected(self):
        with self.assertRaises(ValueError):
            request(inputs={"ambient_k": float("nan")})

    def test_digest_is_stable_for_mapping_order(self):
        first = request(inputs={"a": 1, "b": 2})
        second = request(inputs={"b": 2, "a": 1})
        self.assertEqual(first.digest(), second.digest())

    def test_successful_explicit_adapter_run(self):
        report = MultiphysicsRunner().run(request(), FakeAdapter())
        self.assertTrue(report.accepted)
        self.assertTrue(report.passed)
        self.assertEqual(report.status, "completed")
        self.assertEqual(len(report.result_digest), 64)

    def test_missing_required_inputs_fail_before_provider_call(self):
        report = MultiphysicsRunner().run(request(inputs={}), FakeAdapter())
        self.assertFalse(report.accepted)
        self.assertIn("missing_required_inputs:ambient_k", report.errors)

    def test_unsupported_kind_fails_closed(self):
        class ThermalOnly:
            capabilities = MultiphysicsCapabilities("a", "1", "t", "1", ("thermal",))
        report = MultiphysicsRunner().run(request("optical"), ThermalOnly())
        self.assertFalse(report.accepted)
        self.assertIn("unsupported_analysis_kind", report.errors)

    def test_request_digest_mismatch_rejected(self):
        def wrong(req):
            return MultiphysicsResult(
                req.analysis_kind, "test-adapter", "1.2", "synthetic-solver", "0.9",
                P, "completed",
                (MultiphysicsArtifact("r", "report", "x", "application/json", D),
                 MultiphysicsArtifact("l", "log", "y", "text/plain", P)), "wrong digest")
        report = MultiphysicsRunner().run(request(), FakeAdapter(wrong))
        self.assertFalse(report.accepted)
        self.assertIn("request_digest_mismatch", report.errors)

    def test_adapter_identity_mismatch_rejected(self):
        def wrong(req):
            return MultiphysicsResult(
                req.analysis_kind, "other", "1", "other-tool", "1", req.digest(),
                "completed",
                (MultiphysicsArtifact("r", "report", "x", "application/json", D),
                 MultiphysicsArtifact("l", "log", "y", "text/plain", P)), "wrong identity")
        report = MultiphysicsRunner().run(request(), FakeAdapter(wrong))
        self.assertFalse(report.accepted)
        self.assertIn("adapter_identity_mismatch", report.errors)

    def test_adapter_exception_is_reported(self):
        class Broken(FakeAdapter):
            def run(self, req):
                raise RuntimeError("private provider detail")
        report = MultiphysicsRunner().run(request(), Broken())
        self.assertFalse(report.accepted)
        self.assertIn("adapter_exception:RuntimeError", report.errors)

    def test_completed_result_requires_report_and_log(self):
        with self.assertRaises(ValueError):
            MultiphysicsResult("thermal", "a", "1", "t", "1", D, "completed",
                               (), "missing artifacts")

    def test_artifact_digest_must_be_sha256(self):
        with self.assertRaises(ValueError):
            MultiphysicsArtifact("r", "report", "x", "application/json", "bad")


if __name__ == "__main__":
    unittest.main()
