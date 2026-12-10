import unittest

from idiot.quenting.chip_spec import (
    ChipComponent, ChipNet, ChipSpecification, PhysicalPrimitive,\n    build_two_qubit_transmon_reference,
)


def _spec():
    q0 = ChipComponent(
        "Q0", "transmon",
        (PhysicalPrimitive("island", "rectangle", "metal", ((10, 10), (30, 20))),
         PhysicalPrimitive("junction", "path", "junction", ((20, 20), (21, 20)), width_um=0.1)),
        ("drive", "readout"),
        {"target_frequency_ghz": 5.0, "evidence": "synthetic_design_input"},
    )
    q1 = ChipComponent(
        "Q1", "transmon",
        (PhysicalPrimitive("island", "rectangle", "metal", ((70, 10), (90, 20))),),
        ("drive", "readout"),
    )
    return ChipSpecification(
        "transmon-2q", "r1", "Two-qubit transmon reference",
        100, 60, (q0, q1),
        (ChipNet("readout-bus", ("Q0.readout", "Q1.readout")),),
        {"substrate": "caller-selected", "process": "unselected"},
        {"classification": "synthetic"},
    )


class ChipSpecificationTests(unittest.TestCase):
    def test_reference_builder_creates_two_qubits_and_connected_layout(self):
        spec = build_two_qubit_transmon_reference()
        self.assertEqual(spec.design_id, "quenting-2q-transmon")
        self.assertEqual(
            {item.kind for item in spec.components},
            {"transmon", "coupler", "resonator", "feedline", "bond_pad"},
        )
        self.assertEqual(len([item for item in spec.components if item.kind == "transmon"]), 2)
        self.assertEqual(len(spec.nets), 7)
        self.assertEqual(spec.process_assumptions["pdk_status"], "not_selected")

    def test_round_trip_and_digest_are_deterministic(self):
        first = _spec()
        second = ChipSpecification.from_dict(first.as_dict())
        self.assertEqual(first.canonical_json(), second.canonical_json())
        self.assertEqual(first.digest(), second.digest())

    def test_rejects_unknown_terminal(self):
        spec = _spec().as_dict()
        spec["nets"][0]["terminals"] = ["Q0.readout", "Q9.readout"]
        with self.assertRaisesRegex(ValueError, "unknown terminal"):
            ChipSpecification.from_dict(spec)

    def test_rejects_geometry_outside_die(self):
        component = ChipComponent(
            "Q0", "transmon",
            (PhysicalPrimitive("island", "rectangle", "metal", ((90, 10), (110, 20))),),
        )
        with self.assertRaisesRegex(ValueError, "exceeds die outline"):
            ChipSpecification("d", "r1", "bad", 100, 60, (component,), ())

    def test_rejects_unconnected_terminal_assigned_twice(self):
        spec = _spec().as_dict()
        spec["nets"].append({"net_id": "duplicate", "terminals": ["Q0.readout", "Q1.drive"]})
        with self.assertRaisesRegex(ValueError, "more than one net"):
            ChipSpecification.from_dict(spec)

    def test_rejects_nonfinite_parameters(self):
        component = ChipComponent(
            "Q0", "transmon",
            (PhysicalPrimitive("island", "circle", "metal", ((20, 20),), radius_um=5),),
            parameters={"frequency": float("nan")},
        )
        with self.assertRaisesRegex(ValueError, "finite JSON"):
            ChipSpecification("d", "r1", "bad", 100, 60, (component,), ())


if __name__ == "__main__":
    unittest.main()
