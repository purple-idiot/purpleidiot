# Quenting Tensor-Network / MPS Simulator — Design Note

Status: Q2.2 verified; Q2.2a–Q2.2e merged and verified in PRs #173–#177  
Scope: Matrix Product State (MPS) simulation for circuits whose entanglement remains manageable  
Compatibility: Python 3.9+, dependency-free Quenting core; optional numerical extra for decomposition

## Goal

Add an explicitly selected MPS simulator that can represent some multi-qubit states with far fewer parameters than a dense state vector. MPS is not a universal cure for exponential complexity: required bond dimension can grow exponentially with entanglement, and two-qubit gates can increase it.

## Public API

```python
from idiot import quenting

simulator = quenting.MPSSimulator(
    max_qubits=64,
    max_bond_dimension=64,
    truncation_tolerance=1e-10,
)
state = simulator.state(circuit)
result = simulator.run(circuit, shots=1024, seed=7)
```

The default `truncation_tolerance=0.0` is exact/no-truncation. A positive tolerance explicitly enables approximation. The simulator is explicitly selected; there is no automatic backend switching. `MPSState.to_statevector()` is an explicit dense conversion guarded by a qubit limit.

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
- Q2.2e: optional-extra CI, benchmarks and developer documentation completed in PR #177 (merge commit `32934367d505eeb490c21911e5f10ac109a1ffab`); CI run `47638625664` passed Python 3.9–3.13.

## Non-goals and claims

MPS is efficient only when the state admits a manageable bond dimension under the selected ordering. A low bond dimension is not guaranteed for arbitrary circuits. Any speed or memory advantage must be demonstrated by reproducible benchmarks and reported with environment metadata. MPS simulation is a mathematical approximation when truncation discards singular-value weight; it is not a physical-device simulator or evidence of quantum advantage.


## Q2.2a — Frozen tensor and contraction conventions

This section fixes the mathematical conventions that the implementation and tests must follow. It is a design contract, not an implementation or verification claim.

### Chain ordering and amplitude mapping

- The MPS chain is ordered site 0, site 1, ..., site n-1, matching public qubit indices. Site 0 is therefore the least-significant qubit.
- Each site tensor has shape (left_bond, physical, right_bond); the physical index is 0 or 1.
- For computational basis index x, the physical index at site q is (x >> q) & 1.
- The amplitude is the scalar contraction A[0][0,b0,:] A[1][:,b1,:] ... A[n-1][:,b(n-1),0]. Boundary bond dimensions are one.
- The public bitstring remains the existing Quenting convention: qubit 0 is the rightmost character. No reversal is permitted at API boundaries.

### One-site and two-site gate application

- A one-qubit matrix is indexed U[out_bit, in_bit]; update the selected site's physical leg by A'[l,out,r] = sum_in U[out,in] * A[l,in,r].
- For adjacent sites q,q+1, contract their shared bond to Theta[l,bq,bq1,r].
- Apply a two-qubit operator in site order: U[out_q,out_q1,in_q,in_q1]. The first physical leg always corresponds to the lower-numbered site, irrespective of which qubit is control.
- CX direction is encoded in the operator matrix, not by swapping site order. For control on site q+1 and target on q, use the corresponding reversed-control matrix while preserving tensor-site order.
- Reshape the updated two-site block as (left_bond * 2, 2 * right_bond) before SVD. With no truncation, retain the full numerical rank; distribute singular values consistently between the two resulting site tensors and record the chosen gauge convention in code.
- Q2.2b must first prove exact/no-truncation evolution. Truncation policy is introduced only in Q2.2c.

### Analytic acceptance vectors

The implementation tests must compare reconstructed amplitudes (not just probabilities) against these references, up to a single global phase only where the test explicitly allows it:

| Circuit | Nonzero basis amplitudes | Expected maximum bond dimension |
|---|---|---:|
| |000> | x=0: 1 | 1 |
| X(0)|000> | x=1: 1 | 1 |
| H(0)|00> | x=0: 1/sqrt(2), x=1: 1/sqrt(2) | 1 |
| H(0); CX(0,1)|00> | x=0: 1/sqrt(2), x=3: 1/sqrt(2) | 2 |
| H(0); CX(0,1); CX(1,2)|000> | x=0: 1/sqrt(2), x=7: 1/sqrt(2) | 2 |
| H(0); CX(1,0)|00> | x=0: 1/sqrt(2), x=3: 1/sqrt(2) | 2 |

Additional property tests: random normalized small dense states converted to MPS and reconstructed; one-site identity/inverse; adjacent CX twice equals identity; CZ symmetry; SWAP twice equals identity; and exact preservation of basis ordering across every supported gate. The Bell/GHZ references deliberately exercise entanglement across chain cuts; product and single-site cases catch accidental bit reversal.

### Q2.2a exit criteria

- These conventions are reflected in implementation docstrings and test names.
- The analytic vectors above are encoded as executable tests when the MPS state representation lands in Q2.2b; tests must fail on reversed site/bit ordering.
- No SVD/truncation implementation is claimed by this design checkpoint.

## Q2.2b — Exact tensor evolution implementation

- Added `MPSSimulator` and `MPSState` in `src/idiot/quenting/mps.py`.
- NumPy is loaded lazily and is available through the optional `mps` extra (`pip install purple-idiot[mps]`); importing Quenting does not import NumPy.
- Product-state initialization, all supported one-qubit gates, and adjacent CX/CZ/SWAP use rank-3 site tensors and SVD-based two-site splitting.
- Evolution is exact/no-truncation: an explicit maximum bond dimension raises an error if exceeded; it never silently drops singular values.
- `MPSState.amplitude()` and `norm_squared()` contract the network without dense expansion. `to_statevector()` is an explicit, qubit-limited conversion for small-system validation.
- Non-adjacent gates, truncation, terminal sampling, noise and GPU execution are not implemented in Q2.2b.
- Q2.2b exact evolution, analytic tests and five-version CI are verified in PR #174 (merge commit `0a95df4099808ec2e6f7b7da30a77ccf4f765aaf`).

## Q2.2c — Controlled truncation and diagnostics

Q2.2c adds an explicit approximation mode to `MPSSimulator`:

- `truncation_tolerance=0.0` remains exact/no-truncation by default.
- A positive tolerance opts into truncation. It is the maximum relative discarded squared Schmidt weight allowed at each two-site SVD split, in the range `(0, 1)`.
- `max_bond_dimension` optionally caps the retained rank. If the cap cannot meet the requested tolerance, simulation raises rather than silently exceeding the error budget.
- Before a truncating split, the simulator canonicalizes the external left and right environments so the local singular values describe the state across that bond.
- Retained singular values are renormalized after truncation. `MPSState.diagnostics` exposes `truncation_count`, per-split `discarded_weights`, their cumulative sum, observed `max_bond_dimension`, configured `truncation_tolerance`, and `approximate`.
- Each discarded weight is a local relative squared-weight measurement. The cumulative sum is a useful indicator, **not** a rigorous global fidelity/error bound.
- Truncated output remains normalized but is approximate. Callers must inspect diagnostics; no exactness claim is made.

Acceptance tests exercise Bell-state truncation, reported 0.5 discarded weight, normalized output, a tolerance violation that must raise, canonicalization with nontrivial external environments, and preservation of exact behavior at zero tolerance.

## Q2.2d — Non-adjacent routing and terminal sampling

- Non-adjacent CX/CZ/SWAP operations are routed with temporary adjacent SWAP gates; the routing swaps are reversed after the requested gate so public logical-qubit ordering is restored.
- Routing swaps are part of MPS evolution and obey the same explicit truncation policy; any truncations they cause appear in the result diagnostics.
- `MPSSimulator.run(circuit, shots, seed)` performs sequential conditional terminal sampling using suffix norm contractions and a seeded NumPy generator.
- Sampling does not call `to_statevector()` or allocate a dense `2**n` statevector. Counts and observed frequencies use the existing Quenting bitstring convention (q0 is the rightmost character).
- `MPSRunResult` reports counts, observed probabilities, seed and the MPS truncation diagnostics.
- `MPSState.tensor_elements` and `tensor_payload_bytes` expose stored complex tensor size for diagnostics and reproducible benchmarks.
- Tests cover remote/reversed-control CX, non-adjacent SWAP, logical-order restoration, Bell sampling reproducibility and a 10-qubit remote-entanglement sampling case.
- Q2.2d verified in PR #176 (merge commit `09522fc2f755327425728926c54521776234231b`); CI run `47638232889` passed core and MPS optional-extra jobs for Python 3.9–3.13.

## Q2.2e — Benchmark and developer documentation

- The benchmark harness accepts `--include-mps` and the optional MPS extra; the default dependency-free benchmark path is unchanged.
- MPS benchmark rows report final tensor element count/payload bytes, observed maximum bond dimension, approximation status, truncation count, per-split discarded weights, cumulative indicator and configured tolerance.
- `tracemalloc` does not include NumPy native allocations or process RSS; tensor payload is reported separately and must not be presented as total process memory.
- Compare MPS and dense timings only for matching circuits, shots, seeds, environment and configuration. Non-adjacent routing adds SWAP work; truncation changes the algorithm and must be reported.
- Benchmark results are observational; no timing threshold or speedup claim is made.