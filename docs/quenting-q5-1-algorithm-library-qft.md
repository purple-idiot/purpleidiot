# Quenting Q5.1 — Versioned Algorithm Library and Quantum Fourier Transform

## Scope

Q5.1 starts the approved Q5 algorithm and hybrid-workflow phase with a versioned,
backend-neutral algorithm API and a reference Quantum Fourier Transform (QFT).
The initial implementation deliberately establishes a small correctness-tested
slice before adding Grover search, phase estimation, VQE, QAOA or hybrid
orchestration.

## Public API

- `ALGORITHM_LIBRARY_SCHEMA_VERSION`: current algorithm-library schema version (1).
- `quantum_fourier_transform(qubits, inverse=False, swaps=True)`: builds a
  `Circuit` using the existing Quenting gate vocabulary.
- `AlgorithmResourceEstimate`: immutable structural resource report.
- `estimate_algorithm_resources(circuit, algorithm="custom")`: reports qubits,
  gate count, two-qubit gate count, depth and sorted operation counts.

Qubit 0 is the least-significant bit, matching `Circuit` and
`StateVectorSimulator`. The QFT is decomposed into H, RZ and CX operations.
The optional final swaps implement bit reversal; omit them only when the
caller explicitly accepts bit-reversed output. Inverse QFT is the adjoint of
the forward circuit.

## Validation

The focused tests check the one-qubit Hadamard case, a known two-qubit QFT
basis-vector result, inverse round-trip on every two-qubit computational basis
state, optional swap omission, resource-report consistency and invalid inputs.

## Resource-report semantics

Counts and depth are derived from the circuit structure. They are not runtime,
shot, error-budget, hardware-resource, energy or physical-device estimates.
No backend, provider, platform or target is selected by this API.

## Boundaries and next work

This increment does not yet implement Grover, phase estimation, VQE, QAOA,
chemistry/optimization examples, hybrid orchestration, benchmark baselines or
runtime/shot/error-budget estimation. Those remain open Q5 work. The statevector
simulator remains subject to its existing small-system limits.
