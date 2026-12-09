# Q3.4 — Constraints and Assumptions Register

## Purpose

Q3.4 adds a neutral record layer for engineering constraints and assumptions. It preserves what was stated, who owns it, where it came from, which project/domain/design revision it applies to, and its current declared status.

TACTO and Quenting retain authority over domain-specific meaning, units, interpretation, validation, and acceptance. UEIF does not turn every engineering discipline into one universal constraint language.

## Contracts

- `ConstraintRecord` captures a constraint kind, statement, optional unit, structured domain-owned details, tags, source/owner provenance, status, and exact `DesignRef`.
- `AssumptionRecord` captures an assumption kind, statement, required rationale, optional confidence score, structured details, provenance, status, and exact `DesignRef`.
- Both are immutable, versioned records with canonical SHA-256 digests.
- Optional requirement linkage binds the requirement reference ID, domain and exact digest; cross-domain links are rejected. It does not resolve or reinterpret the domain requirement.
- `ConstraintsAssumptionsRegistry` is an append-only in-memory reference implementation with exact-revision and project/domain queries. Production persistence and authorization remain host responsibilities.

## Status vocabularies

Constraints: `proposed`, `active`, `waived`, `retired`.

Assumptions: `proposed`, `accepted`, `rejected`, `retired`.

These are declarations, not approval workflows. Q3.6 owns review/approval orchestration; Q3.5 owns revision/change-impact graphs.

## Boundaries and non-goals

- No automatic unit conversion or engineering validation.
- No universal taxonomy for constraint kinds, assumption kinds, operating conditions, tolerances, technologies, or platforms. Domain-owned values live in `details` and the typed kind fields.
- No mutable update/delete operation in the reference registry. A changed statement is represented by a new record ID and the appropriate design revision; full revision lineage is Q3.5.
- No durable database, authorization model, workflow engine, or cross-domain record sharing.
- No claim that a declared constraint is satisfied or an assumption is true.

## Acceptance evidence

Focused tests cover immutable/digest-bound records, exact design-revision scoping, project/domain filtering, duplicate IDs, status and confidence validation, finite JSON details, and optional digest-bound requirement association. Live TACTO/Quenting host persistence and domain acceptance remain integration work.
