"""Q9.1 characterization template catalog and plan-builder tests."""
import unittest

from idiot.quenting.characterization_templates import (
    CHARACTERIZATION_TEMPLATE_SCHEMA_VERSION,
    CharacterizationTemplate,
    CharacterizationTemplateCatalog,
    standard_characterization_templates,
)
from idiot.quenting.lab import ExperimentPlan, ExperimentSpec


class CharacterizationTemplateTests(unittest.TestCase):
    def setUp(self):
        self.catalog = CharacterizationTemplateCatalog()

    def test_standard_catalog_contains_five_provider_neutral_templates(self):
        templates = self.catalog.templates()
        self.assertEqual(len(templates), 5)
        self.assertEqual(
            {item.category for item in templates},
            {"coherence", "gate_fidelity", "readout_fidelity", "drift"},
        )
        self.assertEqual(templates[0].as_dict()["schema_version"],
                         CHARACTERIZATION_TEMPLATE_SCHEMA_VERSION)

    def test_t1_template_builds_existing_lab_plan(self):
        plan = self.catalog.build_plan(
            "coherence.t1", "t1-run", (1.0, 2.0, 4.0),
            {"qubit": "q0", "shots": 2048},
        )
        self.assertIsInstance(plan, ExperimentPlan)
        self.assertEqual(len(plan.experiments), 3)
        self.assertTrue(all(isinstance(item, ExperimentSpec) for item in plan.experiments))
        self.assertEqual(plan.experiments[1].parameters["delay_us"], 2.0)
        self.assertEqual(plan.experiments[1].measurement, "excited_state_population")
        self.assertEqual(plan.experiments[1].unit, "probability")
        self.assertEqual(plan.experiments[1].parameters["qubit"], "q0")

    def test_t2_template_requires_detuning_and_preserves_it(self):
        with self.assertRaisesRegex(ValueError, "detuning_hz"):
            self.catalog.build_plan(
                "coherence.t2_ramsey", "t2", (1.0, 2.0),
                {"qubit": "q0", "shots": 1000},
            )
        plan = self.catalog.build_plan(
            "coherence.t2_ramsey", "t2", (1.0, 2.0),
            {"qubit": "q0", "shots": 1000, "detuning_hz": 125000.0},
        )
        self.assertEqual(plan.experiments[0].parameters["detuning_hz"], 125000.0)

    def test_gate_fidelity_uses_increasing_positive_integer_lengths(self):
        plan = self.catalog.build_plan(
            "gate.fidelity", "gate", (1, 5, 10),
            {"qubit": "q1", "gate": "cz", "shots": 4096},
        )
        self.assertEqual(
            [item.parameters["sequence_length"] for item in plan.experiments],
            [1, 5, 10],
        )
        with self.assertRaisesRegex(ValueError, "positive integers"):
            self.catalog.build_plan(
                "gate.fidelity", "bad", (1, 2.5),
                {"qubit": "q1", "gate": "cz", "shots": 100},
            )

    def test_readout_template_requires_both_basis_states(self):
        plan = self.catalog.build_plan(
            "readout.assignment", "readout", (0, 1),
            {"qubit": "q2", "shots": 2000},
        )
        self.assertEqual(
            [item.parameters["prepared_state"] for item in plan.experiments],
            [0, 1],
        )
        with self.assertRaisesRegex(ValueError, "both basis states"):
            self.catalog.build_plan(
                "readout.assignment", "bad", (0,),
                {"qubit": "q2", "shots": 2000},
            )

    def test_drift_template_uses_caller_supplied_unit_and_elapsed_time(self):
        plan = self.catalog.build_plan(
            "drift.parameter", "drift", (0.0, 60.0, 120.0),
            {"parameter": "readout_frequency", "unit": "MHz",
             "instrument_id": "instrument-1", "operator": "operator-1"},
        )
        self.assertEqual(plan.experiments[0].unit, "MHz")
        self.assertEqual(plan.experiments[2].parameters["elapsed_s"], 120.0)

    def test_context_and_sweep_are_strictly_validated(self):
        with self.assertRaisesRegex(ValueError, "missing required context"):
            self.catalog.build_plan("coherence.t1", "missing", (1.0,), {"qubit": "q0"})
        with self.assertRaisesRegex(ValueError, "strictly increasing"):
            self.catalog.build_plan(
                "coherence.t1", "unordered", (2.0, 1.0),
                {"qubit": "q0", "shots": 100},
            )
        with self.assertRaisesRegex(ValueError, "finite"):
            self.catalog.build_plan(
                "coherence.t1", "nan", (float("nan"),),
                {"qubit": "q0", "shots": 100},
            )
        with self.assertRaises(ValueError):
            self.catalog.build_plan(
                "coherence.t1", "reserved", (1.0,),
                {"qubit": "q0", "shots": 100, "template_id": "override"},
            )

    def test_context_must_be_json_compatible_and_finite(self):
        with self.assertRaisesRegex(ValueError, "JSON-compatible"):
            self.catalog.build_plan(
                "coherence.t1", "bad-context", (1.0,),
                {"qubit": "q0", "shots": float("inf")},
            )

    def test_custom_templates_can_be_registered_without_vendor_assumptions(self):
        custom = CharacterizationTemplate(
            "custom.coherence", "Custom coherence", "coherence",
            "signal", "normalized", "delay", "ms", ("device",),
            "positive_number", "User-defined coherence sweep.",
        )
        catalog = CharacterizationTemplateCatalog((custom,))
        self.assertEqual(catalog.get("custom.coherence"), custom)
        self.assertEqual(len(standard_characterization_templates()), 5)
        with self.assertRaises(ValueError):
            CharacterizationTemplateCatalog((custom, custom))

    def test_template_schema_rejects_bad_required_context(self):
        with self.assertRaisesRegex(TypeError, "tuple"):
            CharacterizationTemplate(
                "bad", "Bad", "coherence", "signal", "unit", "delay", "s",
                ["device"], "positive_number", "Bad template",
            )


if __name__ == "__main__":
    unittest.main()
