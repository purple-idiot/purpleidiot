import unittest

from idiot.quenting.physical_design_release import (
    CORE_REQUIRED_EVIDENCE, PhysicalDesignEvidence, PhysicalDesignEvidenceBundle,
    PhysicalDesignReleaseGate, PhysicalDesignReleaseRequest,
)


D = "a" * 64
P = "b" * 64


def request(required=None):
    return PhysicalDesignReleaseRequest(
        "release-01", "chip-alpha", "rev-12", "pdk-demo", "r4", D,
        tuple(required) if required is not None else CORE_REQUIRED_EVIDENCE,
        metadata={"fixture": "synthetic-contract-test"},
    )


def evidence(kind, evidence_id=None, status="passed", design_id="chip-alpha",
             revision="rev-12", pdk_id="pdk-demo", pdk_revision="r4",
             pdk_digest=D, independent=None):
    if independent is None:
        independent = kind in ("independent_review", "foundry_signoff")
    return PhysicalDesignEvidence(
        evidence_id or "ev-" + kind, kind, status, design_id, revision,
        pdk_id, pdk_revision, pdk_digest, "synthetic-test-provider", kind + ".json",
        "artifact://synthetic/" + kind, P,
        {"fixture": "synthetic", "provider_revision": "1"},
        independent=independent,
    )


def complete_evidence():
    return tuple(evidence(kind) for kind in CORE_REQUIRED_EVIDENCE)


class PhysicalDesignReleaseGateTests(unittest.TestCase):
    def test_default_request_requires_full_q7_core_evidence(self):
        req = request()
        self.assertEqual(set(req.required_evidence_kinds), set(CORE_REQUIRED_EVIDENCE))

    def test_cannot_omit_core_evidence_categories(self):
        with self.assertRaises(ValueError):
            request(required=("pdk_manifest", "geometry"))

    def test_rejects_unknown_or_duplicate_required_categories(self):
        with self.assertRaises(ValueError):
            request(required=CORE_REQUIRED_EVIDENCE + ("unknown",))
        with self.assertRaises(ValueError):
            request(required=CORE_REQUIRED_EVIDENCE + ("drc",))

    def test_complete_core_evidence_passes_checklist(self):
        report = PhysicalDesignReleaseGate().evaluate(request(), complete_evidence())
        self.assertTrue(report.accepted)
        self.assertTrue(report.passed)
        self.assertEqual(report.decision, "evidence_complete_external_review_required")
        self.assertEqual(report.missing_evidence_kinds, ())
        self.assertEqual(report.evidence_count, len(CORE_REQUIRED_EVIDENCE))

    def test_missing_evidence_blocks_release(self):
        records = tuple(item for item in complete_evidence() if item.evidence_kind != "lvs")
        report = PhysicalDesignReleaseGate().evaluate(request(), records)
        self.assertFalse(report.passed)
        self.assertIn("lvs", report.missing_evidence_kinds)

    def test_failed_evidence_blocks_release_even_if_category_has_pass(self):
        records = complete_evidence() + (evidence("drc", "ev-drc-failed", "failed"),)
        report = PhysicalDesignReleaseGate().evaluate(request(), records)
        self.assertFalse(report.passed)
        self.assertIn("ev-drc-failed", report.failed_evidence_ids)

    def test_design_revision_mismatch_is_rejected(self):
        records = list(complete_evidence())
        records[0] = evidence(records[0].evidence_kind, revision="different-revision")
        report = PhysicalDesignReleaseGate().evaluate(request(), records)
        self.assertFalse(report.accepted)
        self.assertIn("ev-" + records[0].evidence_kind, report.identity_mismatch_ids)

    def test_pdk_digest_mismatch_is_rejected(self):
        records = list(complete_evidence())
        records[0] = evidence(records[0].evidence_kind, pdk_revision="wrong-revision", pdk_digest="c" * 64)
        report = PhysicalDesignReleaseGate().evaluate(request(), records)
        self.assertFalse(report.accepted)
        self.assertTrue(report.identity_mismatch_ids)

    def test_pdk_revision_mismatch_is_rejected(self):
        records = list(complete_evidence())
        records[0] = evidence(records[0].evidence_kind, pdk_revision="other-revision")
        report = PhysicalDesignReleaseGate().evaluate(request(), records)
        self.assertFalse(report.accepted)
        self.assertTrue(report.identity_mismatch_ids)

    def test_pdk_id_mismatch_is_rejected(self):
        records = list(complete_evidence())
        records[0] = evidence(records[0].evidence_kind, pdk_id="other-pdk")
        report = PhysicalDesignReleaseGate().evaluate(request(), records)
        self.assertFalse(report.accepted)
        self.assertTrue(report.identity_mismatch_ids)

    def test_duplicate_evidence_ids_are_rejected(self):
        records = complete_evidence() + (evidence("thermal", "ev-drc"),)
        report = PhysicalDesignReleaseGate().evaluate(request(), records)
        self.assertFalse(report.accepted)
        self.assertEqual(report.duplicate_evidence_ids, ("ev-drc",))

    def test_independent_review_must_be_declared_independent(self):
        with self.assertRaises(ValueError):
            evidence("independent_review", independent=False)

    def test_foundry_signoff_must_be_declared_independent(self):
        with self.assertRaises(ValueError):
            evidence("foundry_signoff", independent=False)

    def test_extra_analysis_evidence_can_be_required_explicitly(self):
        req = request(required=CORE_REQUIRED_EVIDENCE + ("electromagnetic", "thermal"))
        report = PhysicalDesignReleaseGate().evaluate(req, complete_evidence())
        self.assertFalse(report.passed)
        self.assertIn("electromagnetic", report.missing_evidence_kinds)
        self.assertIn("thermal", report.missing_evidence_kinds)
        complete = complete_evidence() + (
            evidence("electromagnetic"), evidence("thermal")
        )
        self.assertTrue(PhysicalDesignReleaseGate().evaluate(req, complete).passed)

    def test_artifact_and_manifest_digests_must_be_sha256(self):
        with self.assertRaises(ValueError):
            PhysicalDesignEvidence("x", "drc", "passed", "d", "r", "p", "r", D, "src",
                                   "a", "loc", "bad", {"source": "fixture"})
        with self.assertRaises(ValueError):
            PhysicalDesignReleaseRequest("x", "d", "r", "p", "r", "bad")

    def test_provenance_and_metadata_must_be_mappings(self):
        with self.assertRaises(TypeError):
            PhysicalDesignEvidence("x", "drc", "passed", "d", "r", "p", "r", D, "src",
                                   "a", "loc", P, ["not", "a", "mapping"])
        with self.assertRaises(TypeError):
            PhysicalDesignReleaseRequest("x", "d", "r", "p", "r", D,
                                         metadata=["not", "a", "mapping"])

    def test_provenance_is_required_and_finite_json(self):
        with self.assertRaises(ValueError):
            PhysicalDesignEvidence("x", "drc", "passed", "d", "r", "p", "r", D, "src",
                                   "a", "loc", P, {})
        with self.assertRaises(ValueError):
            PhysicalDesignEvidence("x", "drc", "passed", "d", "r", "p", "r", D, "src",
                                   "a", "loc", P, {"value": float("nan")})

    def test_bundle_digest_is_stable_across_evidence_order(self):
        records = complete_evidence()
        gate = PhysicalDesignReleaseGate()
        first = gate.build_bundle(request(), records)
        second = gate.build_bundle(request(), tuple(reversed(records)))
        self.assertIsInstance(first, PhysicalDesignEvidenceBundle)
        self.assertEqual(first.digest(), second.digest())
        self.assertEqual(first.report.evidence_bundle_digest,
                         second.report.evidence_bundle_digest)

    def test_report_warns_that_external_evidence_is_not_authenticated(self):
        report = PhysicalDesignReleaseGate().evaluate(request(), complete_evidence())
        self.assertTrue(any("not authenticated" in warning for warning in report.warnings))
        self.assertTrue(any("manufacturing authorization" in warning for warning in report.warnings))
        self.assertEqual(report.as_dict()["scope"],
                         "evidence_completeness_gate_not_independent_physical_validation_or_manufacturing_authorization")

    def test_invalid_input_types_fail_closed(self):
        with self.assertRaises(TypeError):
            PhysicalDesignReleaseGate().evaluate(request(), (object(),))
        with self.assertRaises(TypeError):
            PhysicalDesignReleaseGate().evaluate({}, complete_evidence())


if __name__ == "__main__":
    unittest.main()
