# Quenting Q5.2 — Grover Search

## Scope

Q5.2 adds a backend-neutral Grover amplitude-amplification circuit builder to
the versioned algorithm library. Callers supply the computational-basis indices
that satisfy their search predicate; Quenting does not invent an application
oracle or choose a backend.

## Public API

- `grover_search(qubits, marked_states, iterations=None)` returns a `Circuit`.
- Qubit 0 is the least-significant bit, matching `Circuit` and
  `StateVectorSimulator`.
- `marked_states` is a non-empty iterable of unique integer basis indices.
- When `iterations` is omitted, the builder chooses the conventional
  near-optimal iteration count from the number of marked states and search
  space size. Callers may supply an explicit non-negative count.
- The returned circuit can be passed to the existing structural resource
  estimator.

## Oracle construction

The phase oracle is synthesized from the caller's Boolean marking function
using a Walsh parity expansion. Each non-zero parity term is implemented with
CX parity computation, an RZ rotation and uncomputation. The empty parity term
is a global phase and is omitted. The diffusion reflection is built from
Hadamards, X gates and the same phase-oracle construction for the all-zero
basis state.

The decomposition is exact up to global phase, using the existing H, X, RZ
and CX gate vocabulary. The reference builder is limited to ten qubits because
the Walsh representation and circuit construction are exponential in qubit
count.

## Validation

Tests cover a two-qubit single marked state, multiple marked states, explicit
zero iterations, the all-states-marked edge case, structural resource reports,
and fail-closed validation for invalid sizes, indices, duplicates and
iteration values.

## Boundaries

This increment does not evaluate arbitrary application predicates, perform
classical data loading, execute a hardware oracle, estimate physical runtime,
or select a simulator/provider. The ten-qubit construction limit is an
algorithm-builder guard, not a claim about the simulator's general capacity.
