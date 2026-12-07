"""Provider-neutral Variational Quantum Eigensolver reference workflow.

The optimizer and simulation backend are explicit caller inputs. Pauli terms
are measured independently using computational-basis samples; no provider,
optimizer, shot count, or device is selected implicitly.
"""
import math
from dataclasses import dataclass

from .circuit import Circuit
from .physics import Hamiltonian


@dataclass(frozen=True)
class VQEResult:
    """Immutable VQE result with the observed objective evaluation history."""

    optimal_parameters: tuple
    energy: float
    evaluations: int
    energy_history: tuple
    backend_name: str
    shots_per_term: int


def _validated_parameters(values, name):
    if isinstance(values, (str, bytes)):
        raise TypeError("{} must be an iterable of finite real numbers".format(name))
    try:
        result = tuple(values)
    except TypeError:
        raise TypeError("{} must be an iterable of finite real numbers".format(name))
    if not result:
        raise ValueError("{} must contain at least one parameter".format(name))
    for value in result:
        if (isinstance(value, bool) or not isinstance(value, (int, float))
                or not math.isfinite(value)):
            raise ValueError("{} must contain only finite real numbers".format(name))
    return tuple(float(value) for value in result)


def _pauli_measurement_circuit(state_preparation, operators):
    """Copy an ansatz and rotate each non-Z Pauli axis into the Z basis."""
    circuit = state_preparation.copy()
    for qubit, axis in operators:
        if axis == "X":
            circuit.h(qubit)
        elif axis == "Y":
            circuit.rx(qubit, math.pi / 2.0)
        elif axis != "Z":
            raise ValueError("unsupported measurement axis: {}".format(axis))
    return circuit


def _sampled_pauli_expectation(counts, operators, qubits):
    if not hasattr(counts, "items"):
        raise TypeError("backend result must expose a counts mapping")
    total = 0
    weighted = 0
    for bitstring, count in counts.items():
        if (not isinstance(bitstring, str) or len(bitstring) != qubits
                or any(bit not in "01" for bit in bitstring)):
            raise ValueError("backend returned an invalid measurement bitstring")
        if isinstance(count, bool) or not isinstance(count, int) or count < 0:
            raise ValueError("backend returned an invalid measurement count")
        parity = sum(int(bitstring[qubits - 1 - qubit])
                     for qubit, _axis in operators) % 2
        total += count
        weighted += (-1 if parity else 1) * count
    if total < 1:
        raise ValueError("backend returned no measurement samples")
    return weighted / float(total)


def variational_quantum_eigensolver(
        ansatz, hamiltonian, initial_parameters, optimizer, backend,
        shots=1024, seed=None):
    """Minimize a Pauli-sum Hamiltonian using an explicit ansatz/optimizer/backend.

    Args:
        ansatz: Callable receiving a parameter tuple and returning a Circuit.
        hamiltonian: Existing Quenting Hamiltonian containing real Pauli terms.
        initial_parameters: Non-empty finite real parameter sequence.
        optimizer: Callable receiving objective and initial parameters, and
            returning the final finite parameter sequence.
        backend: Explicit backend exposing capabilities and run().
        shots: Positive sample count for each non-identity Pauli term.
        seed: Optional non-negative integer seed.

    Returns:
        VQEResult containing the final sampled energy and objective history.

    Each non-identity Pauli term is measured in its own basis-rotated circuit.
    Identity terms are added exactly. No commuting-term grouping, automatic
    optimizer/backend selection, or physical QPU validation is performed.
    """
    if not callable(ansatz):
        raise TypeError("ansatz must be callable")
    if not isinstance(hamiltonian, Hamiltonian):
        raise TypeError("hamiltonian must be a Hamiltonian")
    initial = _validated_parameters(initial_parameters, "initial_parameters")
    if not callable(optimizer):
        raise TypeError("optimizer must be a callable objective optimizer")
    if isinstance(shots, bool) or not isinstance(shots, int) or shots < 1:
        raise ValueError("shots must be a positive integer")
    if seed is not None and (
            isinstance(seed, bool) or not isinstance(seed, int) or seed < 0):
        raise ValueError("seed must be a non-negative integer or None")
    run = getattr(backend, "run", None)
    capabilities = getattr(backend, "capabilities", None)
    if not callable(run) or capabilities is None:
        raise TypeError("backend must expose capabilities and run()")
    backend_name = getattr(capabilities, "name", None)
    max_qubits = getattr(capabilities, "max_qubits", None)
    if not isinstance(backend_name, str) or not backend_name:
        raise TypeError("backend capabilities must expose a non-empty name")
    if (isinstance(max_qubits, bool) or not isinstance(max_qubits, int)
            or max_qubits < hamiltonian.qubits):
        raise ValueError("backend capability limit is smaller than the Hamiltonian")

    history = []

    def objective(parameters):
        values = _validated_parameters(parameters, "objective parameters")
        prepared = ansatz(values)
        if not isinstance(prepared, Circuit):
            raise TypeError("ansatz must return a Circuit")
        if prepared.qubits != hamiltonian.qubits:
            raise ValueError("ansatz circuit qubits must match Hamiltonian qubits")
        energy = 0.0
        measured_index = 0
        for term in hamiltonian.terms:
            if not term.operators:
                energy += term.coefficient
                continue
            measurement = _pauli_measurement_circuit(prepared, term.operators)
            result = run(
                measurement,
                shots=shots,
                seed=None if seed is None else seed + measured_index,
            )
            expectation = _sampled_pauli_expectation(
                getattr(result, "counts", None), term.operators, hamiltonian.qubits
            )
            energy += term.coefficient * expectation
            measured_index += 1
        if not math.isfinite(energy):
            raise ArithmeticError("VQE objective produced a non-finite energy")
        history.append(float(energy))
        return float(energy)

    optimized = _validated_parameters(
        optimizer(objective, initial), "optimizer result"
    )
    final_energy = objective(optimized)
    return VQEResult(
        optimal_parameters=optimized,
        energy=final_energy,
        evaluations=len(history),
        energy_history=tuple(history),
        backend_name=backend_name,
        shots_per_term=shots,
    )
