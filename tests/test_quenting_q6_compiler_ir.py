import unittest

from idiot.quenting import (
    Circuit, CircuitIR, CompilerPipeline, IRInstruction,
)


class IdentityPass:
    name = "identity"
    version = "1"

    def run(self, module):
        return module


class DropFirstPass:
    name = "drop-first"
    version = "1"

    def run(self, module):
        return CircuitIR(module.qubits, module.instructions[1:])


class InvalidResultPass:
    name = "invalid"
    version = "1"

    def run(self, module):
        return object()


class WidthChangePass:
    name = "width-change"
    version = "1"

    def run(self, module):
        return CircuitIR(module.qubits + 1, module.instructions)


class QuentingCompilerIRTests(unittest.TestCase):
    def test_circuit_ir_round_trip_preserves_gate_sequence_and_angles(self):
        circuit = Circuit(3).h(0).rx(1, 0.125).cx(0, 2).swap(1, 2).rz(2, -0.75)
        module = CircuitIR.from_circuit(circuit)
        restored = module.to_circuit()
        self.assertEqual(restored.qubits, circuit.qubits)
        self.assertEqual(restored.operations, circuit.operations)
        self.assertEqual(
            [instruction.origin_index for instruction in module.instructions],
            list(range(len(circuit.operations))),
        )

    def test_ir_serialization_round_trip_and_stable_digest(self):
        module = CircuitIR.from_circuit(Circuit(2).h(0).cx(0, 1).rz(1, 0.5))
        restored = CircuitIR.from_dict(module.as_dict())
        self.assertEqual(restored, module)
        self.assertEqual(restored.canonical_json(), module.canonical_json())
        self.assertEqual(restored.digest(), module.digest())
        self.assertEqual(len(module.digest()), 64)

    def test_instruction_and_module_validation(self):
        with self.assertRaises(ValueError):
            IRInstruction("cx", (0,), ())
        with self.assertRaises(ValueError):
            IRInstruction("rx", (0,), (float("nan"),))
        with self.assertRaises(ValueError):
            IRInstruction("h", (0, 0))
        with self.assertRaises(ValueError):
            CircuitIR(1, (IRInstruction("x", (1,)),))
        with self.assertRaises(ValueError):
            CircuitIR(1, (), "99.0")

    def test_serialized_schema_rejects_unknown_or_missing_fields(self):
        with self.assertRaises(ValueError):
            CircuitIR.from_dict({"qubits": 1, "instructions": []})
        with self.assertRaises(ValueError):
            CircuitIR.from_dict({
                "schema_version": "1.0", "qubits": 1, "instructions": [],
                "unexpected": True,
            })

    def test_pipeline_with_no_passes_is_lossless(self):
        circuit = Circuit(2).h(0).cx(0, 1)
        result = CompilerPipeline().run(circuit)
        self.assertEqual(result.input_ir, result.output_ir)
        self.assertEqual(result.pass_records, ())
        self.assertEqual(result.output_ir.to_circuit().operations, circuit.operations)

    def test_pipeline_records_deterministic_pass_provenance(self):
        module = CircuitIR.from_circuit(Circuit(2).h(0).cx(0, 1))
        first = CompilerPipeline((IdentityPass(),)).run(module)
        second = CompilerPipeline((IdentityPass(),)).run(module)
        self.assertEqual(first.as_dict(), second.as_dict())
        self.assertEqual(first.pass_records[0].input_digest, module.digest())
        self.assertEqual(first.pass_records[0].output_digest, module.digest())

    def test_pipeline_pass_order_and_transformed_ir_are_recorded(self):
        module = CircuitIR.from_circuit(Circuit(2).h(0).cx(0, 1))
        result = CompilerPipeline((DropFirstPass(),)).run(module)
        self.assertEqual([item.opcode for item in result.output_ir.instructions], ["cx"])
        record = result.pass_records[0]
        self.assertEqual(record.pass_name, "drop-first")
        self.assertEqual(record.input_instruction_count, 2)
        self.assertEqual(record.output_instruction_count, 1)

    def test_pipeline_rejects_bad_pass_contracts_and_outputs(self):
        class MissingVersion:
            name = "bad"
            def run(self, module):
                return module

        with self.assertRaises(ValueError):
            CompilerPipeline((MissingVersion(),))
        with self.assertRaises(ValueError):
            CompilerPipeline((IdentityPass(), IdentityPass()))
        with self.assertRaises(TypeError):
            CompilerPipeline([IdentityPass()])
        with self.assertRaises(TypeError):
            CompilerPipeline((InvalidResultPass(),)).run(Circuit(1).h(0))
        with self.assertRaises(ValueError):
            CompilerPipeline((WidthChangePass(),)).run(Circuit(1).h(0))

    def test_pipeline_rejects_invalid_input(self):
        with self.assertRaises(TypeError):
            CompilerPipeline().run(object())


if __name__ == "__main__":
    unittest.main()
