# Q5.6 — MaxCut problem encoding and exact classical baseline

## Purpose

Q5.6 connects the generic QAOA builder to a reproducible weighted MaxCut problem. It adds a graph-to-Hamiltonian encoder and a transparent exhaustive classical reference for small graphs.

## Public API

```python
from idiot.quenting import (
    maxcut_hamiltonian,
    maxcut_value,
    solve_maxcut_bruteforce,
    quantum_approximate_optimization,
)

edges = ((0, 1), (1, 2, 2.0), (0, 2, 0.5))
cost = maxcut_hamiltonian(3, edges)
reference = solve_maxcut_bruteforce(3, edges)

# Feed the returned cost Hamiltonian into the Q5.5 QAOA builder.
# Select gamma/beta schedules and a simulator/backend explicitly.
```

## Mathematical convention

For an undirected edge `(u,v)` with positive weight `w`, the contribution is

`w (I - Z_u Z_v) / 2`.

The full cost Hamiltonian is the sum over edges. On computational basis state `|z>`, its eigenvalue equals the weighted cut value for assignment `z`. Assignment entry `q` corresponds to qubit `q`, with qubit 0 least-significant. The encoding therefore composes directly with Q5.5's diagonal-Z QAOA builder.

## Exact classical reference

`solve_maxcut_bruteforce` enumerates all `2**vertices` assignments, returns the optimal assignment, basis index, cut value and number of evaluated assignments. Ties resolve deterministically to the smallest integer basis index. The reference is limited to 20 vertices and is intentionally an educational correctness baseline, not a scalable solver.

## Validation

- Edge input accepts `(u,v)` or `(u,v,weight)`; omitted weight defaults to one.
- Endpoints must be distinct valid integer vertex indices.
- Weights must be finite and strictly positive.
- Duplicate undirected edges, self-loops, empty edge lists and malformed assignments are rejected.
- The encoder returns a fresh Hamiltonian and does not mutate caller-owned edge data.
- Tests compare Hamiltonian energy with direct cut values for every computational basis state of a weighted three-vertex graph, verify exact baseline results and check invalid inputs.

## Boundaries

This increment does not implement a graph parser, arbitrary problem compiler, approximate classical optimizer, parameter optimizer, QAOA execution loop, provider adapter or performance benchmark. Exhaustive enumeration is exponential; no speedup or quantum-advantage claim is made. Full Python 3.9–3.13/MPS CI, packaging checks and tracker deployment remain required before Q5.6 is verified.
