# Q6.5 — Noise-aware compilation model comparison

## Purpose

Q6.5 introduces a provider-neutral, explicit-data comparison of a source circuit and a candidate compiled circuit. It consumes caller-supplied per-gate error probabilities, optional uncertainty values, optional costs and provenance. It does not infer a device model or rewrite a circuit.

## Public API

`compare_compilation_noise(source_circuit, candidate_circuit, gate_error_rates, gate_error_uncertainties=None, gate_costs=None, provenance="caller-supplied model")`

Returns `NoiseAwareCompilationReport` and immutable `GateNoiseEstimate` records. The report includes gate counts, expected success/error under the supplied model, first-order uncertainty indicators, gate cost metadata, deltas, provenance and explicit assumptions.

## Model

For gate error probability (p_g) and count (n_g), the independent-gate survival estimate is:

`P(success) = product_g (1 - p_g) ** n_g`

The reported uncertainty is a first-order independent-error propagation indicator. It is not a confidence interval, calibrated uncertainty bound or statistical guarantee. Gate costs are retained as caller-supplied metadata; this first increment does not optimize a weighted objective.

## Acceptance boundaries

- Missing gate error rates fail closed; no defaults or vendor data are inferred.
- Probabilities must be finite and in [0, 1); uncertainty and cost inputs are validated.
- Source and candidate widths must match.
- Reports preserve the exact caller provenance string and disclose simplifying assumptions.
- The function compares supplied circuits; it does not claim semantic equivalence, physical improvement, noise mitigation or hardware execution.
- Correlated errors, crosstalk, leakage, readout errors, drift, pulse-level noise and uncertainty covariance are outside this model.
