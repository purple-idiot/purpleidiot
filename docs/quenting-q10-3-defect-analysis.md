# Quenting Q10.3 — Defect Taxonomy and Failure Analysis

## Purpose

Q10.3 adds a controlled defect-category catalog and an append-only quality evidence ledger. It records nonconformances against caller-supplied subject references, failure-analysis observations, containment actions and references to external corrective/preventive action systems.

## Public API

- `DefectCategory`: controlled category ID/code, description, severity, optional parent category and metadata.
- `NonconformanceRecord`: category, affected subject reference, description, detection actor/time, source, evidence classification and optional process-traveler execution reference.
- `FailureAnalysisObservation`: typed observation, finding, analyst/time, source, evidence references and evidence classification.
- `ContainmentAction`: recorded containment measure, owner, affected subject references, source and optional completion time.
- `CorrectiveActionReference`: caller-supplied external corrective/preventive action reference, owner, description and provenance.
- `DefectAnalysisLedger`: append-only registration, queries, validation and canonical JSON export/restore with SHA-256 integrity verification.
- `DefectAnalysisReport`: record counts and referential validation issues.

## Integrity and workflow rules

- Category IDs and category codes are unique. A child category can only reference a parent already registered.
- Nonconformance IDs, observation IDs, containment IDs and corrective-action-reference IDs are unique and append-only.
- Nonconformances must reference a registered category. Observations, containment records and action references must point to an existing nonconformance.
- Evidence classifications are explicit and never inferred. Timestamps must include a timezone; containment completion cannot precede opening.
- Observation types and action types use controlled values. Metadata must be finite JSON-compatible data.
- Export is deterministic canonical JSON. Restore checks schema version, SHA-256 digest, record schemas and references.

## Boundaries

This is a provider-neutral record/evidence contract, not a QMS or CAPA workflow engine. It does not automatically classify defects, infer root cause, calculate severity, determine lot disposition, release holds, verify evidence bytes, authenticate actors, connect to MES/foundry systems, persist to a database or authorize production. Subject references and process-execution references are caller-declared and are not cross-validated against another ledger. Corrective/preventive actions are references to external work, not executed actions. SHA-256 detects changes relative to the supplied digest but does not prove source authenticity or truth.

## Validation

Focused tests are in `tests/test_quenting_q10_3_defect_analysis.py`. They cover controlled taxonomy hierarchy, duplicate codes/IDs, nonconformance/category links, failure-analysis observations, containment chronology, corrective/preventive action references, timezone and metadata validation, referential integrity, canonical round trips and tamper detection.
