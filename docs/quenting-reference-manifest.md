# Quenting Reference Dataset Manifest — Q3.8

Status: implementation submitted for review; acceptance depends on pull-request CI.

## Purpose

A `ReferenceDatasetManifest` wraps an existing `ReferenceDataset` without
changing its schema. It adds a separately versioned manifest envelope,
optional source/provenance fields, an evidence classification and a deterministic
SHA-256 content digest.

## Example

```python
from idiot import quenting

manifest = quenting.ReferenceDatasetManifest(
    dataset=reference_dataset,
    source_uri="https://publisher.example/dataset",
    citation="Full bibliographic citation",
    publisher="Publisher name",
    license_terms="Exact license or usage terms",
    retrieved_at="2026-12-06T10:00:00Z",
    evidence_classification="published_reference",
)

serialized = manifest.to_json()
restored = quenting.ReferenceDatasetManifest.from_json(serialized)
assert restored.content_digest == manifest.content_digest
```

The supported evidence classifications are `unspecified`, `synthetic`,
`published_reference`, `user_measurement` and `hardware_observation`.
The default is `unspecified`; classification is never inferred. Missing source
URI, citation, publisher, license terms and retrieval timestamp remain null.
The manifest retains the dataset's existing source field and dataset schema
version unchanged.

## Integrity semantics

The digest is SHA-256 over UTF-8 canonical JSON of the complete manifest
payload except the digest field itself. Canonicalization sorts object keys,
uses compact separators, preserves Unicode and rejects non-finite or
non-JSON values. Import validates the manifest version, dataset schema,
field set and digest before returning a manifest.

A digest detects accidental or deliberate content changes relative to a
trusted copy of the digest. It does **not** authenticate the publisher, prove
that the source is accurate, establish chain of custody, or grant permission
to use the dataset. License and citation strings are recorded as supplied;
Quenting does not verify them or retrieve remote resources.

## Boundaries

The caller supplies the dataset and all provenance metadata. There are no
automatic downloads, network calls, platform selection, unit conversion,
uncertainty propagation or physical-validation claims. Synthetic test fixtures
are not experimental evidence.
