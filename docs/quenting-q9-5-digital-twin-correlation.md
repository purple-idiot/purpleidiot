# Quenting Q9.5 — Digital-Twin Correlation and Characterization Release Gate

## Purpose

Status: verified and merged as PR #262; latest-head and post-merge CI each passed all ten jobs; tracker deployment succeeded (2026-12-07).

Q9.5 is the final Q9 checkpoint. It composes the existing device digital-twin, reference manifest, platform-model validation, Q9.2 statistical outputs, Q9.3 calibration revision references and Q9.4 reproducibility manifests into one explicit correlation and release-evidence workflow.

## Correlation API

`DigitalTwinCorrelationAnalyzer.correlate(...)` requires explicit model capabilities, a `DeviceDigitalTwin`, a matching `PlatformModelResult`, a `ReferenceDatasetManifest`, and one-to-one `ReferenceOutputMapping` records. Optional calibration revision identity is retained.

Each mapped comparison reports absolute error, relative error percentage when the reference value is non-zero, reference/model uncertainties, error divided by reference uncertainty when that uncertainty is positive, and the caller-declared absolute tolerance. Uncertainty semantics and coverage factors remain separate; no uncertainty combination or confidence claim is inferred.

The manifest evidence classification is preserved. Only `user_measurement` and `hardware_observation` qualify as measured evidence for release. Synthetic, published-reference and unspecified evidence can still be correlated and archived, but cannot pass the measured-evidence release gate.

## Release gate

`CharacterizationReleaseGate.evaluate(...)` requires:
- A valid device/model/platform/reference contract with complete one-to-one mapping.
- Measured evidence classification.
- An explicit tolerance for every comparison, with all comparisons within tolerance.
- A Q9.4 benchmark manifest whose run classifications match the correlation evidence class.
- Verifiable benchmark raw-data and manifest digests.

A blocked report retains explicit reasons. Passing means only that the supplied software evidence satisfies these declared contracts; it does not certify physical accuracy, device safety, calibration quality, or production readiness.

## Evidence bundle

`CharacterizationEvidenceBundle` archives the full correlation report, Q9.4 benchmark manifest and optional calibration revision reference in canonical JSON with SHA-256 integrity verification. It stores snapshots only; restore does not load plugins, execute instruments or fetch external data.

## Trust boundaries

Device/model identity, measurement classification, calibration revision, source provenance and tolerances are caller-declared. Quenting does not authenticate publishers/operators, validate hardware interlocks, infer units, combine incompatible uncertainty semantics, or independently establish chain of custody. A digest detects content changes relative to the stored digest but is not a signature.

## Validation

`tests/test_quenting_q9_5_digital_twin_correlation.py` covers measured/synthetic classification, identity and unit mismatches, uncertainty-preserving error metrics, explicit-tolerance requirements, benchmark classification consistency, release decisions and evidence-bundle integrity.
