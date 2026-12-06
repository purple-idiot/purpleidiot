# Quenting Tensor-Network / MPS Simulator — Design Note

Status: Q2.2 design in progress  
Scope: Matrix Product State (MPS) simulation for circuits whose entanglement remains manageable  
Compatibility: Python 3.9+, dependency-free Quenting core; optional numerical extra for decomposition

## Goal

Add an explicitly selected MPS simulator that can represent some multi-qubit states with far fewer parameters than a dense state vector. MPS is not a universal cure for exponential complexity: required bond dimension can grow exponentially with entanglement, and two-qubit gates can increase it.

## Proposed public API

```python
from idiot import quenting

simulator = quenting.MPSSimulator(
    max_bond_dimension=64,
    truncation_tolerance=1e-10,
)
result = simulator.run(circuit, shots=1024, seed=7)
```

The exact constructor and result names are provisional until implementation tests and API review. The simulator must be explicit; no automatic backend switching.

## Representation and conventions

- Store a chain of rank-3 site tensors with physical dimension 2 and left/right bond dimensions.
- Qubit 0 is the least-significant bit in the public circuit and bitstring convention. Internally document and test the tensor-chain ordering conversion.
- Initialize the product state |0...0> as bond-dimension-one tensors.
- Apply one-qubit gates locally.
- Apply CX/CZ/SWAP by contracting the adjacent tensors; non-adjacent two-qubit operations require explicit SWAP routing or a clearly documented contraction path.
- Canonicalize around the active bond before truncation and keep normalization diagnostics.

## Truncation and numerical integrity

- Require explicit maximum bond dimension and/or singular-value cutoff; defaults must be conservative and documented.
- Record discarded weight per truncation, maximum observed bond dimension, truncation count, and cumulative error indicator.
- Never silently describe a truncated result as exact.
- Expose whether truncation occurred and the configured cutoff in every result.
- Validate finite tensors, normalization, and probability conservation after operations.
- Avoid silently renormalizing away large numerical drift; expose pre/post normalization diagnostics.
- Use a well-tested SVD implementation through an optional extra. Import the numerical dependency lazily so importing Quenting remains dependency-free.

## Initial supported scope

- Single-qubit X/Y/Z/H/S/T/RX/RY/RZ gates.
- Adjacent CX and CZ; SWAP support with explicit bond-growth reporting.
- Terminal computational-basis measurement with seeded sampling.
- Exact evolution when no singular values are discarded; approximate evolution only when the configured truncation policy discards weight.
- No density-matrix channels, mid-circuit measurement, GPU acceleration, pulse evolution or physical-device claims in Q2.2.

## Acceptance tests

1. Product-state and one-qubit gate results agree with dense simulation.
2. Bell and GHZ states agree with dense simulation and report expected bond growth.
3. Adjacent two-qubit gates preserve amplitudes/fidelity on small circuits.
4. Non-adjacent gate handling is deterministic and preserves semantics.
5. Zero truncation cutoff / sufficiently large bond dimension reproduces dense results within numerical tolerance.
6. Forced truncation reports discarded weight, truncation count and approximation status.
7. Bond-dimension limits fail clearly or truncate only according to the explicit policy.
8. Seeded terminal sampling is reproducible and probabilities sum to one.
9. Qubit ordering matches the existing least-significant-bit convention.
10. Importing `idiot.quenting` without the optional numerical extra succeeds; requesting MPS without the extra raises a clear install hint.
11. CI covers Python 3.9–3.13; optional-extra tests run in a dedicated matrix job.

## Implementation sequence

- Q2.2a: settle tensor ordering, gate contraction and result schema with analytic tests.
- Q2.2b: implement one- and adjacent two-qubit gate evolution with no truncation.
- Q2.2c: add SVD truncation policy and diagnostics.
- Q2.2d: add non-adjacent routing and terminal sampling.
- Q2.2e: add optional-extra CI, benchmarks and developer documentation.

## Non-goals and claims

MPS is efficient only when the state admits a manageable bond dimension under the selected ordering. A low bond dimension is not guaranteed for arbitrary circuits. Any speed or memory advantage must be demonstrated by reproducible benchmarks and reported with environment metadata. MPS simulation is a mathematical approximation when truncation discards singular-value weight; it is not a physical-device simulator or evidence of quantum advantage.
