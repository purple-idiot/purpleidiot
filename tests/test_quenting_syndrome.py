import pytest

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


def _run_with_data_error(syndrome_circuit, error_gate, qubit):
    circuit = Circuit(syndrome_circuit.circuit.qubits)
    if error_gate:
        getattr(circuit, error_gate)(qubit)
    circuit.operations.extend(syndrome_circuit.circuit.operations)
    result = StabilizerSimulator().run(circuit, shots=1, seed=7)
    return syndrome_circuit.record(result.most_likely)


def test_bit_flip_error_maps_to_expected_z_check_syndrome():
    checks = (
        StabilizerCheck("z01", ((0, "Z"), (1, "Z"))),
        StabilizerCheck("z12", ((1, "Z"), (2, "Z"))),
    )
    syndrome = build_syndrome_circuit(3, checks)
    record = _run_with_data_error(syndrome, "x", 0)
    assert record.check_names == ("z01", "z12")
    assert record.bits == (1, 0)


def test_phase_flip_error_maps_to_expected_x_check_syndrome():
    checks = (StabilizerCheck("x0", ((0, "X"),)),)
    syndrome = build_syndrome_circuit(1, checks)
    circuit = Circuit(syndrome.circuit.qubits)
    circuit.h(0)
    circuit.z(0)
    circuit.operations.extend(syndrome.circuit.operations)
    result = StabilizerSimulator().run(circuit, shots=1, seed=7)
    record = syndrome.record(result.most_likely)
    assert record.bits == (1,)


def test_negative_check_sign_is_reflected_in_syndrome_record():
    syndrome = build_syndrome_circuit(
        1, (StabilizerCheck("negative_z", ((0, "Z"),), sign=-1),)
    )
    record = _run_with_data_error(syndrome, None, 0)
    assert record.bits == (1,)


def test_syndrome_record_serializes_with_stable_schema():
    record = SyndromeRecord(("z01", "z12"), (1, 0))
    assert record.to_dict() == {
        "schema_version": "1.0",
        "check_names": ["z01", "z12"],
        "outcomes": [1, 0],
    }


def test_non_commuting_checks_are_rejected():
    checks = (
        StabilizerCheck("x0", ((0, "X"),)),
        StabilizerCheck("z0", ((0, "Z"),)),
    )
    with pytest.raises(ValueError, match="must commute"):
        build_syndrome_circuit(1, checks)


def test_invalid_check_inputs_are_rejected():
    with pytest.raises(ValueError, match="X and Z"):
        StabilizerCheck("y0", ((0, "Y"),))
    with pytest.raises(ValueError, match="outside"):
        build_syndrome_circuit(1, (StabilizerCheck("z1", ((1, "Z"),)),))
    with pytest.raises(ValueError, match="unique"):
        build_syndrome_circuit(1, (
            StabilizerCheck("same", ((0, "Z"),)),
            StabilizerCheck("same", ((0, "Z"),)),
        ))


def test_measurement_bitstring_and_record_validation_fail_closed():
    syndrome = build_syndrome_circuit(1, (StabilizerCheck("z0", ((0, "Z"),)),))
    with pytest.raises(ValueError, match="bitstring"):
        syndrome.record("2")
    with pytest.raises(ValueError, match="integer bits"):
        SyndromeRecord(("z0",), (True,))


class ExampleDecoder:
    def decode(self, record):
        assert record.bits == (1, 0)
        return DecoderResult(
            "example-repetition-decoder",
            (PauliCorrection(0, "X"),),
            {"strategy": "caller-supplied"},
        )


def test_caller_decoder_contract_returns_validated_correction():
    record = SyndromeRecord(("z01", "z12"), (1, 0))
    result = decode_syndrome(record, ExampleDecoder(), data_qubits=3)
    assert result.to_dict() == {
        "decoder_id": "example-repetition-decoder",
        "corrections": [{"qubit": 0, "pauli": "X"}],
        "metadata": {"strategy": "caller-supplied"},
    }


def test_decoder_output_and_correction_bounds_are_validated():
    record = SyndromeRecord(("z0",), (1,))

    class BadDecoder:
        def decode(self, _record):
            return {"correction": 0}

    with pytest.raises(TypeError, match="DecoderResult"):
        decode_syndrome(record, BadDecoder(), data_qubits=1)

    class OutOfRangeDecoder:
        def decode(self, _record):
            return DecoderResult("bad", (PauliCorrection(1, "X"),))

    with pytest.raises(ValueError, match="outside"):
        decode_syndrome(record, OutOfRangeDecoder(), data_qubits=1)


def test_decoder_result_rejects_duplicate_qubits_and_non_json_metadata():
    with pytest.raises(ValueError, match="duplicate"):
        DecoderResult("duplicate", (
            PauliCorrection(0, "X"), PauliCorrection(0, "Z")
        ))
    with pytest.raises(ValueError, match="JSON-compatible"):
        DecoderResult("bad-metadata", metadata={"not_finite": float("nan")})
