# Q6.3 — Gate decomposition and connectivity-aware routing

## Purpose

Q6.3 extends Quenting's existing connectivity compiler with an explicit target-aware compilation API. It does not introduce a second routing subsystem or infer a vendor target.

## Public API

- `compile_circuit_for_target(circuit, target, initial_layout=None, restore_layout=True)`
- `TargetCompilationResult` contains the compiled physical-width circuit and a report.
- `TargetCompilationReport` records source/decomposed/compiled gate counts, inserted routing SWAPs, routed gate count, initial/final logical-to-physical layout, layout-restoration behavior, warnings and the declared equivalence scope.
- `Chip.compile` delegates to the same compiler. With no explicit profile it builds a compatibility profile from the chip's declared connectivity and the built-in circuit gate set; callers may pass a `TargetProfile` for explicit native-basis compilation.

## Basis translation

The compiler accepts only a caller-provided `TargetProfile`. It applies a small, documented set of unitary identities, including:

- X/Y/Z, S and T into RX/RY/RZ rotations where the selected basis permits
- H and axis-rotation conversion through explicit Euler/conjugation identities
- CX↔CZ using H conjugation
- SWAP into three CX operations when SWAP is not native

Every output operation must belong to the target's native gate set. If no supported decomposition exists, compilation fails with the source operation index and gate name. No automatic optimizer or basis is selected.

## Connectivity and placement

- Shortest paths are deterministic over the profile's declared undirected couplers.
- Non-adjacent two-qubit gates are routed with SWAP insertion.
- Directed CX constraints are enforced. When the reverse direction is declared, H conjugation is used only if H can be represented in the selected native basis; otherwise compilation fails.
- `initial_layout` maps each logical qubit to a unique in-range physical qubit.
- Layout is restored by default. With `restore_layout=False`, routing permutations remain in the output and the final logical-to-physical mapping is reported.

If no connectivity is declared, two-qubit placement is left unchanged and a warning states that it was not routed or validated.

## Equivalence and limitations

The decomposition identities preserve unitary behavior up to global phase. Small-system statevector tests compare compiled and reference circuits by fidelity. The compiler does not perform global gate optimization, scheduling, duration estimation, noise-aware rewriting, calibration inference, provider discovery or hardware execution. A successful compile is a software transformation against caller-declared constraints, not proof that a physical device exists or will execute the circuit.

## Acceptance

Q6.3 PR #229 CI run `47775782600` passed all ten jobs, including focused tests, the Python 3.9–3.13 core matrix, MPS optional extras, wheel/sdist audit and clean installation checks. Merge, post-merge CI and tracker deployment remain pending.
