"""Provider-neutral Quantum Approximate Optimization Algorithm builder.

The first reference increment supports real diagonal Pauli-Z cost Hamiltonians.
Identity terms contribute only a global phase and are omitted from the circuit.
"""
import math

from .circuit import Circuit
from .physics import Hamiltonian


def _finite_sequence(values, name):
    if isinstance(values, (str, bytes)):
        raise TypeError("{} must be a non-empty sequence of finite real numbers".format(name))
    try:
        result = tuple(values)
    except TypeError:
        raise TypeError("{} must be a non-empty sequence of finite real numbers".format(name))
    if not result:
        raise ValueError("{} must not be empty".format(name))
    normalized = []
    for value in result:
        if (isinstance(value, bool) or not isinstance(value, (int, float))
                or not math.isfinite(value)):
            raise ValueError("{} must contain only finite real numbers".format(name))
        normalized.append(float(value))
    return tuple(normalized)


def quantum_approximate_optimization(cost_hamiltonian, gammas, betas):
    """Build a standard QAOA p-layer circuit for a diagonal Pauli-Z cost.

    Args:
        cost_hamiltonian: Quenting Hamiltonian containing only I/Z operators.
        gammas: One finite cost-evolution angle per layer.
        betas: One finite X-mixer angle per layer.

    Returns:
        A backend-neutral Circuit. The initial state is |+>**n. Each cost
        term exp(-i*gamma*c*Z...Z) is synthesized with a CNOT parity ladder
        and RZ(2*gamma*c); each mixer term exp(-i*beta*X) is RX(2*beta).

    The caller controls parameters and backend execution. Identity terms are
    global phases and are omitted. No optimizer, provider, runtime, or physical
    error budget is selected or inferred.
    """
    if not isinstance(cost_hamiltonian, Hamiltonian):
        raise TypeError("cost_hamiltonian must be a Hamiltonian")
    gamma_values = _finite_sequence(gammas, "gammas")
    beta_values = _finite_sequence(betas, "betas")
    if len(gamma_values) != len(beta_values):
        raise ValueError("gammas and betas must contain the same number of layers")
    if not cost_hamiltonian.terms:
        raise ValueError("cost_hamiltonian must contain at least one term")

    non_identity = []
    for term in cost_hamiltonian.terms:
        if any(axis != "Z" for _qubit, axis in term.operators):
            raise ValueError("QAOA cost Hamiltonian must be diagonal in the Z basis")
        if term.operators:
            non_identity.append(term)
    if not non_identity:
        raise ValueError("cost_hamiltonian must contain a non-identity Z term")

    circuit = Circuit(cost_hamiltonian.qubits)
    for qubit in range(cost_hamiltonian.qubits):
        circuit.h(qubit)

    for gamma, beta in zip(gamma_values, beta_values):
        for term in non_identity:
            qubits = tuple(qubit for qubit, _axis in term.operators)
            pivot = qubits[-1]
            for control in qubits[:-1]:
                circuit.cx(control, pivot)
            circuit.rz(pivot, 2.0 * gamma * term.coefficient)
            for control in reversed(qubits[:-1]):
                circuit.cx(control, pivot)
        for qubit in range(cost_hamiltonian.qubits):
            circuit.rx(qubit, 2.0 * beta)

    return circuit
