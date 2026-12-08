"""Acceptance tests for Q12.2 design-to-compile workflow integration."""
import unittest

from idiot.quenting import (
    Circuit, TargetProfile, run_reference_design_workflow,
)
from test_quenting_q12_1_reference_baseline import _baseline


def _target(**overrides):
    values = {
        "target_id": "q12-reference-software-target-r1",
        "qubit_count": 2,
        "native_gates": ("rz", "ry", "cz"),
        "connectivity": ((0, 1),),
    }
    values.update(overrides)
    return TargetProfile(**values)


def _circuit():
    return Circuit(2).h(0).cx(0, 1)


class Q122ReferenceWorkflowTests(unittest.TestCase):
    def test_design_compile_and_simulation_workflow_passes(self):
        result = run_reference_design_workflow(_baseline(), _circuit(), _target(), shots=256, seed=7)
        self.assertEqual(result.design_id, "quenting-reference-two-qubit")
        self.assertEqual(result.evidence_classification, "synthetic")
        self.assertEqual(result.scope, "software_design_compile_and_ideal_simulation_only")
        self.assertEqual([stage.name for stage in result.stages], [
            "baseline_validation", "device_model_binding", "target_binding",
            "compilation", "simulation", "physical_drc_lvs", "lab_characterization",
        ])
        self.assertEqual(result.stages[3].status, "completed")
        self.assertEqual(result.stages[4].evidence_classification, "software_simulation")
        self.assertEqual(result.stages[5].status, "blocked")
        self.assertEqual(result.stages[6].status, "blocked")
        self.assertEqual(result.simulation_report["shots"], 256)
        self.assertEqual(len(result.workflow_digest), 64)

    def test_compiled_ir_uses_declared_native_gates(self):
        result = run_reference_design_workflow(_baseline(), _circuit(), _target())
        native = set(_target().native_gates)
        self.assertTrue(all(item["opcode"] in native for item in result.compiled_ir["instructions"]))

    def test_model_binding_retains_synthetic_t1_t2_without_claiming_physics(self):
        result = run_reference_design_workflow(_baseline(), _circuit(), _target())
        self.assertEqual(result.model["t1_us"], 100.0)
        self.assertEqual(result.model["t2_us"], 80.0)
        stage = next(item for item in result.stages if item.name == "device_model_binding")
        self.assertEqual(stage.details["physics_solver"], "not_run")

    def test_workflow_digest_is_deterministic(self):
        first = run_reference_design_workflow(_baseline(), _circuit(), _target(), shots=128, seed=11)
        second = run_reference_design_workflow(_baseline(), _circuit(), _target(), shots=128, seed=11)
        self.assertEqual(first.workflow_digest, second.workflow_digest)
        self.assertEqual(first.statevector_digest, second.statevector_digest)

    def test_seed_and_shot_changes_are_traceable(self):
        first = run_reference_design_workflow(_baseline(), _circuit(), _target(), shots=128, seed=1)
        second = run_reference_design_workflow(_baseline(), _circuit(), _target(), shots=128, seed=2)
        self.assertNotEqual(first.workflow_digest, second.workflow_digest)

    def test_target_must_be_explicit(self):
        with self.assertRaises(TypeError):
            run_reference_design_workflow(_baseline(), _circuit(), None)

    def test_target_width_must_match_baseline(self):
        with self.assertRaisesRegex(ValueError, "target qubit_count"):
            run_reference_design_workflow(
                _baseline(), _circuit(),
                _target(qubit_count=3, connectivity=((0, 1),)),
            )

    def test_target_connectivity_must_match_baseline(self):
        with self.assertRaisesRegex(ValueError, "target connectivity"):
            run_reference_design_workflow(
                _baseline(), _circuit(),
                _target(connectivity=()),
            )

    def test_circuit_width_must_match_baseline(self):
        with self.assertRaisesRegex(ValueError, "circuit width"):
            run_reference_design_workflow(_baseline(), Circuit(1), _target())

    def test_invalid_baseline_fails_before_compilation(self):
        with self.assertRaisesRegex(ValueError, "baseline validation failed"):
            run_reference_design_workflow(
                _baseline(platform_id="not-a-platform"), _circuit(), _target()
            )

    def test_directed_connectivity_is_not_inferred(self):
        with self.assertRaisesRegex(ValueError, "directed target connectivity"):
            run_reference_design_workflow(
                _baseline(), _circuit(),
                _target(directed_connectivity=((0, 1),)),
            )

    def test_invalid_shots_and_seed_are_rejected(self):
        with self.assertRaises(ValueError):
            run_reference_design_workflow(_baseline(), _circuit(), _target(), shots=0)
        with self.assertRaises(TypeError):
            run_reference_design_workflow(_baseline(), _circuit(), _target(), seed=True)

    def test_result_export_contains_hashes_and_explicit_scope(self):
        result = run_reference_design_workflow(_baseline(), _circuit(), _target())
        exported = result.as_dict()
        self.assertEqual(exported["workflow_digest"], result.workflow_digest)
        self.assertEqual(exported["target_digest"], result.target_digest)
        self.assertEqual(exported["compiled_ir_digest"], result.compiled_ir_digest)
        self.assertFalse(exported["stages"][4]["details"]["hardware_execution"])


if __name__ == "__main__":
    unittest.main()
