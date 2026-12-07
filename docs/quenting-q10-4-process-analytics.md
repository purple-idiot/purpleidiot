# Quenting Q10.4 — Statistical Process and Yield Control

## Purpose

Q10.4 adds a provider-neutral, append-only ledger for source-linked manufacturing process measurements and first-pass die outcomes. It produces descriptive individuals/moving-range control-chart signals, specification capability summaries and lot yield estimates with confidence intervals.

## Public API

- `ProcessMeasurement`: immutable metric/value/unit/time/source/evidence record with optional lot, wafer, die and process-step references.
- `DieYieldObservation`: one first-pass outcome per subject, classified as pass, fail, rework or scrap.
- `ManufacturingProcessAnalytics`: append-only measurement and yield ledger, analysis methods, validation and canonical JSON export/restore.
- `ProcessControlReport` and `ControlSignal`: individuals/moving-range limits and selected rule signals with exact source measurement IDs.
- `ProcessCapabilityReport`: Cp/Cpk using an explicitly stated overall sample-standard-deviation estimate.
- `YieldSummary`: first-pass pass fraction, outcome counts and Wilson confidence interval.

## Statistical methods

- Control-chart inputs are ordered by absolute observation time and require one exact metric and unit. The center line is the arithmetic mean; moving-range average is the mean absolute difference between adjacent observations; estimated sigma is average moving range divided by d2=1.128.
- Supported caller-selectable rules: point beyond 3 sigma, eight consecutive points on one side, six strictly trending points, two of three beyond 2 sigma on the same side, and four of five beyond 1 sigma on the same side.
- Capability requires explicit lower and upper specification limits and at least two observations. Cp/Cpk use the overall sample standard deviation (n−1 denominator), not within-subgroup variation. This is a descriptive estimate and should not be treated as a validated production capability study.
- Yield is first-pass pass count divided by all recorded first-pass outcomes. Rework and scrap remain in the denominator. The interval uses the Wilson score method at a caller-selected confidence level.

## Integrity and boundaries

- Measurement and outcome IDs are append-only and unique. A subject can have only one first-pass outcome.
- Values and metadata must be finite; timestamps must include a timezone; evidence class and source reference are explicit. No units are converted and no evidence is relabelled.
- Canonical JSON export/restore checks schema version, SHA-256 digest, record schemas and duplicate constraints.
- Statistical results retain the input record IDs and evidence classifications. Control limits and capability indices summarize the supplied data; they do not establish a stable process, infer causal factors, authenticate sources or certify a process.
- No automatic process adjustment, equipment control, lot disposition, production release, MES/foundry integration or certification is included.

## Validation

Focused tests are in `tests/test_quenting_q10_4_process_analytics.py`. They cover finite/source-linked observations, append-only identifiers, exact-unit validation, selected SPC rules and limits, capability calculations, Wilson yield intervals, first-pass subject uniqueness, canonical round trips and tamper detection.
