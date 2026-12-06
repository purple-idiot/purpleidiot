# Quenting Device Digital-Twin Data Contract — Q3.1

Status: initial software schema implementation; physical-model validation is not claimed.

## Purpose

Q3.1 establishes a versioned, provider-neutral representation for device parameters. It is usable on an ordinary CPU-only computer and does not connect to, require, or emulate a physical device by itself.

## Public API

```python
from idiot import quenting

parameter = quenting.DeviceParameter(
    name="t1", value=85.0, unit="us", uncertainty=2.0,
    source="synthetic fixture", recorded_at="2026-12-06T08:00:00Z", qubit=0,
)
model = quenting.DeviceDigitalTwin(
    device_id="demo-01", platform="superconducting", qubits=2,
    connectivity=((0, 1),), parameters=(parameter,),
)
payload = model.as_dict()
restored = quenting.DeviceDigitalTwin.from_dict(payload)
```

## Contract

- Schema version is explicit (1.0); unknown versions fail closed.
- Every parameter stores its value and unit without implicit conversion.
- Uncertainty is optional and non-negative; absence means unknown, not zero.
- Provenance includes a required source and optional method and timezone-aware timestamp.
- Optional confidence is a declared fraction in [0, 1], not a statistical guarantee.
- Parameters may be global or scoped to a qubit; duplicate names in the same scope are rejected.
- Connectivity is normalized, deduplicated, and range-checked.
- Serialization is JSON-compatible and round-trips the declared model.
- Synthetic, published, user-supplied, and measured sources must be labeled accurately by callers.

## Explicit non-goals

This schema does not solve Hamiltonians, infer missing physical values, convert units, validate a device against measurements, establish calibration accuracy, or claim a digital twin is physically predictive. Those capabilities require separate models, reference datasets, uncertainty analysis, and independent validation.

## Q3.1 acceptance

- Value and provenance validation tests.
- Round-trip serialization with units and uncertainty preserved.
- Rejection of unknown schema versions, duplicate parameter scopes, and invalid connectivity.
- Full Python 3.9–3.13 CI matrix before marking verified.