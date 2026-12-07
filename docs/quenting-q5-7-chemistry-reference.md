# Q5.7 — Quantum chemistry reference example

## Purpose

Q5.7 adds a small, reproducible electronic-structure teaching fixture that exercises Quenting's existing Hamiltonian, circuit, statevector simulator and VQE interfaces. It does not add a new chemistry engine.

## Example

Run from the repository root:

```bash
python examples/quenting/chemistry_reference.py
```

The example exposes:

- `build_two_orbital_model()`: a two-qubit Pauli Hamiltonian with fully explicit coefficients
- `hartree_fock_reference()`: prepares `|01>` in Quenting's least-significant-qubit convention
- `build_singlet_ansatz(theta)`: prepares `cos(theta/2)|01> + sin(theta/2)|10>` and stays in the one-excitation subspace
- `exact_reference()`: checks the Hartree–Fock energy and a known exact ansatz eigenstate using the statevector simulator
- `run_sampled_vqe(shots, seed, grid_size)`: demonstrates VQE with an explicit grid optimizer and explicit statevector backend

## Synthetic model and exact checks

The pedagogical Hamiltonian is

```
H = -0.5 I + 0.25 Z0 + 0.25 Z1 + 0.5 Z0 Z1 + 0.2 X0 X1
```

All coefficients are synthetic model units. They are chosen to make the small reference workflow transparent and exactly testable. They are **not** sourced from an H₂ geometry, a basis set, electronic integrals, a published molecular calculation or a measured experiment. Do not interpret the reported values as molecular energies or chemical accuracy.

The Hartree–Fock reference circuit prepares `|01>` and has model energy `-1.0`. At `theta = -pi/2`, the ansatz prepares `(|01> - |10>)/sqrt(2)`, an exact eigenstate of this fixture with energy `-1.2`. Tests check the eigen-equation directly rather than relying only on a variational minimum.

## VQE controls

The sampled VQE demonstration explicitly supplies:

- the ansatz and initial parameter
- a deterministic grid-search optimizer and its grid resolution
- `StateVectorBackend` and its simulator limit
- shots per non-identity Pauli term
- a reproducibility seed

The VQE measurement implementation measures non-identity Pauli terms independently. The finite-shot result can vary with shot count and seed; it is not required to equal the exact statevector reference. No optimizer, backend, provider or physical QPU is selected implicitly.

## Scope boundaries

This example is a software acceptance fixture, not a full molecular quantum-chemistry pipeline. Molecular geometry parsing, basis-set evaluation, one-/two-electron integral generation, fermion-to-qubit mappings, active-space selection, real molecular datasets, chemical-accuracy claims and external chemistry packages are out of scope. Those require separate data contracts, provenance and authoritative reference cases.
