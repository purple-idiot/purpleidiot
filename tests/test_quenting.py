import math

import pytest

from idiot import quenting


def test_public_import_and_bell_state_simulation():
    project = quenting.Project("Bell demo")
    chip = project.chip("QP-2", "superconducting", 2, connectivity=((0, 1),))
    circuit = chip.circuit()
    circuit.h(0).cnot(0, 1)
    result = chip.simulate(circuit, shots=512, seed=7)
    assert set(result.counts) <= {"00", "11"}
    assert sum(result.counts.values()) == 512
    assert math.isclose(sum(abs(value) ** 2 for value in result.statevector), 1.0)
    assert result.most_likely in {"00", "11"}


def test_single_qubit_gate_and_seeded_measurement():
    circuit = quenting.Circuit(1).x(0)
    result = quenting.StateVectorSimulator().run(circuit, shots=20, seed=1)
    assert result.counts == {"1": 20}


def test_rotation_gate_produces_balanced_state():
    circuit = quenting.Circuit(1).ry(0, math.pi / 2)
    state = quenting.StateVectorSimulator().statevector(circuit)
    assert math.isclose(abs(state[0]) ** 2, 0.5, rel_tol=1e-8)
    assert math.isclose(abs(state[1]) ** 2, 0.5, rel_tol=1e-8)


def test_device_platform_and_connectivity_validation():
    with pytest.raises(ValueError):
        quenting.DeviceModel("unknown", 2)
    with pytest.raises(ValueError):
        quenting.DeviceModel("photonic", 2, connectivity=((0, 2),))


def test_noise_validation_and_simulation():
    noise = quenting.NoiseModel(bit_flip=1.0)
    result = quenting.StateVectorSimulator().run(
        quenting.Circuit(1), shots=8, noise=noise, seed=3
    )
    assert result.counts == {"1": 8}


def test_circuit_rejects_bad_indices_and_simulator_bounds():
    with pytest.raises(ValueError):
        quenting.Circuit(1).h(1)
    with pytest.raises(ValueError):
        quenting.StateVectorSimulator(max_qubits=1).statevector(quenting.Circuit(2))


def test_design_manifest_is_explicit_about_scope(tmp_path):
    chip = quenting.Project("P").chip("C", "silicon_spin", 2)
    report = chip.verify()
    assert report.passed
    output = tmp_path / "design.json"
    manifest = chip.export_design(output)
    assert manifest["scope"] == "engineering_manifest_only_not_fabrication_ready"
    assert output.exists()
