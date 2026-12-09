import unittest

from idiot.eda import (
    AdapterConformanceCheck, AdapterConformanceReport,
    AdapterDistributionManifest, AdapterDistributionPlan,
    AdapterWireHandshake, ToolCapabilities,
)
from idiot.eda.release_gate import (
    AdapterReleaseCandidate, evaluate_adapter_release_gate,
)


class AdapterReleaseGateTests(unittest.TestCase):
    def setUp(self):
        self.capabilities = ToolCapabilities(
            "release.adapter", "1.2.0", "Release Tool", "2026.1",
            ("inspect",), ("application/json",), ("application/json",),
        )
        self.handshake = AdapterWireHandshake(
            "release.adapter", "1.2.0", "1.0.0", "1.0.0", self.capabilities
        )
        self.manifest = AdapterDistributionManifest(
            "release.adapter", "release-adapter", "1.2.0",
            "release_adapter-1.2.0-py3-none-any.whl", "a" * 64, "1.0.0", "1.0.0",
        )
        self.plan = {
            "adapter_id": "release.adapter",
            "distribution_name": "release-adapter",
            "distribution_version": "1.2.0",
            "wheel_filename": "release_adapter-1.2.0-py3-none-any.whl",
            "sha256": "a" * 64,
            "ueif_api_version": "1.0.0",
            "plan_id": "b" * 64,
            "action": "install_or_update",
            "requires_administrator": True,
            "network_access": False,
            "dependency_resolution": False,
        }
        self.conformance = AdapterConformanceReport(
            "release.adapter",
            tuple(AdapterConformanceCheck(name, "passed") for name in (
                "protocol", "capabilities", "validate", "submit", "status", "cancel"
            )),
        )
        self.python = {version: True for version in ("3.9", "3.10", "3.11", "3.12", "3.13")}
        self.mps = dict(self.python)

    def candidate(self, **changes):
        values = {
            "adapter_id": "release.adapter",
            "handshake": self.handshake,
            "conformance_report": self.conformance,
            "distribution_manifest": self.manifest,
            "distribution_plan": self.plan,
            "security_review_ref": "SEC-REV-42",
            "license_review_ref": "LIC-REV-12",
            "ci_run_id": "48279999999",
            "python_ci_results": self.python,
            "mps_ci_results": self.mps,
        }
        values.update(changes)
        return AdapterReleaseCandidate(**values)

    def test_complete_evidence_matrix_is_accepted(self):
        report = evaluate_adapter_release_gate(self.candidate())
        self.assertTrue(report.accepted)
        self.assertEqual(report.failed_checks, ())
        self.assertEqual(report.as_dict()["qualification"], "not_assessed")

    def test_missing_or_failed_python_job_blocks_release(self):
        python = dict(self.python)
        python["3.11"] = False
        report = evaluate_adapter_release_gate(self.candidate(python_ci_results=python))
        self.assertFalse(report.accepted)
        self.assertIn("python_ci_matrix", report.failed_checks)

    def test_missing_mps_optional_extra_job_blocks_release(self):
        mps = dict(self.mps)
        del mps["3.9"]
        report = evaluate_adapter_release_gate(self.candidate(mps_ci_results=mps))
        self.assertIn("mps_optional_extra_matrix", report.failed_checks)

    def test_incompatible_host_api_blocks_release(self):
        report = evaluate_adapter_release_gate(
            self.candidate(), host_api_version="2.0.0"
        )
        self.assertIn("ueif_api_compatibility", report.failed_checks)

    def test_distribution_plan_must_match_reviewed_wheel(self):
        plan = dict(self.plan)
        plan["sha256"] = "c" * 64
        report = evaluate_adapter_release_gate(self.candidate(distribution_plan=plan))
        self.assertIn("pinned_distribution_plan", report.failed_checks)

    def test_distribution_plan_must_be_explicit_install_or_update_action(self):
        plan = dict(self.plan)
        plan["action"] = "auto_discover"
        report = evaluate_adapter_release_gate(self.candidate(distribution_plan=plan))
        self.assertIn("pinned_distribution_plan", report.failed_checks)

    def test_distribution_plan_id_must_be_a_digest(self):
        plan = dict(self.plan)
        plan["plan_id"] = "not-a-digest"
        report = evaluate_adapter_release_gate(self.candidate(distribution_plan=plan))
        self.assertIn("pinned_distribution_plan", report.failed_checks)

    def test_conformance_failure_blocks_release(self):
        failed = AdapterConformanceReport(
            "release.adapter",
            (AdapterConformanceCheck("submit", "failed", "fixture failure"),),
        )
        report = evaluate_adapter_release_gate(self.candidate(conformance_report=failed))
        self.assertIn("adapter_conformance", report.failed_checks)

    def test_identity_mismatch_blocks_release(self):
        report = evaluate_adapter_release_gate(self.candidate(adapter_id="other.adapter"))
        self.assertIn("adapter_identity", report.failed_checks)

    def test_missing_review_references_rejected_at_candidate_construction(self):
        with self.assertRaisesRegex(ValueError, "security_review_ref"):
            self.candidate(security_review_ref=" ")

    def test_invalid_required_matrix_rejected(self):
        with self.assertRaisesRegex(ValueError, "major.minor"):
            evaluate_adapter_release_gate(self.candidate(), required_python_versions=("3",))


if __name__ == "__main__":
    unittest.main()
