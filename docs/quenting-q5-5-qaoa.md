# Q5.5 — Quantum Approximate Optimization Algorithm (QAOA)

## Purpose

Q5.5 adds a provider-neutral QAOA circuit builder to Quenting's algorithm library. It implements the standard alternating cost/mixer ansatz for caller-supplied diagonal Pauli-Z cost Hamiltonians.

## Public API

```python
from math import pi
from idiot.quenting import Hamiltonian, quantum_approximate_optimization

# MaxCut cost for one edge: C = (I - Z0 Z1) / 2.
cost = Hamiltonian(2)
cost.add_term(0.5, ())
cost.add_term(-0.5, ((0, "Z"), (1, "Z")))

circuit = quantum_approximate_optimization(
    cost,
    gammas=(pi / 2,),
    betas=(pi / 8,),
)
```

- The initial state is the uniform superposition `|+>**n`.
- For each layer, every non-identity cost term `c·Z...` is evolved with `exp(-i·gamma·c·Z...)`. A CNOT parity ladder maps the Pauli product to one pivot qubit, an `RZ(2·gamma·c)` applies the rotation, and the parity ladder is undone.
- The standard X mixer `exp(-i·beta·sum(Xq))` is implemented as `RX(2·beta)` on every qubit.
- Identity terms are omitted because they contribute only a global phase.
- The returned object is a normal Quenting `Circuit` and can be passed to the caller's selected backend and structural resource estimator.

## Explicit boundaries

- Cost Hamiltonians must contain at least one non-identity term and may contain only I/Z operators. General non-diagonal cost operators are rejected.
- The caller supplies equal-length, non-empty finite `gammas` and `betas`; these are not optimized automatically.
- No classical optimizer, problem encoder, backend, QPU provider, shot count, runtime estimate or hardware target is selected.
- The initial implementation does not include warm starts, custom mixers, constraints/penalty generation, graph-to-Hamiltonian conversion, commuting-group measurement, noise mitigation or adaptive shot allocation.
- A structural resource report counts gates/depth only. It is not a runtime, accuracy, quantum-advantage or physical-device claim.

## Acceptance tests

- Two-qubit single-edge MaxCut reaches the exact optimal cut subspace at the documented one-layer reference angles.
- Identity terms do not change the generated circuit.
- Multi-layer and multi-qubit Z-string costs produce valid circuits and structural reports.
- The input Hamiltonian is not mutated.
- Empty/mismatched/non-finite parameters, non-diagonal Hamiltonians and identity-only/empty costs fail closed.
- Full supported Python 3.9–3.13 CI, MPS optional-extra matrix, wheel/sdist packaging audit and tracker deployment are required before Q5.5 is marked verified.
