# Q1.1 — Simulator correctness and invariant test design

Status: In progress — design/audit checkpoint
Date: 2026-12-06
Parent roadmap: [Quenting Product Roadmap](quenting-roadmap.md)
Progress register: [Quenting Development Progress Register](quenting-progress.md)

## Objective

Establish a stronger mathematical correctness baseline for the current small-system simulators before adding sparse, tensor-network, stabilizer or GPU backends.

## Initial scope

1. State-vector gate invariants and analytic reference outputs.
2. Density-matrix channel invariants.
3. Hamiltonian integration convergence and energy-drift diagnostics.
4. Pulse unitary reference cases and composition.
5. Cross-engine equivalence on deterministic small circuits.

## Proposed acceptance tests

| ID | Test | Acceptance |
|---|---|---|
| Q1.1-SV-01 | Norm preservation across supported unitary gates | Norm remains within documented floating-point tolerance |
| Q1.1-SV-02 | Gate inverse and identity identities | State agrees up to global phase where appropriate |
| Q1.1-SV-03 | Analytic Bell/GHZ probabilities and amplitudes | Match reference values and bit-order convention |
| Q1.1-SV-04 | Probability distribution | Finite, non-negative and sums to one |
| Q1.1-SV-05 | Seeded reproducibility | Identical inputs and seed produce identical counts |
| Q1.1-DM-01 | Density Hermiticity | Matrix equals its conjugate transpose within tolerance |
| Q1.1-DM-02 | Trace preservation | Trace remains one for supported trace-preserving channels |
| Q1.1-DM-03 | Pure-state equivalence | Ideal density matrix equals outer product of state vector |
| Q1.1-DM-04 | Positivity | Eigenvalues are non-negative within numerical tolerance; use a dependency-free small-matrix check or optional test extra |
| Q1.1-DM-05 | Kraus edge cases | Zero and full channel probabilities match analytic states |
| Q1.1-PH-01 | Hermitian Pauli Hamiltonian | Real expectation for normalized states |
| Q1.1-PH-02 | RK4 convergence | Error decreases as steps are refined on analytic one-qubit cases |
| Q1.1-PH-03 | Energy conservation | Drift decreases with smaller time steps for time-independent Hamiltonians |
| Q1.1-PL-01 | Analytic rectangular pulse | Matches exact two-level unitary |
| Q1.1-PL-02 | Sequential pulse composition | Matches multiplication of independently computed pulse unitaries |
| Q1.1-XE-01 | State-vector/density cross-check | Agreement on small ideal circuits |

## Implementation constraints

- Preserve Python 3.9 compatibility and dependency-free core.
- Do not add a numerical dependency solely for tests without documenting why.
- Avoid brittle exact comparisons for floating-point values; state tolerances explicitly.
- Separate deterministic mathematical checks from stochastic sampling tests.
- Do not silently change simulator semantics as part of test-only work.
- If a test reveals a defect, record a minimal reproducer and fix it in a separately reviewable change.

## Exit criteria

All accepted tests pass across supported Python versions; any discovered defects are fixed and regression-tested; test plan and API documentation describe the verified guarantees and remaining limits.
