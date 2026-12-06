# Quenting Reference Dataset to Device Import — Q3.13

Status: implementation staged for CI acceptance. This is a software data-import
contract; it does not establish physical-device accuracy.

## Purpose

Q3.13 provides an explicit path from a versioned `ReferenceDataset` or
`ReferenceDatasetManifest` into an existing `DeviceDigitalTwin`. It combines
Q3.1 device schemas, Q3.2 exact-unit parameter mappings and Q3.8 manifest
provenance without silently changing values or overwriting device parameters.

## Public API

- `REFERENCE_DEVICE_IMPORT_SCHEMA_VERSION`
- `ReferenceDatasetDeviceImportResult`
- `import_reference_dataset_to_device(dataset_or_manifest, device, mappings)`

Prefer a `ReferenceDatasetManifest` when source URI, citation, publisher,
license, retrieval time or evidence classification are available. A bare
`ReferenceDataset` is also accepted; manifest-only fields and the manifest
digest then remain explicitly absent.

## Example

```python
from idiot import quenting

dataset = quenting.ReferenceDataset(
    dataset_id="chip-reference",
    version="2026.1",
    platform="superconducting",
    source="published reference table",
    uncertainty_semantics="expanded_uncertainty",
    coverage_factor=2.0,
    parameters=(
        quenting.DeviceParameter(
            "T1_reported", 82.0, "us", "paper table",
            uncertainty=2.0, qubit=0,
        ),
    ),
)
manifest = quenting.ReferenceDatasetManifest(
    dataset,
    citation="Full citation supplied by the dataset curator",
    evidence_classification="published_reference",
)
device = quenting.DeviceDigitalTwin(
    "device-01", "superconducting", 2,
)
mapping = quenting.ReferenceParameterMapping(
    "T1_reported", "t1", "us",
)
result = quenting.import_reference_dataset_to_device(
    manifest, device, (mapping,),
)
updated_device = result.device
audit_record = result.as_dict()
```

## Import rules

- Dataset and target device platforms must match exactly.
- Every distinct dataset parameter name must have exactly one explicit
  `ReferenceParameterMapping`; mapping units must exactly match source units.
- No unit conversion, scaling, dimensional inference, default values or
  uncertainty conversion is performed.
- Existing device parameter scopes are never overwritten. A name/qubit-scope
  collision rejects the import.
- Imported qubit indices must fit the target device's declared qubit count.
- Each imported `DeviceParameter` retains its value, unit, uncertainty,
  source, method, timestamp, confidence and qubit scope.
- Dataset identity, version, source, metadata, uncertainty semantics and
  coverage factor are retained in the import audit record.
- When a manifest is supplied, its digest and optional provenance fields are
  retained. For a bare dataset, manifest-only values remain null and evidence
  classification remains `unspecified`.
- Import history is appended under the reserved device metadata key
  `quenting.reference_dataset_imports`. Existing history is preserved; a
  malformed reserved value is rejected.
- The returned result contains the updated device, imported parameters,
  mappings and a JSON-compatible provenance audit record.

## Uncertainty and trust boundary

The dataset-level uncertainty semantics and coverage factor are preserved as
dataset provenance. Per-parameter uncertainty numbers are copied unchanged.
The import does not reinterpret them, propagate them, or attach a statistical
meaning not declared by the source dataset.

A manifest SHA-256 digest supports content-integrity checks; it does not
authenticate a publisher, prove source accuracy, establish chain of custody,
or grant data-use rights. An import does not prove that a dataset describes
the target physical device. The caller is responsible for selecting an
appropriate dataset and supplying scientifically justified mappings.

## Acceptance scope

Synthetic tests cover successful import, metadata/provenance preservation,
device serialization round-trip, repeated import history, platform mismatch,
unit mismatch, incomplete mappings, existing-parameter collisions, invalid
qubit scope and bare-dataset provenance behavior. No external data, plugin,
solver or hardware connection is used.
