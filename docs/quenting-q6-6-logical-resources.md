# Q6.6 — Logical-qubit and fault-tolerant resource estimation

## Purpose

Q6.6 adds a transparent, provider-neutral resource estimator for logical-qubit workloads. The first supported model family is the caller-calibrated rotated surface-code scaling model. This increment does not claim a universal threshold, decoder accuracy or hardware-ready resource count.

## Public API

`estimate_logical_resources(logical_qubits, physical_error_rate, target_block_error_rate, *, code_family, threshold_error_rate, logical_error_prefactor, area_coefficient, linear_coefficient=0.0, constant_overhead=0.0, min_distance=3, max_distance=101, model_provenance)`

Returns `LogicalResourceEstimate`, including the selected odd code distance, per-logical and block logical-error estimates, per-logical and total physical-qubit overhead, target-met flag, provenance and assumptions.

## Explicit model

For odd code distance (d), physical error rate (p), caller-supplied threshold (p_{th}), and prefactor (A):

`p_L(d) = A * (p / p_th) ** ((d + 1) / 2)`

For (L) logical patches, independent failure is assumed:

`p_block = 1 - (1 - p_L) ** L`

Physical qubits per logical patch are calculated from caller-supplied coefficients:

`ceil(area_coefficient*d^2 + linear_coefficient*d + constant_overhead)`

The estimator searches odd distances in ascending order and returns the smallest distance meeting the block target. If no distance through max_distance meets the target, it returns the max-distance estimate with `target_met=False`; it does not silently claim success.

## Validation and boundaries

- The caller must provide code family, physical error, target block error, threshold, logical-error prefactor, area coefficient and provenance.
- Only `rotated_surface_code` is accepted in this initial increment.
- Physical error must be below the caller-supplied threshold.
- Independent logical-patch failures are assumed; correlated failures are not modeled.
- The scaling equation and overhead coefficients are illustrative caller-calibrated assumptions, not measured performance or a universal surface-code law.
- No decoder simulation, syndrome extraction circuit, leakage, crosstalk, measurement error, spacetime-volume estimate, factory overhead or hardware execution is included.
