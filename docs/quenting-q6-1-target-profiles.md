# Q6.1 — Target profiles and native-gate compatibility

## Purpose

Q6.1 introduces a provider-neutral, caller-selected description of a compilation target. It validates a Quenting circuit against declared qubit capacity, native gate names, physical couplers and optional directed CX orientations. It does not compile, rewrite, route, schedule or submit a circuit.

## API

- `TargetProfile`: immutable schema-versioned target declaration.
- `TargetCompatibilityIssue`: operation-indexed diagnostic with stable issue code.
- `TargetCompatibilityReport`: deterministic compatibility result and JSON-compatible export.
- `validate_circuit_for_target(circuit, target)`: pure validation function; inputs are not mutated.

A target must explicitly declare its native gates and qubit count. Two-qubit gates require a declared undirected coupler. If directed connectivity is supplied, CX must match the declared control-to-target orientation. CZ and SWAP currently use undirected coupler membership.

## Boundaries

- No vendor presets, default target, target discovery or backend connection.
- No gate decomposition, SWAP insertion, routing, scheduling or cost optimization (later Q6 milestones).
- The report checks declared constraints only; it does not prove that a device exists or is calibrated.
- Gate names are limited to operations currently represented by Quenting's `Circuit`.
