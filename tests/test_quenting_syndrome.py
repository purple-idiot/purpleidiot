import unittest

from idiot.quenting.circuit import Circuit
from idiot.quenting.stabilizer import StabilizerSimulator
from idiot.quenting.syndrome import (
    DecoderResult,
    PauliCorrection,
    StabilizerCheck,
    SyndromeRecord,
    build_syndrome_circuit,
    decode_syndrome,
)


class SyndromeCircuitTests(unittest.TestCase):
    @staticmethod
    def run_with_data_error(syndrome_circuit, error_gate, qubit):
        circuit = Circuit(syndrome_circuit.circuit.qubits)
        if error_gate:
            getattr(circuit, error_gate)(qubit)
        circuit.operations.extend(syndrome_circuit.circuit.operations)
        result = StabilizerSimulator().run(circuit, shots=1, seed=7)
        return syndrome_circuit.record(result.most_likely)

    def test_bit_flip_error_maps_to_expected_z_check_syndrome(self):
        checks = (
            StabilizerCheck("z01", ((0, "Z"), (1, "Z"))),
            StabilizerCheck("z12", ((1, "Z"), (2, "Z"))),
        )
        syndrome = build_syndrome_circuit(3, checks)
        record = self.run_with_data_error(syndrome, "x", 0)
        self.assertEqual(record.check_names, ("z01", "z12"))
        self.assertEqual(record.bits, (1, 0))

    def test_phase_flip_error_maps_to_expected_x_check_syndrome(self):
        checks = (StabilizerCheck("x0", ((0, "X"),)),)
        syndrome = build_syndrome_circuit(1, checks)
        circuit = Circuit(syndrome.circuit.qubits)
        circuit.h(0)
        circuit.z(0)
        circuit.operations.extend(syndrome.circuit.operations)
        result = StabilizerSimulator().run(circuit, shots=1, seed=7)
        record = syndrome.record(result.most_likely)
        self.assertEqual(record.bits, (1,))

    def test_negative_check_sign_is_reflected_in_syndrome_record(self):
        syndrome = build_syndrome_circuit(
            1, (StabilizerCheck("negative_z", ((0, "Z"),), sign=-1),)
        )
        record = self.run_with_data_error(syndrome, None, 0)
        self.assertEqual(record.bits, (1,))

    def test_syndrome_record_serializes_with_stable_schema(self):
        record = SyndromeRecord(("z01", "z12"), (1, 0))
        self.assertEqual(record.to_dict(), {
            "schema_version": "1.0",
            "check_names": ["z01", "z12"],
            "outcomes": [1, 0],
        })

    def test_non_commuting_checks_are_rejected(self):
        checks = (
            StabilizerCheck("x0", ((0, "X"),)),
            StabilizerCheck("z0", ((0, "Z"),)),
        )
        with self.assertRaisesRegex(ValueError, "must commute"):
            build_syndrome_circuit(1, checks)

    def test_invalid_check_inputs_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "X and Z"):
            StabilizerCheck("y0", ((0, "Y"),))
        with self.assertRaisesRegex(ValueError, "outside"):
            build_syndrome_circuit(1, (StabilizerCheck("z1", ((1, "Z"),)),))
        with self.assertRaisesRegex(ValueError, "unique"):
            build_syndrome_circuit(1, (
                StabilizerCheck("same", ((0, "Z"),)),
                StabilizerCheck("same", ((0, "Z"),)),
            ))

    def test_measurement_bitstring_and_record_validation_fail_closed(self):
        syndrome = build_syndrome_circuit(1, (StabilizerCheck("z0", ((0, "Z"),)),))
        with self.assertRaisesRegex(ValueError, "bitstring"):
            syndrome.record("2")
        with self.assertRaisesRegex(ValueError, "integer bits"):
            SyndromeRecord(("z0",), (True,))

    def test_caller_decoder_contract_returns_validated_correction(self):
        record = SyndromeRecord(("z01", "z12"), (1, 0))

        class ExampleDecoder:
            def decode(self, supplied_record):
                self_outer.assertEqual(supplied_record.bits, (1, 0))
                return DecoderResult(
                    "example-repetition-decoder",
                    (PauliCorrection(0, "X"),),
                    {"strategy": "caller-supplied"},
                )

        self_outer = self
        result = decode_syndrome(record, ExampleDecoder(), data_qubits=3)
        self.assertEqual(result.to_dict(), {
            "decoder_id": "example-repetition-decoder",
            "corrections": [{"qubit": 0, "pauli": "X"}],
            "metadata": {"strategy": "caller-supplied"},
        })

    def test_decoder_output_and_correction_bounds_are_validated(self):
        record = SyndromeRecord(("z0",), (1,))

        class BadDecoder:
            def decode(self, _record):
                return {"correction": 0}

        with self.assertRaisesRegex(TypeError, "DecoderResult"):
            decode_syndrome(record, BadDecoder(), data_qubits=1)

        class OutOfRangeDecoder:
            def decode(self, _record):
                return DecoderResult("bad", (PauliCorrection(1, "X"),))

        with self.assertRaisesRegex(ValueError, "outside"):
            decode_syndrome(record, OutOfRangeDecoder(), data_qubits=1)

    def test_decoder_result_rejects_duplicate_qubits_and_non_json_metadata(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            DecoderResult("duplicate", (
                PauliCorrection(0, "X"), PauliCorrection(0, "Z")
            ))
        with self.assertRaisesRegex(ValueError, "JSON-compatible"):
            DecoderResult("bad-metadata", metadata={"not_finite": float("nan")})


if __name__ == "__main__":
    unittest.main()
