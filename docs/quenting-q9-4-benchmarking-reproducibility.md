# Quenting Q9.4 — Benchmarking and Reproducibility

## Purpose

Q9.4 defines a repeatable, provider-neutral benchmark protocol and a portable evidence manifest for characterization runs. It complements Q9.1 experiment templates, Q9.2 statistical fitting and Q9.3 calibration revision history without duplicating the existing Q3 reference-validation benchmark suite or Q3 benchmark evidence bundle.

## Public API

- `CharacterizationBenchmarkProtocol`: immutable protocol identity, template, measurement/unit, sweep values, context, repetition count and optional deterministic seed.
- `CharacterizationBenchmarkRun`: raw `MeasurementRecord` values, explicit evidence classification, source description, calibration revision reference and caller-supplied environment metadata.
- `CharacterizationBenchmarkManifest`: canonical JSON archive with protocol, ordered runs, per-run raw-data digests and an overall SHA-256 content digest.
- `compare_characterization_runs`: fair paired comparison requiring identical protocol digest, evidence classification and measurement units.

## Fair-comparison rules

- Protocol identity includes template ID, measurement/unit, sweep values, context, repetitions and random seed. Runs with different protocol digests cannot be compared.
- Evidence classes must match; `unspecified` evidence is not comparable. Synthetic, published-reference, user-measurement and hardware-observation evidence remain distinct.
- Each run must contain exactly the declared number of repeated measurements, all in the protocol's exact unit string.
- Mean, sample standard deviation, absolute delta and relative percentage change are reported. Relative change is null when the baseline mean is zero rather than inventing a denominator.
- Environment provenance is explicit: Python and Quenting versions, platform, adapter identity/version and device identity. Calibration revision IDs are retained separately for each run.
- Raw measurement order, uncertainty, instrument/operator IDs and timestamps are retained. SHA-256 digests detect content changes but do not authenticate source identity.

## Boundaries

No environment values are inferred from the host. No data are fetched, no experiment is executed, no instrument or provider is selected, no statistical significance test is implied, and no hardware performance or physical accuracy is claimed. A comparison is descriptive and is only fair under the declared protocol and matching evidence classification.

## Validation

`tests/test_quenting_q9_4_benchmarking_reproducibility.py` covers protocol identity, raw-data preservation, manifest round-trip/tamper detection, environment completeness, fair-comparison guards, evidence-class separation and zero-baseline handling.
