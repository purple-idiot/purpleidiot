import unittest

from idiot.eda import DesignRef, PayloadRef, RequirementRef
from idiot.quenting.requirements import QuantumRequirement
from idiot.quenting.ueif import build_quenting_requirement_ref
from idiot.tacto.models import Product, ProductRequirement
from idiot.tacto.ueif import build_tacto_requirement_ref


class DomainRequirementIntakeTests(unittest.TestCase):
    def test_tacto_requirement_uses_existing_product_requirement_model(self):
        requirement = ProductRequirement(
            title="Thermal limit",
            statement="The enclosure temperature shall remain below 60 C.",
            source="customer-brief/rev-2",
            target_value=60,
            unit="degC",
            constraints={"maximum": 60, "measurement_point": "enclosure"},
            owner_ref="thermal-team",
        )
        product = Product(
            name="Controller",
            product_type="iot",
            requirements=[requirement],
        )
        payload = PayloadRef("tacto-requirement", "workspace://tacto/req-1")
        ref = build_tacto_requirement_ref(
            product, requirement, payload, "2026-12-09T00:00:00Z",
        )
        self.assertEqual(ref.domain, "tacto.product")
        self.assertEqual(ref.domain_requirement_id, requirement.requirement_id)
        self.assertEqual(ref.source_ref, "customer-brief/rev-2")
        self.assertEqual(ref.owner_ref, "thermal-team")
        self.assertEqual(ref.payload_digest, __import__(
            "hashlib"
        ).sha256(__import__(
            "idiot.tacto.ueif", fromlist=["serialize_tacto_requirement_document"]
        ).serialize_tacto_requirement_document(requirement)).hexdigest())

    def test_tacto_rejects_non_finite_constraint_values(self):
        with self.assertRaisesRegex(ValueError, "finite JSON"):
            ProductRequirement(
                title="Invalid", statement="Invalid constraint",
                constraints={"maximum": float("nan")},
            )

    def test_tacto_rejects_requirement_not_owned_by_product(self):
        product = Product(name="Controller", product_type="iot")
        requirement = ProductRequirement(title="Thermal", statement="Below 60 C")
        with self.assertRaisesRegex(ValueError, "does not belong"):
            build_tacto_requirement_ref(
                product, requirement,
                PayloadRef("tacto-requirement", "workspace://tacto/req"),
                "2026-12-09T00:00:00Z",
            )

    def test_quenting_requirement_preserves_quantum_specific_fields(self):
        requirement = QuantumRequirement(
            title="Readout fidelity",
            statement="Readout fidelity shall meet the target.",
            category="performance",
            target_value=0.995,
            unit="ratio",
            constraints={"platform": "superconducting", "minimum_shots": 1000},
            source_ref="architecture/rev-4",
            owner_ref="quantum-team",
        )
        ref = build_quenting_requirement_ref(
            requirement,
            DesignRef("quenting.quantum", "chip-1", "rev-4"),
            PayloadRef("quantum-requirement", "workspace://quenting/req-1"),
            "2026-12-09T00:00:00Z",
        )
        self.assertEqual(ref.domain, "quenting.quantum")
        self.assertEqual(ref.owner_ref, "quantum-team")
        self.assertEqual(ref.source_ref, "architecture/rev-4")

    def test_quenting_bridge_rejects_wrong_domain(self):
        requirement = QuantumRequirement(
            title="Connectivity", statement="Required connectivity shall exist."
        )
        with self.assertRaisesRegex(ValueError, "Quenting"):
            build_quenting_requirement_ref(
                requirement,
                DesignRef("tacto.product", "product-1", "rev-1"),
                PayloadRef("quantum-requirement", "workspace://quenting/req"),
                "2026-12-09T00:00:00Z",
            )

    def test_quenting_requirement_rejects_non_finite_constraints(self):
        with self.assertRaisesRegex(ValueError, "finite JSON"):
            QuantumRequirement(
                title="Bad target", statement="Target shall be bounded.",
                constraints={"max_error": float("nan")},
            )


if __name__ == "__main__":
    unittest.main()
