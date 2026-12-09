# Q3.8 — Engineering Readiness Report

## Purpose

Q3.8 builds a reproducible, revision-specific snapshot from the neutral evidence contracts introduced in Q3.1–Q3.7. It helps reviewers see what is present, missing, unresolved, failed or awaiting domain judgment without imposing one engineering schema on TACTO and Quenting.

## API

`build_engineering_readiness_report(...)` accepts an exact `RevisionNodeRef`, an explicit `as_of` timestamp, and host-supplied snapshots of:

- `RequirementRef` and `RequirementTraceLink` records, matched by exact requirement payload digest and design object revision
- `NativeArtifactRecord` and matching `ArtifactConversionRecord` records, scoped to the same project/domain/design/revision
- `ConstraintRecord` and `AssumptionRecord` records for that exact revision
- `RequirementVerificationLink` and `VerificationExecutionRecord` records for the exact revision
- `ReviewDecisionLedger`, resolved at the supplied `as_of` time
- Optional `RevisionImpactGraph`, reported as declared downstream impact candidates

The report includes counts, structured findings, source-record digests, impact candidates and a canonical report digest. Omitted snapshot sections are blockers; an explicitly supplied empty tuple means the host checked that section and found no records. The host is responsible for supplying a coherent, sufficiently fresh snapshot from its durable stores.

## Status semantics

- `blocked`: one or more blocker findings exist, such as missing exact trace/verification mapping, non-passing verification, absent approval, rejected/revoked/expired review, or an unapproved/missing conversion record.
- `incomplete`: no blocker was found, but warnings or other unresolved evidence conditions remain.
- `evidence_complete_pending_domain_acceptance`: the supplied evidence snapshot has no generated findings. This is **not** a UEIF declaration that the design is ready, safe, correct, certified or approved for fabrication/release.

A `passed` verification execution is only a host-reported result with required timestamps and evidence digest. UEIF does not execute tools or inspect evidence bytes in this report builder. The host may supply `max_evidence_age_seconds`; without it, freshness is explicitly unassessed, and evidence older than the supplied threshold (or dated after `as_of`) is surfaced as a blocker.

## Trust and domain boundaries

- TACTO and Quenting retain requirement semantics, engineering units, acceptance thresholds, check interpretation and domain readiness decisions.
- Hosts authenticate reviewers, authorize approvals/exceptions, preserve evidence bytes, verify evidence digests, provide durable persistence and assemble snapshots.
- Revision graph traversal produces possible impact candidates only; domain owners confirm actual impact and whether evidence is stale.
- Missing data is not success. A report must not be interpreted from counts alone.
- Q2.6.5 live-tool acceptance, target-host evidence and human exit review remain independent and open until their own acceptance evidence is supplied.

## Acceptance tests

Tests cover exact requirement digest and revision matching, conservative missing-evidence findings, pass/fail execution handling, conversion review gates, review decisions, domain isolation, deterministic report digest and impact-candidate labeling.
