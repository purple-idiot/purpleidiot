# Q4.5 — Failure Triage Workspace

## Purpose

Q4.5 adds a neutral, revision-bound workspace for investigating normalized verification findings. A case is anchored to one exact finding in one exact result set, execution and immutable design revision.

## Contracts

- `FailureTriageCase` records the source result-set ID/digest, execution ID/digest, finding ID/digest and exact revision identity/digest.
- `FailureTriageLink` links a case to one opaque host/domain record: constraint, assumption, design change, job or artifact. Every link carries the target record digest and the exact revision digest to which the host says the relationship applies.
- Link relationship types are constrained by target kind (`constrains`, `contextualizes`, `changed_by`, `executed_by`, `supported_by`).
- A case rejects unknown findings, duplicate link IDs and links scoped to another revision.
- Case states are `open`, `investigating`, `awaiting_domain_review` and `closed`. State changes require an actor, timestamp and rationale; closed cases cannot be reopened through this contract.
- `FailureTriageWorkspace` is an append-only in-memory reference implementation. It preserves prior immutable case snapshots when links or status change and can list cases for an exact revision.

## Trust and domain boundaries

UEIF treats linked constraint, assumption, change, job and artifact records as opaque identifiers with digests. The trusted host/domain integration must resolve each identifier, verify the digest, enforce access control and attest that the record applies to the stated revision. UEIF does not fetch paths or URLs, inspect native files, infer causality, decide whether a finding is a regression, or declare a case technically resolved.

A case marked closed records a workflow disposition, not engineering acceptance, safety certification, release approval or physical sign-off. TACTO and Quenting retain domain interpretation and final technical decisions.

## Persistence

The reference workspace is process-local and non-durable. Production hosts must provide durable, workspace-scoped persistence, authorization and audit retention. This milestone does not silently introduce a database dependency into the UEIF core.

## Acceptance evidence

Focused tests cover exact finding/revision binding, opaque target digest validation, relationship compatibility, immutable snapshots, case state transitions, required rationale and deterministic digests. Repository CI is expected to validate Python 3.9–3.13 and optional extras.

## Non-goals

- Automatic root-cause inference or AI-authored engineering conclusions.
- Automatic validation of external constraint/change/job/artifact records without a trusted host resolver.
- Tool execution, artifact download, log parsing or unit conversion.
- Engineering acceptance, release approval or physical sign-off.
