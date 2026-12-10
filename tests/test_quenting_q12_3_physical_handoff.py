"""Acceptance tests for Q12.3 layout and physical-verification handoff."""
import unittest
from dataclasses import replace

from idiot.quenting import (NetlistLayoutBinding, QuantumChipLayout,
                            build_reference_physical_handoff, run_reference_design_workflow)
from test_quenting_q12_1_reference_baseline import _baseline
from test_quenting_q12_2_reference_workflow import _circuit, _target


def _workflow(baseline=None):
    baseline = baseline or _baseline()
    return run_reference_design_workflow(baseline, _circuit(), _target(), shots=128, seed=5)


def _bindings():
    return (NetlistLayoutBinding("Q0", "qubit", "q0"),
            NetlistLayoutBinding("Q1", "qubit", "q1"),
            NetlistLayoutBinding("C01", "coupler", "c01"))


class Q123ReferencePhysicalHandoffTests(unittest.TestCase):
    def test_handoff_links_exact_baseline_and_compiled_workflow(self):
        baseline = _baseline()
        result = build_reference_physical_handoff(baseline, _workflow(baseline), _bindings())
        self.assertEqual(result.design_id, baseline.design_id)
        self.assertEqual(result.baseline_digest, baseline.digest())
        self.assertEqual(result.workflow_digest, _workflow(baseline).workflow_digest)
        self.assertEqual(result.netlist_digest, baseline.netlist.digest())
        self.assertEqual(len(result.handoff_digest), 64)

    def test_logical_components_require_explicit_complete_bindings(self):
        with self.assertRaisesRegex(ValueError, "logical-to-layout binding failed"):
            build_reference_physical_handoff(_baseline(), _workflow(), _bindings()[:2])

    def test_duplicate_geometry_binding_is_rejected(self):
        bindings = (NetlistLayoutBinding("Q0", "qubit", "q0"),
                    NetlistLayoutBinding("Q1", "qubit", "q0"),
                    NetlistLayoutBinding("C01", "coupler", "c01"))
        with self.assertRaisesRegex(ValueError, "logical-to-layout binding failed"):
            build_reference_physical_handoff(_baseline(), _workflow(), bindings)

    def test_workflow_must_match_baseline_identity_and_digest(self):
        baseline = _baseline()
        with self.assertRaisesRegex(ValueError, "must match"):
            build_reference_physical_handoff(baseline, _workflow(_baseline(revision="r2")), _bindings())

    def test_workflow_digest_is_required(self):
        workflow = _workflow()
        object.__setattr__(workflow, "workflow_digest", "bad")
        with self.assertRaisesRegex(ValueError, "valid SHA-256"):
            build_reference_physical_handoff(_baseline(), workflow, _bindings())

    def test_tampered_workflow_stage_fails_digest_integrity(self):
        workflow = _workflow()
        object.__setattr__(workflow.stages[0], "status", "spoofed")
        with self.assertRaisesRegex(ValueError, "digest integrity"):
            build_reference_physical_handoff(_baseline(), workflow, _bindings())

    def test_generic_geometry_pass_is_not_physical_drc(self):
        result = build_reference_physical_handoff(_baseline(), _workflow(), _bindings())
        self.assertEqual(result.stages[3].name, "generic_layout_geometry")
        self.assertEqual(result.stages[3].status, "passed")
        self.assertFalse(result.stages[3].details["pdk_rules_evaluated"])
        check_ids = {item["id"] for item in result.stages[3].details["checks"]}
        self.assertEqual(check_ids, {
            "qubit_footprint_bounds",
            "minimum_circular_footprint_spacing",
            "unrelated_straight_coupler_centerline_crossings",
        })
        self.assertEqual(result.stages[7].name, "physical_drc")
        self.assertEqual(result.stages[7].status, "blocked")
        self.assertEqual(result.stages[8].status, "blocked")

    def test_unselected_external_tools_remain_blocked(self):
        result = build_reference_physical_handoff(_baseline(), _workflow(), _bindings())
        for key in ("pdk_manifest", "drc_engine", "lvs_engine", "foundry_signoff"):
            self.assertEqual(result.tool_requirements[key]["status"], "blocked")

    def test_json_and_svg_artifacts_are_digest_bound(self):
        result = build_reference_physical_handoff(_baseline(), _workflow(), _bindings())
        exported = result.as_dict()
        self.assertEqual(exported["artifacts"]["layout_json"]["sha256"], result.layout_json_digest)
        self.assertEqual(exported["artifacts"]["layout_svg"]["sha256"], result.layout_svg_digest)
        self.assertIn("<svg", result.layout_svg)
        self.assertEqual(len(result.layout_json_digest), 64)
        self.assertEqual(len(result.layout_svg_digest), 64)

    def test_handoff_digest_is_deterministic(self):
        first = build_reference_physical_handoff(_baseline(), _workflow(), _bindings())
        second = build_reference_physical_handoff(_baseline(), _workflow(), _bindings())
        self.assertEqual(first.handoff_digest, second.handoff_digest)

    def test_artifacts_are_stable_for_reordered_layout_insertions(self):
        baseline = _baseline()
        reordered = QuantumChipLayout(200, 100, min_spacing_um=10)
        reordered.place_qubit("q1", 150, 50, diameter_um=20, kind="transmon")
        reordered.place_qubit("q0", 50, 50, diameter_um=20, kind="transmon")
        reordered.connect("c01", "q0", "q1", width_um=3)
        equivalent = replace(baseline, layout=reordered)
        self.assertEqual(baseline.digest(), equivalent.digest())
        first = build_reference_physical_handoff(baseline, _workflow(baseline), _bindings())
        second = build_reference_physical_handoff(equivalent, _workflow(equivalent), _bindings())
        self.assertEqual(first.layout_json_digest, second.layout_json_digest)
        self.assertEqual(first.layout_svg_digest, second.layout_svg_digest)
        self.assertEqual(first.handoff_digest, second.handoff_digest)

    def test_stage_order_is_fixed_and_explicit(self):
        result = build_reference_physical_handoff(_baseline(), _workflow(), _bindings())
        self.assertEqual([item.name for item in result.stages], [
            "baseline_validation", "compiled_workflow_link", "logical_to_layout_binding",
            "generic_layout_geometry", "pdk_layer_mapping", "design_rule_evaluation",
            "gdsii_oasis_export", "physical_drc", "physical_lvs", "foundry_signoff"])

    def test_invalid_inputs_fail_closed(self):
        with self.assertRaises(TypeError):
            build_reference_physical_handoff(None, _workflow(), _bindings())
        with self.assertRaises(TypeError):
            build_reference_physical_handoff(_baseline(), None, _bindings())
        with self.assertRaises(TypeError):
            build_reference_physical_handoff(_baseline(), _workflow(), [object()])


if __name__ == "__main__":
    unittest.main()
