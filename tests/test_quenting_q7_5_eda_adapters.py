import unittest

from idiot.quenting import (
    EDAAdapterCapabilities, EDAArtifact, EDARunRequest, EDARunResult, EDARunner,
    DesignRule, DesignRuleDeck, PDKManifest, TechnologyLayer,
)


def _pdk():
    return PDKManifest(
        "eda-demo", "rev-1", "um",
        (TechnologyLayer("M1", 1, 0, "metal"),),
        "synthetic Q7.5 fixture",
    )


def _deck(pdk):
    return DesignRuleDeck(
        "demo-rules", "r1", pdk.pdk_id, pdk.revision, pdk.digest(),
        "synthetic rule fixture",
        (DesignRule("M1.WIDTH", "min_width", 0.2, "um", "layer", ("M1",),
                    source_reference="rules#M1.WIDTH"),),
    )


def _sha(char):
    return char * 64


class _Adapter:
    capabilities = EDAAdapterCapabilities(
        "fixture-adapter", "1.2", "synthetic-eda", "2026.1", ("drc", "lvs")
    )

    def __init__(self, status="passed", request_digest=None, operation="drc"):
        self.status = status
        self.request_digest = request_digest
        self.operation = operation

    def run(self, request):
        return EDARunResult(
            self.operation, self.capabilities.adapter_id,
            self.capabilities.adapter_version, self.capabilities.tool_name,
            self.capabilities.tool_version,
            self.request_digest or request.digest(), self.status,
            1 if self.status == "violations" else 0,
            (EDAArtifact("report.json", "report", "artifact://report", "application/json", _sha("a")),),
            (EDAArtifact("run.log", "log", "artifact://log", "text/plain", _sha("b")),),
            "synthetic provider result",
        )


def _request(operation="drc"):
    pdk = _pdk()
    return EDARunRequest(
        "run-001", operation, "chip-demo", "design-rev-3", pdk, _sha("c"),
        netlist_digest=_sha("d") if operation == "lvs" else "",
        rule_deck=_deck(pdk) if operation == "drc" else None,
        options={"threads": 2, "seed": 17},
    )


class EDARunContractTests(unittest.TestCase):
    def test_explicit_drc_adapter_pass_is_accepted_with_reproducible_evidence(self):
        request = _request()
        report = EDARunner().run(request, _Adapter())
        self.assertTrue(report.accepted)
        self.assertTrue(report.passed)
        self.assertEqual(report.status, "passed")
        self.assertEqual(report.request_digest, request.digest())
        self.assertEqual(len(report.report_artifacts), 1)
        self.assertEqual(len(report.log_artifacts), 1)
        self.assertEqual(report.as_dict()["scope"],
                         "provider_reported_software_execution_contract_not_independent_foundry_signoff")

    def test_lvs_requires_netlist_digest_and_accepts_explicit_lvs_adapter(self):
        with self.assertRaises(ValueError):
            EDARunRequest("r", "lvs", "d", "rev", _pdk(), _sha("c"))
        report = EDARunner().run(_request("lvs"), _Adapter(operation="lvs"))
        self.assertTrue(report.passed)

    def test_drc_requires_rule_deck_bound_to_exact_pdk(self):
        pdk = _pdk()
        bad_pdk = PDKManifest("other", "r2", "um",
                              (TechnologyLayer("M1", 1, 0, "metal"),), "other")
        bad_deck = _deck(bad_pdk)
        with self.assertRaises(ValueError):
            EDARunRequest("r", "drc", "d", "rev", pdk, _sha("c"),
                          rule_deck=bad_deck)

    def test_violations_are_accepted_results_but_never_passes(self):
        report = EDARunner().run(_request(), _Adapter(status="violations"))
        self.assertTrue(report.accepted)
        self.assertFalse(report.passed)
        self.assertEqual(report.violation_count, 1)

    def test_adapter_must_explicitly_support_requested_operation(self):
        class DRCOnly:
            capabilities = EDAAdapterCapabilities("drc-only", "1", "tool", "1", ("drc",))
            def run(self, request):
                raise AssertionError("must not execute unsupported operation")
        report = EDARunner().run(_request("lvs"), DRCOnly())
        self.assertFalse(report.accepted)
        self.assertIn("unsupported_operation", {item.code for item in report.errors})

    def test_mismatched_request_digest_is_rejected(self):
        report = EDARunner().run(_request(), _Adapter(request_digest=_sha("e")))
        self.assertFalse(report.accepted)
        self.assertIn("result_identity_mismatch", {item.code for item in report.errors})

    def test_provider_exception_fails_closed(self):
        class Broken:
            capabilities = _Adapter.capabilities
            def run(self, request):
                raise RuntimeError("provider unavailable")
        report = EDARunner().run(_request(), Broken())
        self.assertFalse(report.accepted)
        self.assertFalse(report.passed)
        self.assertIn("adapter_execution_failed", {item.code for item in report.errors})

    def test_missing_logs_and_inconsistent_status_are_rejected(self):
        with self.assertRaises(ValueError):
            EDARunResult("drc", "a", "1", "tool", "1", _sha("a"), "passed", 0,
                         (EDAArtifact("r", "report", "uri:r", "application/json", _sha("b")),),
                         (), "no log")
        with self.assertRaises(ValueError):
            EDARunResult("drc", "a", "1", "tool", "1", _sha("a"), "passed", 1,
                         (EDAArtifact("r", "report", "uri:r", "application/json", _sha("b")),),
                         (EDAArtifact("l", "log", "uri:l", "text/plain", _sha("c")),), "bad")

    def test_unknown_status_and_invalid_artifact_digest_fail_closed_at_construction(self):
        with self.assertRaises(ValueError):
            EDAArtifact("report", "report", "uri:r", "application/json", "not-a-digest")
        with self.assertRaises(ValueError):
            EDARunResult("drc", "a", "1", "tool", "1", _sha("a"), "success", 0, (), (), "bad")


if __name__ == "__main__":
    unittest.main()
