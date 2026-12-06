# Quenting Stabilizer / Clifford Simulator

Status: Q2.3 implementation and acceptance tests in progress  
Compatibility: Python 3.9+; standard-library only; no optional numerical dependency

## Scope

The stabilizer simulator handles pure-state circuits composed only of Clifford gates. It is intended for large stabilizer circuits where dense statevectors are impractical. It is not a general quantum-circuit simulator.

Supported gates:

- Single-qubit Pauli X, Y, Z; Hadamard H; phase S
- Controlled-X (CX/CNOT), controlled-Z (CZ), SWAP

Non-Clifford T and arbitrary rotations, noise channels, and mid-circuit measurement are not supported in this increment. Unsupported gates fail explicitly.

## Tableau representation

A pure n-qubit stabilizer state is represented by n independent commuting stabilizer generators. Each generator is stored as:

`i^p X^x Z^z`

where `x` and `z` are n-bit integer masks and `p` is an integer modulo four. Qubit zero is the least-significant bit in the masks. The phase convention is checked for Hermiticity, and pairwise commutation is validated when a state is created.

Clifford gates update generator rows directly. No statevector or density matrix is constructed.

## Exact terminal measurement

For computational-basis measurement, an outcome bitstring `b` must satisfy every stabilizer generator that contains only Z operators. The simulator finds all products of generators whose X mask cancels to zero. Each resulting Z-only generator yields an affine binary constraint:

`z · b = p/2 (mod 2)`

The constraints are solved over GF(2). Their solution set is an affine subspace; every valid outcome has equal probability for a pure stabilizer state. Sampling selects a uniform random affine-space member using Python's seeded `random.Random`. This avoids dense expansion and scales with the tableau and binary linear algebra rather than `2**n` amplitudes.

The exact small-system distribution can be explicitly enumerated with `StabilizerState.measurement_distribution(max_qubits=...)`; it is guarded by a qubit limit for validation and debugging.

## Public API

```python
from idiot import quenting

simulator = quenting.StabilizerSimulator(max_qubits=256)
state = simulator.state(circuit)
result = simulator.run(circuit, shots=1024, seed=7)
```

`StabilizerRunResult` contains shot counts, observed probabilities, support size and seed. Bitstrings retain the Quenting convention: q0 is the rightmost character.

## Validation and limits

Acceptance tests compare exact Z-basis distributions with dense simulation on small Clifford circuits, including Bell/GHZ states, phase-sign changes, reversed-control CX, CZ and SWAP. A larger GHZ sampling case checks that the terminal sampler does not allocate a dense statevector.

This simulator is a mathematical stabilizer model. It does not model physical hardware, noise, leakage, non-Clifford resources or fault-tolerant execution.