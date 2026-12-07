# Q5.4 — Variational Quantum Eigensolver (VQE)

## Scope

Q5.4 adds a small provider-neutral VQE workflow to Quenting. It combines the existing Pauli-sum Hamiltonian, Circuit, and SimulationBackend contracts without choosing a quantum provider or classical optimizer.

The implementation is a reference sampled-measurement workflow. It does not claim chemistry-grade molecular integrals, quantum advantage, convergence guarantees, physical-device accuracy, or hardware execution.

## Public API

    from idiot.quenting import (
        Circuit, Hamiltonian, StateVectorBackend,
        variational_quantum_eigensolver,
    )

    hamiltonian = Hamiltonian(1).add_term(1.0, {0: "Z"})

    def ansatz(parameters):
        return Circuit(1).ry(0, parameters[0])

    def simple_grid_optimizer(objective, initial_parameters):
        candidates = ((-3.141592653589793,), (-1.5707963267948966,),
                      (0.0,), (1.5707963267948966,), (3.141592653589793,))
        return min(candidates, key=objective)

    backend = StateVectorBackend()  # caller explicitly chooses this backend
    result = variational_quantum_eigensolver(
        ansatz=ansatz,
        hamiltonian=hamiltonian,
        initial_parameters=(0.1,),
        optimizer=simple_grid_optimizer,
        backend=backend,
        shots=1024,
        seed=17,
    )
    print(result.energy, result.optimal_parameters)

The optimizer contract is a callable receiving (objective, initial_parameters) and returning the optimized finite parameter sequence. This keeps optimizer selection and policy with the caller; SciPy or another optimizer can be wrapped without becoming a core dependency.

The backend must explicitly expose capabilities.name, capabilities.max_qubits, and run(circuit, shots=..., seed=...). The standard Quenting SimulationBackend implementations satisfy this contract. The caller owns backend construction and selection.

## Measurement semantics

- The ansatz builder returns a fresh Circuit for the supplied parameter tuple. Its qubit count must equal the Hamiltonian qubit count.
- Each non-identity Pauli term is measured in an independent circuit. X terms receive an H basis rotation; Y terms receive RX(+π/2); Z terms need no rotation.
- The expectation is the sampled even-minus-odd parity of the measured term's qubits. Bitstring positions follow Quenting's existing convention: qubit 0 is the least-significant bit and therefore the rightmost character.
- Identity terms are added exactly without a backend call.
- shots is the sample count per non-identity Pauli term, not a total shot budget. seed is explicitly supplied and deterministically offset per measured term.
- No commuting-term grouping, readout mitigation, noise extrapolation, adaptive shot allocation or statevector-only shortcut is included.

## Result

VQEResult reports optimal_parameters, the final sampled energy, objective evaluations, energy_history, the selected backend_name, and shots_per_term. The history is an execution record, not a convergence certificate.

## Limitations

- The initial ansatz must be supplied by the caller; no ansatz family is imposed.
- The optimizer is supplied by the caller; no default optimizer or convergence guarantee is provided.
- The backend is supplied by the caller; no provider is discovered or selected automatically.
- Pauli terms are measured separately, so shot cost grows with the number of non-identity terms.
- Results are sample estimates and depend on shot count, seed, backend noise and readout behavior.
- Built-in statevector simulation is a small-system reference simulator, not a QPU.
- The current Hamiltonian supports real-coefficient Pauli sums. Complex coefficients are rejected by its existing API.
- No chemistry basis sets, molecular integral generation, fermion-to-qubit mapping, QAOA, or physical validation are added in this increment.

## Acceptance

See the Q5.4 section in the Quenting test plan. Focused tests and the complete Python 3.9–3.13 CI matrix, including MPS optional-extra jobs and packaging audits, are required before merge.
