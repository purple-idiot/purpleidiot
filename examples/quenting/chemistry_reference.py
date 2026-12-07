"""Small, synthetic two-orbital electronic-structure reference workflow.

The coefficients below define a pedagogical Pauli Hamiltonian. They are not
derived from a molecular geometry, basis set, integral package or experiment.
"""
import math

from idiot.quenting import (
    Circuit,
    Hamiltonian,
    StateVectorBackend,
    StateVectorSimulator,
    variational_quantum_eigensolver,
)


def build_two_orbital_model():
    """Return the documented synthetic two-qubit electronic-structure model."""
    model = Hamiltonian(2)
    model.add_term(-0.5, ())
    model.add_term(0.25, {0: "Z"})
    model.add_term(0.25, {1: "Z"})
    model.add_term(0.5, {0: "Z", 1: "Z"})
    model.add_term(0.2, {0: "X", 1: "X"})
    return model


def hartree_fock_reference():
    """Prepare |01>, the one-excitation reference determinant in this mapping."""
    return Circuit(2).x(0)


def build_singlet_ansatz(theta):
    """Prepare cos(theta/2)|01> + sin(theta/2)|10>.

    The circuit preserves the one-excitation subspace for every finite real
    theta. Qubit 0 is the least-significant bit.
    """
    if (isinstance(theta, bool) or not isinstance(theta, (int, float))
            or not math.isfinite(theta)):
        raise ValueError("theta must be a finite real number")
    return Circuit(2).x(0).ry(1, float(theta)).cx(1, 0)


def exact_reference():
    """Return exact small-system reference energies and statevector data."""
    model = build_two_orbital_model()
    simulator = StateVectorSimulator(max_qubits=2)
    hf_state = simulator.statevector(hartree_fock_reference())
    reference_theta = -math.pi / 2.0
    optimized_state = simulator.statevector(build_singlet_ansatz(reference_theta))
    return {
        "model": model,
        "hartree_fock_energy": model.energy(hf_state),
        "reference_theta": reference_theta,
        "reference_energy": model.energy(optimized_state),
        "reference_state": optimized_state,
    }


def run_sampled_vqe(shots=2048, seed=17, grid_size=41):
    """Run VQE with explicit sampled backend and a caller-visible grid optimizer."""
    if isinstance(shots, bool) or not isinstance(shots, int) or shots < 1:
        raise ValueError("shots must be a positive integer")
    if isinstance(seed, bool) or not isinstance(seed, int) or seed < 0:
        raise ValueError("seed must be a non-negative integer")
    if (isinstance(grid_size, bool) or not isinstance(grid_size, int)
            or grid_size < 3):
        raise ValueError("grid_size must be an integer of at least 3")

    def ansatz(parameters):
        if len(parameters) != 1:
            raise ValueError("the reference ansatz requires exactly one parameter")
        return build_singlet_ansatz(parameters[0])

    def grid_optimizer(objective, initial_parameters):
        if len(initial_parameters) != 1:
            raise ValueError("the reference grid optimizer expects one parameter")
        candidates = tuple(
            -math.pi + (2.0 * math.pi * index / (grid_size - 1))
            for index in range(grid_size)
        )
        best = min(candidates, key=lambda value: objective((value,)))
        return (best,)

    backend = StateVectorBackend(StateVectorSimulator(max_qubits=2))
    return variational_quantum_eigensolver(
        ansatz=ansatz,
        hamiltonian=build_two_orbital_model(),
        initial_parameters=(0.0,),
        optimizer=grid_optimizer,
        backend=backend,
        shots=shots,
        seed=seed,
    )


if __name__ == "__main__":
    reference = exact_reference()
    print("Synthetic two-orbital fixture")
    print("Hartree-Fock energy:", reference["hartree_fock_energy"])
    print("Exact ansatz reference energy:", reference["reference_energy"])
    result = run_sampled_vqe()
    print("Sampled VQE energy:", result.energy)
    print("Optimizer parameters:", result.optimal_parameters)
    print("Backend:", result.backend_name, "shots per term:", result.shots_per_term)
