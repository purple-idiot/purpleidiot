import unittest

from idiot import quenting
from idiot.quenting.chip_spec import ChipSpecification
from idiot.quenting.layout_engine import validate_physical_geometry


class RequirementsToChipSpecificationTests(unittest.TestCase):
    def approved_requirements(self):
        case = quenting.case(
            "Design a provider-neutral two-qubit superconducting transmon chip."
        )
        proposal = case.propose_reference_design(
            "two_qubit_transmon_reference"
        )
        proposal.set_design_name("Northstar Q2")
        for requirement in proposal.requirements:
            proposal.accept(requirement.requirement_id, actor="product_director")
        return proposal.to_approved_specification()

    def test_approved_requirements_generate_explicit_synthetic_reference_spec(self):
        approved = self.approved_requirements()
        specification = quenting.build_chip_specification_from_approved_requirements(
            approved, parameter_source="synthetic_reference"
        )

        self.assertIsInstance(specification, ChipSpecification)
        self.assertEqual(specification.name, "Northstar Q2")
        self.assertEqual(specification.die_width_um, 5000.0)
        self.assertEqual(specification.die_height_um, 3000.0)
        self.assertEqual(
            specification.provenance["parameter_source"], "synthetic_reference"
        )
        self.assertEqual(
            specification.provenance["source_approved_requirements_digest"],
            approved["specification_digest"],
        )
        self.assertEqual(
            specification.provenance["physical_readiness"],
            "not_process_qualified",
        )
        self.assertEqual(
            specification.process_assumptions["pdk_status"], "not_selected"
        )
        report = validate_physical_geometry(specification)
        self.assertTrue(report.passed)
        self.assertIn("No process design rules or PDK layer map were evaluated.", report.warnings)

        restored = ChipSpecification.from_dict(specification.as_dict())
        self.assertEqual(restored.as_dict(), specification.as_dict())
        self.assertEqual(restored.digest(), specification.digest())

    def test_generator_requires_explicit_synthetic_parameter_source(self):
        approved = self.approved_requirements()

        with self.assertRaises(ValueError):
            quenting.build_chip_specification_from_approved_requirements(
                approved, parameter_source="user_supplied"
            )

    def test_unapproved_or_tampered_requirements_are_rejected(self):
        case = quenting.case("Design a two-qubit transmon chip.")
        proposal = case.propose_reference_design(
            "two_qubit_transmon_reference"
        )
        proposal.set_design_name("Northstar Q2")
        with self.assertRaises(ValueError):
            proposal.to_approved_specification()

        approved = self.approved_requirements()
        tampered = dict(approved)
        tampered["design_name"] = "Different design"
        with self.assertRaises(ValueError):
            quenting.build_chip_specification_from_approved_requirements(
                tampered, parameter_source="synthetic_reference"
            )

    def test_profile_identity_and_requirement_catalog_are_validated(self):
        approved = self.approved_requirements()
        tampered = dict(approved)
        tampered["profile_name"] = "Unrelated profile"
        tampered["specification_digest"] = "0" * 64

        with self.assertRaises(ValueError):
            quenting.validate_approved_specification(tampered)


if __name__ == "__main__":
    unittest.main()
