"""Acceptance tests for Q12.5 immutable end-to-end evidence."""
import unittest
from dataclasses import replace

from idiot.quenting import (
    build_reference_physical_handoff, build_reference_evidence_bundle,
    verify_reference_evidence_bundle, run_reference_characterization_workflow,
    CalibrationLifecycle, CalibrationSet, CalibrationRecord,
)
from test_quenting_q12_1_reference_baseline import _baseline
from test_quenting_q12_3_physical_handoff import _bindings
from test_quenting_q12_4_characterization import (
    _reference_workflow, _calibration, _dataset,
)


def _inputs(evidence_classification="synthetic"):
    baseline = _baseline()
    workflow = _reference_workflow()
    lifecycle, revision = _calibration()
    dataset = _dataset(
        baseline, workflow, revision,
        evidence_classification=evidence_classification,
        acquisition_conditions=(
            {"qubit": "q0", "shots": 1024, "generator": "deterministic_test_fixture"}
            if evidence_classification == "synthetic"
            else {"qubit": "q0", "shots": 1024, "instrument_id": "lab-7", "operator": "operator-1"}
        ),
    )
    characterization = run_reference_characterization_workflow(
        baseline, workflow, lifecycle, dataset, analysis_method="exponential_decay",
    )
    handoff = build_reference_physical_handoff(baseline, workflow, _bindings())
    return baseline, workflow, handoff, dataset, characterization, lifecycle


def _bundle(classification="synthetic"):
    args = _inputs(classification)
    return build_reference_evidence_bundle(
        *args[:4], args[4], args[5],
        tool_versions={"quenting": "0.2.0", "python": "3.11.0", "test_fixture": "1"},
        environment={"runtime": "declared-test-runtime", "os": "declared-test-os",
                     "architecture": "declared-test-architecture"},
    )


class Q125ReferenceEvidenceTests(unittest.TestCase):
    def test_bundle_binds_all_four_q12_stages_and_verifies(self):
        bundle = _bundle()
        report = verify_reference_evidence_bundle(bundle)
        self.assertTrue(report.passed, report.errors)
        self.assertEqual(report.artifact_count, 8)
        self.assertEqual(bundle.evidence_classification, "synthetic")
        self.assertEqual(bundle.scope, "deterministic_software_evidence_bundle_not_physical_qualification")
        self.assertEqual([stage.name for stage in bundle.stages], [
            "q12.1_reference_baseline", "q12.2_design_compile_workflow",
            "q12.3_layout_physical_handoff", "q12.4_characterization_analysis",
        ])
        self.assertEqual(len(bundle.bundle_digest), 64)

    def test_bundle_is_byte_deterministic_for_identical_declared_inputs(self):
        first = _bundle()
        second = _bundle()
        self.assertEqual(first.bundle_digest, second.bundle_digest)
        self.assertEqual(first.canonical_json(), second.canonical_json())

    def test_measured_evidence_classification_is_preserved(self):
        bundle = _bundle("measured")
        self.assertEqual(bundle.evidence_classification, "measured")
        report = verify_reference_evidence_bundle(bundle)
        self.assertTrue(report.passed, report.errors)
        q124 = next(stage for stage in bundle.stages if stage.name == "q12.4_characterization_analysis")
        self.assertEqual(q124.evidence_classification, "measured")

    def test_q12_2_workflow_tampering_fails_closed(self):
        baseline, workflow, handoff, dataset, characterization, lifecycle = _inputs()
        tampered = replace(workflow, target_digest="0" * 64)
        with self.assertRaisesRegex(ValueError, "Q12.2 workflow digest integrity"):
            build_reference_evidence_bundle(
                baseline, tampered, handoff, dataset, characterization, lifecycle,
                {"python": "3.11"}, {"runtime": "test"},
            )

    def test_q12_3_layout_artifact_tampering_fails_closed(self):
        baseline, workflow, handoff, dataset, characterization, lifecycle = _inputs()
        tampered = replace(handoff, layout_svg=handoff.layout_svg + " ")
        with self.assertRaisesRegex(ValueError, "layout SVG artifact digest"):
            build_reference_evidence_bundle(
                baseline, workflow, tampered, dataset, characterization, lifecycle,
                {"python": "3.11"}, {"runtime": "test"},
            )

    def test_q12_4_dataset_mismatch_fails_closed(self):
        baseline, workflow, handoff, dataset, characterization, lifecycle = _inputs()
        tampered_dataset = replace(dataset, dataset_id="different-dataset")
        with self.assertRaisesRegex(ValueError, "does not match the supplied dataset"):
            build_reference_evidence_bundle(
                baseline, workflow, handoff, tampered_dataset, characterization, lifecycle,
                {"python": "3.11"}, {"runtime": "test"},
            )

    def test_calibration_lifecycle_snapshot_must_match_analysis(self):
        baseline, workflow, handoff, dataset, characterization, lifecycle = _inputs()
        other_lifecycle = CalibrationLifecycle()
        changed_set = CalibrationSet().add(CalibrationRecord(
            parameter="t1", value=101.0, unit="us", uncertainty=2.0,
            method="synthetic_reference", source="different calibration fixture",
            timestamp_utc="2026-12-08T00:00:00Z",
        ))
        other_lifecycle.create_revision(
            changed_set, "fixture-author", "different revision",
            "2026-12-08T00:00:00Z",
        )
        with self.assertRaises(KeyError):
            build_reference_evidence_bundle(
                baseline, workflow, handoff, dataset, characterization, other_lifecycle,
                {"python": "3.11"}, {"runtime": "test"},
            )

    def test_tool_versions_and_environment_must_be_explicit(self):
        args = _inputs()
        with self.assertRaisesRegex(ValueError, "tool_versions"):
            build_reference_evidence_bundle(
                *args, {}, {"runtime": "test"},
            )
        with self.assertRaisesRegex(ValueError, "environment"):
            build_reference_evidence_bundle(
                *args, {"python": "3.11"}, {},
            )

    def test_bundle_artifacts_are_immutable(self):
        bundle = _bundle()
        with self.assertRaisesRegex(TypeError, "immutable"):
            bundle.artifacts[0].content["design_id"] = "rewritten"
        with self.assertRaisesRegex(TypeError, "immutable"):
            bundle.tool_versions["python"] = "0"

    def test_artifact_digest_tampering_is_detected(self):
        bundle = _bundle()
        first = bundle.artifacts[0]
        altered = replace(first, content={"design_id": "tampered"})
        changed = replace(bundle, artifacts=(altered,) + bundle.artifacts[1:])
        report = verify_reference_evidence_bundle(changed)
        self.assertFalse(report.passed)
        self.assertTrue(any("artifact_digest_mismatch" in error for error in report.errors))
        self.assertTrue(any("bundle_digest_mismatch" in error for error in report.errors))

    def test_bundle_digest_tampering_is_detected(self):
        bundle = _bundle()
        changed = replace(bundle, bundle_digest="0" * 64)
        report = verify_reference_evidence_bundle(changed)
        self.assertFalse(report.passed)
        self.assertIn("bundle_digest_mismatch", report.errors)

    def test_stage_output_digest_mismatch_is_detected(self):
        bundle = _bundle()
        stage = replace(bundle.stages[0], output_digest="0" * 64)
        changed = replace(bundle, stages=(stage,) + bundle.stages[1:])
        report = verify_reference_evidence_bundle(changed)
        self.assertFalse(report.passed)
        self.assertIn("stage_output_digest_mismatch: q12.1_reference_baseline", report.errors)

    def test_calibration_approval_tampering_is_detected(self):
        bundle = _bundle()
        approval = bundle.artifacts[7]
        altered = replace(approval, content=({"revision_id": bundle.calibration_revision_id,
                                               "decision": "rejected"},))
        changed = replace(bundle, artifacts=bundle.artifacts[:7] + (altered,))
        report = verify_reference_evidence_bundle(changed)
        self.assertFalse(report.passed)
        self.assertIn("calibration_approval_artifact_not_approved", report.errors)

    def test_missing_stage_artifact_is_detected(self):
        bundle = _bundle()
        stage = replace(bundle.stages[0], artifact_ids=("missing-artifact",))
        changed = replace(bundle, stages=(stage,) + bundle.stages[1:])
        report = verify_reference_evidence_bundle(changed)
        self.assertFalse(report.passed)
        self.assertIn("stage_artifact_missing: missing-artifact", report.errors)

    def test_external_and_physical_dependencies_remain_blocked(self):
        bundle = _bundle()
        self.assertEqual(bundle.blocked_dependencies["instrument_acquisition"]["status"], "not_run")
        self.assertEqual(bundle.blocked_dependencies["physical_qualification"]["status"], "not_established")
        self.assertEqual(bundle.blocked_dependencies["foundry_signoff"]["status"], "blocked")
        self.assertTrue(any(item["kind"] == "pdk" for item in bundle.blocked_dependencies["baseline_external_dependencies"]))

    def test_verifier_rejects_wrong_input_type(self):
        with self.assertRaises(TypeError):
            verify_reference_evidence_bundle({})


if __name__ == "__main__":
    unittest.main()
