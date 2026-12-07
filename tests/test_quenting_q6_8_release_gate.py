"""Q6.8 end-to-end compiler/QEC release-gate acceptance tests.

These are deterministic software integration fixtures. They do not constitute
physical-device, decoder-performance or fault-tolerance qualification.
"""
import json
import unittest

from idiot.quenting import (
    Circuit,
    CircuitIR,
    CompilerPipeline,
    DecoderResult,
    PauliCorrection,
    StabilizerCheck,
    StabilizerSimulator,
    StateVectorSimulator,
    SyndromeRecord,
    TargetProfile,
    build_syndrome_circuit,
    compare_compilation_noise,
    compile_circuit_for_target,
    decode_syndrome,
    estimate_logical_resources,
    schedule_circuit,
    state_fidelity,
    validate_circuit_for_target,
)


class _IdentityPass:
    name = "q68-release-identity"
    version = "1.0"

    def run(self, module):
        return module


class _FixtureDecoder:
    def decode(self, record):
        if record.check_names != ("z01", "z12"):
            raise AssertionError("unexpected syndrome check ordering")
        return DecoderResult(
            "q68-fixture-decoder",
            (PauliCorrection(0, "X"),),
            {"fixture": "synthetic", "version": 1},
        )


def _release_evidence():
    source = Circuit(2).h(0).cx(0, 1).rz(1, 0.25)
    target = TargetProfile(
        "q68-explicit-fixture",
        2,
        ("h", "cx", "rz", "x", "z"),
        connectivity=((0, 1),),
        directed_connectivity=((0, 1),),
    )

    source_ir = CircuitIR.from_circuit(source)
    restored_ir = CircuitIR.from_dict(source_ir.as_dict())
    pipeline = CompilerPipeline((_IdentityPass(),)).run(restored_ir)
    compiled = compile_circuit_for_target(
        pipeline.output_ir.to_circuit(), target
    )
    compatibility = validate_circuit_for_target(compiled.circuit, target)
    if not compatibility.compatible:
        raise AssertionError("compiled circuit failed explicit target validation")

    simulator = StateVectorSimulator()
    fidelity = state_fidelity(
        simulator.statevector(source),
        simulator.statevector(compiled.circuit),
    )

    schedule = schedule_circuit(
        compiled.circuit,
        {"h": 1.0, "cx": 2.0, "rz": 1.0},
        "caller_cycles",
        target_profile=target,
    )
    noise = compare_compilation_noise(
        source,
        compiled.circuit,
        {"h": 0.001, "cx": 0.01, "rz": 0.002},
        provenance="Q6.8 synthetic acceptance fixture v1",
    )

    checks = (
        StabilizerCheck("z01", ((0, "Z"), (1, "Z"))),
        StabilizerCheck("z12", ((1, "Z"), (2, "Z"))),
    )
    syndrome_circuit = build_syndrome_circuit(3, checks)
    error_circuit = Circuit(syndrome_circuit.circuit.qubits).x(0)
    error_circuit.operations.extend(syndrome_circuit.circuit.operations)
    measurement = StabilizerSimulator().run(
        error_circuit, shots=1, seed=17
    ).most_likely
    syndrome = syndrome_circuit.record(measurement)
    decoder = decode_syndrome(syndrome, _FixtureDecoder(), data_qubits=3)

    resources = estimate_logical_resources(
        10,
        0.001,
        0.001,
        code_family="rotated_surface_code",
        threshold_error_rate=0.01,
        logical_error_prefactor=0.1,
        area_coefficient=2.0,
        linear_coefficient=1.0,
        constant_overhead=4.0,
        min_distance=3,
        max_distance=51,
        model_provenance="Q6.8 synthetic acceptance fixture v1",
    )

    return {
        "schema_version": "q6.8-evidence-1.0",
        "source_ir_digest": source_ir.digest(),
        "roundtrip_ir_digest": restored_ir.digest(),
        "pipeline": pipeline.as_dict(),
        "compiled_gate_sequence": [
            {"name": op.name, "targets": list(op.targets), "params": list(op.params)}
            for op in compiled.circuit.operations
        ],
        "compilation_report": compiled.report.as_dict(),
        "target_compatibility": compatibility.as_dict(),
        "state_fidelity": fidelity,
        "schedule": schedule.as_dict(),
        "noise_model": noise.as_dict(),
        "syndrome": syndrome.to_dict(),
        "decoder": decoder.to_dict(),
        "logical_resources": resources.as_dict(),
    }


class CompilerQECReleaseGateTests(unittest.TestCase):
    def test_compiler_ir_roundtrip_and_pass_provenance_are_reproducible(self):
        evidence = _release_evidence()
        self.assertEqual(
            evidence["source_ir_digest"], evidence["roundtrip_ir_digest"]
        )
        self.assertEqual(
            evidence["pipeline"]["input_digest"],
            evidence["pipeline"]["output_digest"],
        )
        self.assertEqual(
            evidence["pipeline"]["pass_records"][0]["pass_name"],
            "q68-release-identity",
        )

    def test_target_constraints_and_compilation_semantics_are_preserved(self):
        evidence = _release_evidence()
        self.assertTrue(evidence["target_compatibility"]["compatible"])
        self.assertAlmostEqual(evidence["state_fidelity"], 1.0, places=10)
        self.assertEqual(
            evidence["compilation_report"]["equivalence"],
            "unitary equivalence up to global phase",
        )

    def test_schedule_and_noise_evidence_are_explicit_and_repeatable(self):
        evidence = _release_evidence()
        self.assertEqual(evidence["schedule"]["report"]["target_id"],
                         "q68-explicit-fixture")
        self.assertEqual(evidence["schedule"]["report"]["time_unit"],
                         "caller_cycles")
        self.assertEqual(evidence["schedule"]["report"]["makespan"], 4.0)
        self.assertEqual(
            evidence["noise_model"]["provenance"],
            "Q6.8 synthetic acceptance fixture v1",
        )
        self.assertAlmostEqual(
            evidence["noise_model"]["source_expected_success"],
            evidence["noise_model"]["candidate_expected_success"],
        )

    def test_qec_syndrome_and_decoder_contract_integrate_with_resource_model(self):
        evidence = _release_evidence()
        self.assertEqual(evidence["syndrome"]["check_names"], ["z01", "z12"])
        self.assertEqual(evidence["syndrome"]["outcomes"], [1, 0])
        self.assertEqual(evidence["decoder"]["decoder_id"], "q68-fixture-decoder")
        self.assertEqual(evidence["decoder"]["corrections"],
                         [{"qubit": 0, "pauli": "X"}])
        self.assertTrue(evidence["logical_resources"]["target_met"])
        self.assertEqual(evidence["logical_resources"]["code_family"],
                         "rotated_surface_code")

    def test_complete_release_evidence_is_canonical_and_deterministic(self):
        first = json.dumps(_release_evidence(), sort_keys=True,
                           separators=(",", ":"), allow_nan=False)
        second = json.dumps(_release_evidence(), sort_keys=True,
                            separators=(",", ":"), allow_nan=False)
        self.assertEqual(first, second)
        self.assertIn('"schema_version":"q6.8-evidence-1.0"', first)

    def test_decoder_cannot_escape_declared_data_register(self):
        record = SyndromeRecord(("z01",), (1,))

        class OutOfRangeDecoder:
            def decode(self, _record):
                return DecoderResult("invalid-fixture", (PauliCorrection(3, "X"),))

        with self.assertRaisesRegex(ValueError, "outside"):
            decode_syndrome(record, OutOfRangeDecoder(), data_qubits=3)


if __name__ == "__main__":
    unittest.main()
