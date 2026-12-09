# Q3.7 — Verification Mapping

## Purpose

Q3.7 records how each exact domain-owned requirement is addressed by one or more declared verification checks, or by an explicit justified exception. It also records host-reported verification lifecycle/evidence without executing tools or inferring technical correctness.

## Contracts

- `VerificationCheckRef` identifies a domain-owned check, method, source, optional tool/version and optional configuration digest.
- `RequirementVerificationLink` binds the exact requirement ID and payload digest to an immutable target `RevisionNodeRef` and a declared check. An exception instead records `waived` or `not_applicable` with a mandatory rationale; an optional review-decision ID can reference Q3.6 review evidence.
- `VerificationExecutionRecord` binds a host-reported state to the exact check and revision. States are `planned`, `configured`, `executed`, `passed`, `failed` and `blocked`. Executed/passed/failed records require timezone-aware start/completion timestamps and a SHA-256 evidence digest. Blocked records require a rationale.
- `VerificationMappingRegistry` is an append-only in-memory reference implementation. It rejects duplicate identities, unregistered checks, cross-domain links and execution records without a mapping for the same check and exact revision.

## Trust and domain boundaries

TACTO and Quenting retain ownership of requirement semantics, check definitions, acceptance thresholds, units and interpretation of results. UEIF stores neutral references and declared states. Hosts authenticate actors, authorize exceptions, execute checks, preserve evidence bytes, verify evidence digests and provide durable persistence. A `passed` state means only that the host recorded that result; it is not a physical sign-off, fabrication approval or product certification.

## Non-goals

- Running KiCad, KLayout, ngspice, OpenROAD, simulation, inspection or tests from the core.
- Inferring check coverage from a requirement title or a provider capability.
- Treating `planned` or `configured` as execution, or execution without evidence as a pass.
- Replacing Q3.8 engineering readiness reporting or Q2.6.5 live acceptance.

## Acceptance evidence

Focused tests cover exact requirement digest/revision binding, mapped checks and justified exceptions, domain isolation, immutable digests, evidence requirements for execution states, exact check/revision execution lineage and append-only registry behavior.
