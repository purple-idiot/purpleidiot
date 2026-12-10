import unittest
from dataclasses import replace

from idiot import quenting
from idiot.quenting.physics_analysis import analyze_reference_transmon_spectrum
from idiot.quenting.physics_optimization import optimize_reference_transmon_parameters


class ReferenceTransmonPhysicsAnalysisTests(unittest.TestCase):
    def reference_specification(self):
        case = quenting.case("Design a two-qubit superconducting transmon chip.")
        proposal = case.propose_reference_design("two_qubit_transmon_reference")
        proposal.set_design_name("Northstar Q2")
        for requirement in proposal.requirements:
            proposal.accept(requirement.requirement_id, actor="product_director")
        approved = proposal.to_approved_specification()
        return quenting.build_chip_specification_from_approved_requirements(
            approved, parameter_source="synthetic_reference"
        )

    def test_runs_ideal_single_transmon_spectrum_for_each_qubit(self):
        specification = self.reference_specification()
        report = analyze_reference_transmon_spectrum(specification)

        self.assertEqual(report["analysis_type"], "ideal_transmon_spectrum")
        self.assertEqual(report["solver_status"], "converged")
        self.assertEqual(report["parameter_source"], "synthetic_reference")
        self.assertEqual([item["component_id"] for item in report["results"]], ["Q0", "Q1"])
        self.assertTrue(all(item["solver_converged"] for item in report["results"]))
        self.assertAlmostEqual(
            report["results"][0]["predicted_frequency_GHz"], 4.9863, places=3
        )
        self.assertAlmostEqual(
            report["results"][0]["predicted_anharmonicity_MHz"], -284.86, places=1
        )
        self.assertGreater(
            abs(report["results"][0]["anharmonicity_residual_MHz"]), 20.0
        )
        self.assertIn("qubit-qubit coupling", report["not_modelled"])
        self.assertIn("electromagnetic and thermal fields", report["not_modelled"])

    def test_newton_fit_matches_synthetic_frequency_and_anharmonicity_targets(self):
        specification = self.reference_specification()
        report = optimize_reference_transmon_parameters(specification)

        self.assertEqual(report["optimization_status"], "converged")
        self.assertEqual(len(report["results"]), 2)
        for result in report["results"]:
            self.assertTrue(result["target_fit_converged"])
            self.assertTrue(result["solver_converged"])
            self.assertLessEqual(abs(result["frequency_residual_MHz"]), 0.001)
            self.assertLessEqual(abs(result["anharmonicity_residual_MHz"]), 0.001)
            self.assertGreater(result["optimized_EJ_over_EC"], 1.0)
            self.assertLessEqual(result["iterations"], 12)

        self.assertAlmostEqual(
            report["results"][0]["optimized_EJ_GHz"], 15.34756, places=3
        )
        self.assertAlmostEqual(
            report["results"][0]["optimized_EC_GHz"], 0.22311, places=3
        )

    def test_optimizer_reports_non_convergence_instead_of_claiming_a_fit(self):
        specification = self.reference_specification()
        report = optimize_reference_transmon_parameters(
            specification, max_iterations=1
        )
        self.assertEqual(report["optimization_status"], "not_converged")
        self.assertTrue(all(
            not item["target_fit_converged"] for item in report["results"]
        ))

    def test_refuses_non_synthetic_specification(self):
        specification = self.reference_specification()
        changed = replace(
            specification,
            provenance={
                "design_classification": "user_supplied",
                "parameter_source": "user_supplied",
            },
        )
        with self.assertRaisesRegex(ValueError, "synthetic reference"):
            analyze_reference_transmon_spectrum(changed)


if __name__ == "__main__":
    unittest.main()
