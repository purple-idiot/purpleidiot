"""Q12.4 reference characterization workflow acceptance tests."""
import math
import unittest

from idiot.quenting import (
    CalibrationLifecycle, CalibrationRecord, CalibrationSet, Circuit,
    CharacterizationObservation, ReferenceCharacterizationDataset,
    run_reference_characterization_workflow, run_reference_design_workflow,
    TargetProfile,
)
from test_quenting_q12_1_reference_baseline import _baseline


def _reference_workflow():
    target = TargetProfile(
        target_id="q12-reference-software-target-r1", qubit_count=2,
        native_gates=("rz", "ry", "cz"), connectivity=((0, 1),),
    )
    return run_reference_design_workflow(
        _baseline(), Circuit(2).h(0).cx(0, 1), target, shots=128, seed=5,
    )


def _calibration():
    lifecycle = CalibrationLifecycle()
    records = CalibrationSet().add(CalibrationRecord(
        parameter="t1", value=100.0, unit="us", uncertainty=2.0,
        method="synthetic_reference", source="synthetic calibration fixture",
        timestamp_utc="2026-12-08T00:00:00Z",
    ))
    revision = lifecycle.create_revision(
        records, "fixture-author", "Q12.4 synthetic calibration",
        "2026-12-08T00:00:00Z",
    )
    lifecycle.approve(
        revision.revision_id, "fixture-reviewer", "2026-12-08T00:01:00Z",
    )
    return lifecycle, revision


def _dataset(baseline, workflow, revision, **overrides):
    values = {
        "dataset_id": "q12-t1-synthetic-dataset-r1",
        "design_id": baseline.design_id,
        "design_revision": baseline.revision,
        "baseline_digest": baseline.digest(),
        "workflow_digest": workflow.workflow_digest,
        "template_id": "coherence.t1",
        "measurement": "excited_state_population",
        "sweep_parameter": "delay_us",
        "sweep_unit": "us",
        "measurement_unit": "probability",
        "calibration_parameter": "t1",
        "calibration_unit": "us",
        "calibration_revision_id": revision.revision_id,
        "acquired_at_utc": "2026-12-08T00:05:00Z",
        "acquisition_conditions": {
            "qubit": "q0", "shots": 1024, "generator": "deterministic_test_fixture",
        },
        "provenance": {
            "source": "Q12.4 test fixture",
            "source_reference": "tests/test_quenting_q12_4_characterization.py",
        },
        "evidence_classification": "synthetic",
        "observations": tuple(
            CharacterizationObservation(x, math.exp(-x / 10.0), 0.01)
            for x in (1.0, 2.0, 3.0, 4.0, 5.0)
        ),
    }
    values.update(overrides)
    return ReferenceCharacterizationDataset(**values)


class Q124CharacterizationWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.baseline = _baseline()
        self.reference = _reference_workflow()
        self.lifecycle, self.revision = _calibration()

    def test_t1_exponential_analysis_binds_all_revisions_and_digests(self):
        dataset = _dataset(self.baseline, self.reference, self.revision)
        result = run_reference_characterization_workflow(
            self.baseline, self.reference, self.lifecycle, dataset,
            analysis_method="exponential_decay",
        )
        self.assertEqual(result.evidence_classification, "synthetic")
        self.assertEqual(result.calibration_revision_id, self.revision.revision_id)
        self.assertEqual(result.dataset_digest, dataset.digest())
        self.assertAlmostEqual(result.analysis_result["time_constant_us"], 10.0, places=8)
        self.assertEqual([item.name for item in result.stages], [
            "reference_and_dataset_validation", "calibration_revision_binding",
            "statistical_analysis",
        ])
        self.assertEqual(result.scope, "analysis_of_caller_supplied_characterization_data_only")
        self.assertEqual(len(result.workflow_digest), 64)

    def test_weighted_linear_analysis_preserves_units_and_classification(self):
        dataset = _dataset(
            self.baseline, self.reference, self.revision,
            observations=tuple(CharacterizationObservation(x, 2.0 * x + 1.0, 0.2)
                               for x in (1.0, 2.0, 3.0, 4.0)),
        )
        result = run_reference_characterization_workflow(
            self.baseline, self.reference, self.lifecycle, dataset,
        )
        self.assertAlmostEqual(result.analysis_result["slope"], 2.0)
        self.assertEqual(result.evidence_classification, "synthetic")
        self.assertEqual(result.analysis_result["weighting"], "known_standard_deviation")

    def test_unweighted_analysis_is_explicit_when_uncertainty_is_absent(self):
        dataset = _dataset(
            self.baseline, self.reference, self.revision,
            observations=tuple(CharacterizationObservation(x, 2.0 * x + 1.0)
                               for x in (1.0, 2.0, 3.0)),
        )
        result = run_reference_characterization_workflow(
            self.baseline, self.reference, self.lifecycle, dataset,
        )
        self.assertEqual(result.analysis_result["weighting"], "unweighted")

    def test_measured_evidence_requires_instrument_operator_and_shots(self):
        with self.assertRaisesRegex(ValueError, "instrument_id"):
            _dataset(
                self.baseline, self.reference, self.revision,
                evidence_classification="measured",
            )

    def test_measured_evidence_is_not_relabelled(self):
        dataset = _dataset(
            self.baseline, self.reference, self.revision,
            evidence_classification="measured",
            acquisition_conditions={
                "qubit": "q0", "shots": 1000, "instrument_id": "lab-instrument-7",
                "operator": "operator-1",
            },
        )
        result = run_reference_characterization_workflow(
            self.baseline, self.reference, self.lifecycle, dataset,
        )
        self.assertEqual(result.evidence_classification, "measured")

    def test_published_evidence_requires_publication_reference(self):
        with self.assertRaisesRegex(ValueError, "publication"):
            _dataset(
                self.baseline, self.reference, self.revision,
                evidence_classification="published",
            )

    def test_software_simulation_requires_explicit_simulator(self):
        with self.assertRaisesRegex(ValueError, "simulator"):
            _dataset(
                self.baseline, self.reference, self.revision,
                evidence_classification="software_simulation",
            )

    def test_synthetic_evidence_requires_explicit_generator(self):
        with self.assertRaisesRegex(ValueError, "generator"):
            _dataset(
                self.baseline, self.reference, self.revision,
                acquisition_conditions={"qubit": "q0", "shots": 1024},
            )

    def test_dataset_must_match_exact_reference_workflow(self):
        dataset = _dataset(
            self.baseline, self.reference, self.revision,
            workflow_digest="0" * 64,
        )
        with self.assertRaisesRegex(ValueError, "does not match"):
            run_reference_characterization_workflow(
                self.baseline, self.reference, self.lifecycle, dataset,
            )

    def test_dataset_must_match_template_measurement_and_units(self):
        dataset = _dataset(self.baseline, self.reference, self.revision, sweep_unit="ns")
        with self.assertRaisesRegex(ValueError, "sweep_unit"):
            run_reference_characterization_workflow(
                self.baseline, self.reference, self.lifecycle, dataset,
            )

    def test_readout_assignment_summarizes_both_prepared_states(self):
        dataset = _dataset(
            self.baseline, self.reference, self.revision,
            template_id="readout.assignment",
            measurement="correct_assignment_probability",
            sweep_parameter="prepared_state",
            sweep_unit="basis_state",
            observations=(
                CharacterizationObservation(0, 0.97, 0.01),
                CharacterizationObservation(1, 0.95, 0.02),
            ),
        )
        result = run_reference_characterization_workflow(
            self.baseline, self.reference, self.lifecycle, dataset,
            analysis_method="readout_assignment",
        )
        self.assertAlmostEqual(
            result.analysis_result["mean_correct_assignment_probability"], 0.96,
        )
        self.assertAlmostEqual(result.analysis_result["assignment_asymmetry"], 0.02)
        self.assertEqual(result.analysis_result["sample_count"], 2)

    def test_readout_assignment_rejects_probabilities_outside_unit_interval(self):
        dataset = _dataset(
            self.baseline, self.reference, self.revision,
            template_id="readout.assignment",
            measurement="correct_assignment_probability",
            sweep_parameter="prepared_state",
            sweep_unit="basis_state",
            observations=(
                CharacterizationObservation(0, 1.2),
                CharacterizationObservation(1, 0.95),
            ),
        )
        with self.assertRaisesRegex(ValueError, "between zero and one"):
            run_reference_characterization_workflow(
                self.baseline, self.reference, self.lifecycle, dataset,
                analysis_method="readout_assignment",
            )

    def test_calibration_parameter_and_unit_must_match_revision(self):
        wrong_parameter = _dataset(
            self.baseline, self.reference, self.revision,
            calibration_parameter="t2",
        )
        with self.assertRaisesRegex(ValueError, "calibration_parameter"):
            run_reference_characterization_workflow(
                self.baseline, self.reference, self.lifecycle, wrong_parameter,
            )
        wrong_unit = _dataset(
            self.baseline, self.reference, self.revision,
            calibration_unit="ns",
        )
        with self.assertRaisesRegex(ValueError, "calibration_unit"):
            run_reference_characterization_workflow(
                self.baseline, self.reference, self.lifecycle, wrong_unit,
            )

    def test_calibration_revision_must_be_known_and_approved(self):
        lifecycle = CalibrationLifecycle()
        dataset = _dataset(self.baseline, self.reference, self.revision)
        with self.assertRaises(KeyError):
            run_reference_characterization_workflow(
                self.baseline, self.reference, lifecycle, dataset,
            )
        lifecycle, revision = _calibration()
        lifecycle.reject(revision.revision_id, "reviewer-2", "2026-12-08T00:02:00Z")
        dataset = _dataset(self.baseline, self.reference, revision)
        with self.assertRaisesRegex(ValueError, "latest approved"):
            run_reference_characterization_workflow(
                self.baseline, self.reference, lifecycle, dataset,
            )

    def test_calibration_approval_must_precede_acquisition(self):
        from dataclasses import replace
        dataset = _dataset(self.baseline, self.reference, self.revision)
        late = replace(dataset, acquired_at_utc="2026-12-08T00:00:30Z")
        with self.assertRaisesRegex(ValueError, "approval occurred after"):
            run_reference_characterization_workflow(
                self.baseline, self.reference, self.lifecycle, late,
            )

    def test_calibration_revision_must_precede_acquisition(self):
        dataset = _dataset(
            self.baseline, self.reference, self.revision,
            acquired_at_utc="2026-12-07T23:59:00Z",
        )
        with self.assertRaisesRegex(ValueError, "created after"):
            run_reference_characterization_workflow(
                self.baseline, self.reference, self.lifecycle, dataset,
            )

    def test_exponential_decay_is_limited_to_t1_template(self):
        dataset = _dataset(
            self.baseline, self.reference, self.revision,
            template_id="coherence.t2_ramsey",
        )
        with self.assertRaisesRegex(ValueError, "only for coherence.t1"):
            run_reference_characterization_workflow(
                self.baseline, self.reference, self.lifecycle, dataset,
                analysis_method="exponential_decay",
            )

    def test_partial_uncertainty_is_rejected(self):
        observations = (
            CharacterizationObservation(1, 0.8, 0.01),
            CharacterizationObservation(2, 0.7),
            CharacterizationObservation(3, 0.6, 0.01),
        )
        with self.assertRaisesRegex(ValueError, "every observation or none"):
            _dataset(
                self.baseline, self.reference, self.revision,
                observations=observations,
            )

    def test_tampered_reference_workflow_is_rejected(self):
        from dataclasses import replace
        tampered = replace(self.reference, target_digest="f" * 64)
        dataset = _dataset(self.baseline, self.reference, self.revision)
        with self.assertRaisesRegex(ValueError, "digest does not match"):
            run_reference_characterization_workflow(
                self.baseline, tampered, self.lifecycle, dataset,
            )

    def test_dataset_provenance_snapshot_is_immutable(self):
        dataset = _dataset(self.baseline, self.reference, self.revision)
        with self.assertRaisesRegex(TypeError, "immutable"):
            dataset.acquisition_conditions["shots"] = 1
        with self.assertRaisesRegex(TypeError, "immutable"):
            dataset.provenance["source"] = "rewritten"

    def test_tampered_dataset_changes_digest(self):
        first = _dataset(self.baseline, self.reference, self.revision)
        second = _dataset(
            self.baseline, self.reference, self.revision,
            observations=tuple(CharacterizationObservation(x, 0.5, 0.01)
                               for x in (1, 2, 3)),
        )
        self.assertNotEqual(first.digest(), second.digest())

    def test_invalid_analysis_method_fails_closed(self):
        dataset = _dataset(self.baseline, self.reference, self.revision)
        with self.assertRaisesRegex(ValueError, "analysis_method"):
            run_reference_characterization_workflow(
                self.baseline, self.reference, self.lifecycle, dataset,
                analysis_method="auto_fit",
            )


if __name__ == "__main__":
    unittest.main()
