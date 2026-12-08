"""Acceptance tests for the Q12.1 reference design baseline."""
import unittest

from idiot.quenting import (
    NetConnection, Netlist, NetlistComponent, NetlistNet, NetlistPin,
    QuantumChipLayout, ReferenceDesignBaseline,
    validate_reference_design_baseline,
)


def _baseline(**overrides):
    netlist = Netlist(
        "q12-reference-netlist",
        (
            NetlistComponent("Q0", "transmon_qubit", (
                NetlistPin("coupling"), NetlistPin("drive"), NetlistPin("readout"),
            )),
            NetlistComponent("Q1", "transmon_qubit", (
                NetlistPin("coupling"), NetlistPin("drive"), NetlistPin("readout"),
            )),
            NetlistComponent("C01", "coupler", (NetlistPin("q0"), NetlistPin("q1"))),
        ),
        (
            NetlistNet("coupling_q0", (
                NetConnection("Q0", "coupling"), NetConnection("C01", "q0"),
            )),
            NetlistNet("coupling_q1", (
                NetConnection("Q1", "coupling"), NetConnection("C01", "q1"),
            )),
        ),
    )
    layout = QuantumChipLayout(200, 100, min_spacing_um=10)
    layout.place_qubit("q0", 50, 50, diameter_um=20, kind="transmon")
    layout.place_qubit("q1", 150, 50, diameter_um=20, kind="transmon")
    layout.connect("c01", "q0", "q1", width_um=3)
    values = {
        "design_id": "quenting-reference-two-qubit", "revision": "r1",
        "platform_id": "superconducting", "qubit_count": 2,
        "connectivity": ((0, 1),),
        "platform_parameters": {
            "ej_ghz": 20.0, "ec_ghz": 0.3, "resonator_frequency_ghz": 6.0,
            "coupling_mhz": 12.0, "t1_us": 100.0, "t2_us": 80.0,
        },
        "parameter_units": {
            "ej_ghz": "GHz", "ec_ghz": "GHz",
            "resonator_frequency_ghz": "GHz", "coupling_mhz": "MHz",
            "t1_us": "us", "t2_us": "us",
        },
        "netlist": netlist, "layout": layout,
        "toolchain": {"quenting_version": "0.2.0", "python_requires": ">=3.9"},
        "design_constraints": {
            "qubit_count": 2, "layout_units": "um", "layout_width_um": 200.0,
            "layout_height_um": 100.0, "min_spacing_um": 10.0,
        },
        "workflow_stages": (
            {"name": "platform_contract_validation", "status": "available"},
            {"name": "logical_netlist_validation", "status": "available"},
            {"name": "parametric_layout_validation", "status": "available"},
            {"name": "design_to_compile_integration", "status": "planned"},
            {"name": "physical_drc_lvs", "status": "blocked"},
            {"name": "lab_characterization", "status": "blocked"},
        ),
        "external_dependencies": (
            {"kind": "vendor", "status": "unselected"},
            {"kind": "foundry", "status": "unselected"},
            {"kind": "pdk", "status": "unselected"},
            {"kind": "instrument", "status": "unselected"},
            {"kind": "drc_lvs_engine", "status": "unselected"},
        ),
        "evidence_classification": "synthetic",
    }
    values.update(overrides)
    return ReferenceDesignBaseline(**values)


class Q121ReferenceDesignBaselineTests(unittest.TestCase):
    def test_explicit_two_qubit_baseline_passes(self):
        report = validate_reference_design_baseline(_baseline())
        self.assertTrue(report.passed, report.errors)
        self.assertEqual(len(report.baseline_digest), 64)
        self.assertEqual(report.as_dict()["scope"], "reference_baseline_contract_validation_only")

    def test_digest_is_deterministic(self):
        first = _baseline()
        second = _baseline(
            connectivity=((1, 0),),
            workflow_stages=tuple(reversed(first.workflow_stages)),
            external_dependencies=tuple(reversed(first.external_dependencies)),
        )
        self.assertEqual(first.digest(), second.digest())

    def test_parameter_units_must_cover_numeric_values_exactly(self):
        report = validate_reference_design_baseline(_baseline(parameter_units={"ej_ghz": "GHz"}))
        self.assertFalse(report.passed)
        self.assertIn("parameter_units_must_exactly_cover_numeric_parameters", report.errors)

    def test_unsupported_platform_fails_closed(self):
        report = validate_reference_design_baseline(_baseline(platform_id="unlisted-platform"))
        self.assertFalse(report.passed)
        self.assertIn("unsupported_platform", report.errors)

    def test_missing_external_dependency_declaration_fails(self):
        baseline = _baseline(external_dependencies=(
            {"kind": "vendor", "status": "unselected"},
            {"kind": "foundry", "status": "unselected"},
            {"kind": "pdk", "status": "unselected"},
        ))
        report = validate_reference_design_baseline(baseline)
        self.assertFalse(report.passed)
        self.assertIn("external_dependency_not_declared: instrument", report.errors)

    def test_invalid_external_dependency_state_fails(self):
        baseline = _baseline(external_dependencies=(
            {"kind": "vendor", "status": "unknown"},
            {"kind": "foundry", "status": "unselected"},
            {"kind": "pdk", "status": "unselected"},
            {"kind": "instrument", "status": "unselected"},
            {"kind": "drc_lvs_engine", "status": "unselected"},
        ))
        report = validate_reference_design_baseline(baseline)
        self.assertFalse(report.passed)
        self.assertIn("invalid_external_dependency_status: vendor", report.errors)

    def test_selected_external_dependency_requires_identifier(self):
        dependencies = list(_baseline().external_dependencies)
        dependencies[0] = {"kind": "vendor", "status": "selected"}
        report = validate_reference_design_baseline(_baseline(external_dependencies=tuple(dependencies)))
        self.assertFalse(report.passed)
        self.assertIn("selected_external_dependency_requires_identifier: vendor", report.errors)

    def test_layout_connectivity_must_match_device_connectivity(self):
        report = validate_reference_design_baseline(_baseline(connectivity=()))
        self.assertFalse(report.passed)
        self.assertIn("layout_connectivity_mismatch", report.errors)

    def test_layout_qubit_count_must_match(self):
        report = validate_reference_design_baseline(_baseline(qubit_count=3))
        self.assertFalse(report.passed)
        self.assertIn("layout_qubit_count_mismatch", report.errors)

    def test_non_synthetic_evidence_is_rejected_for_baseline(self):
        report = validate_reference_design_baseline(_baseline(evidence_classification="measured"))
        self.assertFalse(report.passed)
        self.assertIn("q12_1_reference_parameters_must_be_classified_synthetic", report.errors)

    def test_duplicate_connectivity_is_rejected_at_construction(self):
        with self.assertRaises(ValueError):
            _baseline(connectivity=((0, 1), (1, 0)))

    def test_design_constraints_must_match_layout(self):
        baseline = _baseline(design_constraints={
            "qubit_count": 2, "layout_units": "um", "layout_width_um": 999.0,
            "layout_height_um": 100.0, "min_spacing_um": 10.0,
        })
        report = validate_reference_design_baseline(baseline)
        self.assertFalse(report.passed)
        self.assertIn("design_constraint_mismatch: layout_width_um", report.errors)

    def test_required_workflow_stages_must_be_declared(self):
        baseline = _baseline(workflow_stages=({"name": "physical_drc_lvs", "status": "blocked"},))
        report = validate_reference_design_baseline(baseline)
        self.assertFalse(report.passed)
        self.assertIn("workflow_stage_not_declared: lab_characterization", report.errors)

    def test_physical_and_lab_stages_cannot_be_marked_available_without_dependencies(self):
        stages = tuple(
            {"name": item["name"],
             "status": "available" if item["name"] in ("physical_drc_lvs", "lab_characterization") else item["status"]}
            for item in _baseline().workflow_stages
        )
        report = validate_reference_design_baseline(_baseline(workflow_stages=stages))
        self.assertFalse(report.passed)
        self.assertIn("physical_verification_available_without_selected_dependencies", report.errors)
        self.assertIn("lab_characterization_available_without_selected_instrument", report.errors)
        self.assertIn("workflow_stage_status_mismatch: physical_drc_lvs", report.errors)
        self.assertIn("workflow_stage_status_mismatch: lab_characterization", report.errors)

    def test_wrong_netlist_type_is_rejected(self):
        with self.assertRaises(TypeError):
            _baseline(netlist=object())


if __name__ == "__main__":
    unittest.main()
