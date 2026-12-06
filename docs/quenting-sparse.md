# Quenting Sparse State-Vector Simulator

## Purpose

The sparse simulator evolves a pure state as a mapping from computational-basis
integer indices to complex amplitudes. It avoids allocating a dense vector of
length 2**qubits when only a small subset of basis states has non-zero amplitude.

## API

    from idiot import quenting

    circuit = quenting.Circuit(26).x(25)
    simulator = quenting.SparseStateVectorSimulator(max_qubits=30)
    state = simulator.state(circuit)  # {basis_index: amplitude}
    result = simulator.run(circuit, shots=256, seed=7)

SparseSimulationResult.sparse_state is a sorted tuple of
(basis_index, amplitude) pairs. amplitude(index) returns zero for an index
outside the stored support. Measurement bitstrings use the dense simulator's
convention: qubit 0 is the least-significant bit.

## Supported behavior

- X, Y, Z, H, S, T, RX, RY and RZ gates.
- CX/CNOT, CZ and SWAP.
- Existing stochastic Pauli NoiseModel trajectory semantics.
- Seeded shot sampling and classical readout bit-flip error.
- Exact removal of amplitudes that evaluate to floating-point zero.

There is no amplitude threshold, truncation, renormalization-based pruning,
density-matrix channel support, mid-circuit measurement or GPU execution.
The sparse engine is a separate explicit API in this increment; automatic
backend selection and resource estimation are deferred until sparse resource
semantics are designed and tested.

## Complexity and limitations

Storage is proportional to the number of stored non-zero amplitudes, not
necessarily to the number of qubits. Gates such as H can double support, and
entangling circuits can make support exponential. Sparse dictionary overhead
can exceed dense-array storage for high-support states. The default qubit
limit is a defensive register bound, not a promise that every circuit at that
width is tractable.

This is exact floating-point state-vector simulation, not an approximation and
not a physical-device model. Benchmark comparisons are required before making
performance claims.
