# Quenting Q9.3 — Calibration Lifecycle

## Purpose

Q9.3 adds a provider-neutral lifecycle around the existing Q3.10 calibration records. It manages immutable revisions, explicit review decisions, activation, rollback references, revision comparison and threshold-based drift alerts.

## Public API

```python
from idiot.quenting import CalibrationLifecycle, CalibrationSet, CalibrationRecord

lifecycle = CalibrationLifecycle()
baseline = CalibrationSet().add(CalibrationRecord(
    parameter="t1", value=85.0, unit="us", uncertainty=2.0,
    method="exponential_decay_fit", source="measurement batch A",
    timestamp_utc="2026-12-07T08:00:00Z"))
revision = lifecycle.create_revision(
    baseline, created_by="operator", reason="initial baseline",
    timestamp_utc="2026-12-07T08:05:00Z")
lifecycle.approve(revision.revision_id, "reviewer",
                  "2026-12-07T08:10:00Z")
lifecycle.activate(revision.revision_id)
```

## Contract

- Revisions are append-only snapshots of an existing `CalibrationSet`; the SHA-256 revision identifier is derived from canonical content and revision ancestry.
- New revisions default to the active revision as parent. Explicit parent references must identify an existing revision.
- Approval and rejection decisions are append-only. Activation requires the latest recorded decision for that revision to be approved.
- Rollback never rewrites history: it creates a new revision containing the selected prior snapshot and records `rollback_of_revision_id`. The target must have a latest approved decision; the rollback revision itself needs separate approval before activation.
- Comparisons select the latest timestamped record per parameter in each revision, report value and uncertainty deltas, and omit parameters whose units differ.
- Drift analysis requires explicit per-parameter percentage thresholds. Alerts are returned only when absolute relative change strictly exceeds the supplied threshold; missing parameters and unit mismatches are not compared.
- All timestamps must be timezone-aware ISO 8601. Values, units and uncertainty retain the original Q3.10 semantics; no unit conversion or inferred threshold is applied.

## Boundaries

The lifecycle is a software record and workflow contract. It does not run calibration procedures, connect instruments, authenticate operators or reviewers, enforce separation of duties, mutate a device digital twin, or prove that measurements are physically accurate. Caller identity and approval authority remain host-application responsibilities.

## Validation

`tests/test_quenting_q9_3_calibration_lifecycle.py` covers content integrity, ancestry, immutable history, approval/rejection ordering, activation gates, compatible/incompatible comparisons, explicit drift thresholds, rollback provenance and fail-closed input validation.
