# Quenting Q4.7 — Caller-Defined FIR Control Distortion

## Scope

Q4.7 adds a discrete-time finite-impulse-response (FIR) filter that transforms a sampled pulse amplitude envelope using coefficients supplied explicitly by the caller.

## API

- `PulseDistortionModel(fir_coefficients)` stores a non-empty immutable tuple of finite real coefficients.
- `model.apply(envelope)` returns a new PulseEnvelope with the same sample count.
- Filtering is causal with zero initial history: output sample n is the sum of coefficient[k] × input[n-k] for available non-negative source indices.
- Coefficients are used as supplied; Quenting does not normalize gain or infer a filter from a platform.

## Limits

This is a generic discrete-time filter primitive, not a calibrated transfer function for any physical control line. It does not model analog bandwidth, nonlinear distortion, IQ imbalance, sampling-clock error, crosstalk or instrument response. Users must provide authoritative coefficients and independently validate their meaning before treating results as device-specific.
