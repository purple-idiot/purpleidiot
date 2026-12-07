# Quenting Q4.10 — Explicit Drive Crosstalk Model

## Scope

Q4.10 adds an optional, caller-supplied real-valued source-to-spectator amplitude transfer matrix to absolute-time pulse schedule simulation.

## Contract

- `PulseCrosstalkModel(coefficients)` accepts a finite, non-empty square matrix.
- Matrix row `i`, column `j` is the signed fraction of a drive aimed at source qubit `i` that is also applied to spectator qubit `j`.
- Diagonal entries must be zero; matrix dimension must equal the schedule qubit count.
- `PulseSimulator.run_schedule(..., crosstalk_model=model)` applies the explicit spectator drive contribution using the source pulse's phase and sampled amplitude at each segment.
- Omitting the model preserves the existing no-crosstalk behavior exactly.

## Physics boundary

This is a simple linear coherent drive-spillover model. It is not a measured device crosstalk matrix, does not infer coefficients, and does not model ZZ coupling, spectator frequency shifts, nonlinear response, leakage, readout crosstalk or control-line memory. Coefficients must be supplied by the caller and independently validated for any target platform. No physical accuracy is implied.
