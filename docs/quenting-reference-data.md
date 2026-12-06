# Quenting Reference Data Contract — Q3.2

Status: **Verified implementation**, merged in PR #183; CI run `47657327988` passed all ten jobs. Synthetic fixtures only; no experimental accuracy is claimed.

## Purpose

Q3.2 adds a versioned container for reference parameter datasets and an explicit mapping layer from source field names to Quenting's canonical parameter names. It is provider-neutral and runs on CPU-only systems.

## Public API

```python
from idiot import quenting

dataset = quenting.ReferenceDataset(
    dataset_id="synthetic-transmon-v1",
    version="1.0.0",
    platform="superconducting",
    source="synthetic acceptance fixture",
    uncertainty_semantics="expanded_uncertainty",
    coverage_factor=2.0,
    parameters=(
        quenting.DeviceParameter(
            name="T1_source", value=82.0, unit="us",
            uncertainty=2.0, source="synthetic fixture", qubit=0,
        ),
    ),
    metadata=(("citation", "synthetic://fixture/transmon-v1"),),
)
mapping = quenting.ReferenceParameterMapping(
    source_name="T1_source", target_name="t1", unit="us"
)
canonical_parameters = dataset.map_parameters((mapping,))
payload = dataset.as_dict()
restored = quenting.ReferenceDataset.from_dict(payload)
```

## Dataset contract

- Schema version is explicit (1.0); unknown versions fail closed.
- Dataset identity, dataset version, platform and source are required.
- Parameter records reuse Q3.1 `DeviceParameter`, retaining each value's unit and provenance.
- Duplicate parameter names in the same qubit scope are rejected.
- Metadata must be JSON-compatible and cannot contain NaN or Infinity.
- Dataset serialization round-trips without unit conversion or inference.

## Uncertainty semantics

The dataset declares one interpretation for its uncertainty values:

- `unspecified`: values may be present, but their statistical meaning is not declared.
- `standard_uncertainty`: one-standard-uncertainty values.
- `expanded_uncertainty`: expanded values require a positive `coverage_factor`.
- `interval_half_width`: uncertainty is a symmetric interval half-width.

A missing uncertainty remains unknown, not zero. This layer preserves uncertainty and labels its declared meaning; it does not combine uncertainties, infer confidence levels, or propagate errors through a physical model.

## Parameter mapping

- Every distinct source parameter name must have exactly one mapping.
- Mapping declares source name, canonical target name and expected unit.
- Unit matching is exact. No conversion, scaling, or dimensional inference is performed.
- Mappings that leave fields unmapped, reference unknown fields, duplicate source names, or create duplicate canonical parameter scopes are rejected.
- Mapped records preserve value, unit, uncertainty, source, method, timestamp, confidence and qubit scope.

## Explicit non-goals

No vendor-specific importer, external dataset download, physical solver, unit conversion, uncertainty propagation, calibration fit, or experimental validation is included. Those require separate adapters, explicit unit policies and authoritative datasets.

## Q3.2 acceptance

- Versioned JSON-compatible dataset round-trip.
- Strict platform, provenance, metadata and parameter-scope validation.
- Explicit uncertainty semantics and coverage-factor validation.
- Exact parameter mapping with unit mismatch rejection and provenance preservation.
- Synthetic-only test fixtures; no hardware dependency or physical-accuracy claim.
