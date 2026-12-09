# Q4.1 — Verification Plans and Test Profiles

## Purpose

Q4.1 defines a deterministic, revision-bound description of the checks a trusted host is expected to perform. It turns the Q3.7 check mapping into an explicit provider/tool/input contract without executing tools or claiming that a planned check has run.

## Contracts

- `VerificationInputRequirement` names an input slot, accepted media types and minimum/optional maximum artifact count.
- `VerificationTestProfile` binds one existing domain-owned `VerificationCheckRef` to an allowlisted provider, declared adapter identity/version, exact tool name/version, provider-supported operation, named input requirements and JSON-compatible configuration.
- `profile_id` is derived from the canonical profile content. The same definition yields the same identity; changing a provider, adapter/tool version, operation, input contract, check or configuration changes the identity.
- `validate_input_bindings` checks named `ArtifactRef` values, role, media type, cardinality and duplicate artifact use. It does not open artifact locations or verify bytes.
- `VerificationPlan` binds one or more profiles to an exact domain and `RevisionNodeRef`; cross-domain plans and duplicate profile identities are rejected.

## Trust and execution boundaries

Provider IDs, adapter IDs and operations are checked against the built-in declarative provider catalog. Tool and adapter versions are explicit pins supplied by the trusted plan author; this contract does not assert that a host has those versions installed. Host authorization, executable resolution, version probing, artifact-byte verification, execution, durable storage and result/evidence recording remain outside this module.

TACTO and Quenting continue to own check meaning, limits, units and interpretation. UEIF stores neutral references and plan structure. A valid plan is not evidence of execution, a pass, physical sign-off or certification.

## Acceptance evidence

Focused tests cover deterministic identity, identity changes on version/input/configuration changes, provider/operation/adapter allowlisting, domain/revision binding, input key/cardinality/media-type/role checks, duplicate artifact rejection and stable serialized identity fields. Python 3.9–3.13 compatibility is exercised by repository CI.
