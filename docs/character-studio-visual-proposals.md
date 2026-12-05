# M35.4.1 — Character Studio Visual Proposal Contract

Status: implemented contract with M35.5 regression hardening in progress. This document defines the boundary and lifecycle for Character Studio visual proposals; implementation status and remaining operational limitations are recorded in the image-generation guide and the M35.5 regression review.

## 1. Objective

Extend the existing text-profile proposal workflow with a separate, reviewable visual-reference workflow. A creator must be able to request one or more visual candidates for a project character, inspect them, and explicitly approve or reject each candidate without changing the canonical character profile or replacing an approved reference as a side effect of generation.

## 2. Existing contracts to preserve

- `CharacterProfileStudio` remains responsible for canonical text-profile revisions, text proposals, acceptance, rejection, and restore history.
- `idiot.ai` remains responsible for provider-neutral image-generation requests and responses. Provider registration remains explicit; generation is not silently routed through a text provider.
- `GeneratedImageAssetService` remains responsible for decoding and validating generated image bytes and registering them through Creative asset storage.
- Creative project assets and `AssetAssociation` records remain the durable representation of visual references.
- Studio remains responsible for proposal persistence, orchestration, preview delivery, and explicit user decisions.
- No binary image data, provider URL, credential, or secret is added to the schema-v9 Character profile or project JSON.

## 3. Visual proposal identity and provenance

A visual proposal is a Studio workflow record, distinct from a text-profile proposal. It must carry:

- A stable proposal ID.
- Project ID and character ID.
- The character profile revision captured when the proposal was created.
- A stable request/correlation ID for diagnostics.
- Provider name and resolved model name as non-secret provenance.
- Creation and last-update timestamps in a documented timezone-neutral representation.
- The requested visual brief and any generation settings needed to explain the request, subject to bounded size.
- A lifecycle status and a collection of candidate records.

The proposal must not contain provider credentials, authorization headers, opaque remote image URLs, or image bytes. The brief is user/project content and must not be written to routine diagnostic logs.

A proposal is bound to the character ID and base profile revision. If the canonical profile revision changes before approval, the proposal is stale and cannot be approved against the changed profile. The user must create a new proposal against the current revision; the system must not silently rebase it.

## 4. Candidate contract

Each candidate has:

- A stable candidate ID unique within the proposal.
- A deterministic ordinal for presentation order.
- A candidate lifecycle state.
- Validated image metadata: MIME type, width, height, byte size, and content checksum.
- A local staging/storage reference that is opaque to the browser and is not a provider URL.
- An optional Creative asset ID and association ID after successful approval.
- A concise failure code/message when generation or validation fails; never provider secrets or raw response payloads.

Candidate bytes are held by a controlled host-side staging mechanism until a decision or retention expiry. Proposal JSON stores metadata and opaque local identifiers only. Candidate previews are served only through the trusted local Studio host; the browser must not fetch arbitrary provider-returned URLs.

## 5. Lifecycle

### Proposal states

- `pending`: created and awaiting generation.
- `generating`: a generation request is in progress.
- `ready`: at least one candidate is available for review.
- `partially_decided`: one or more candidates have been approved or rejected while other candidates remain undecided.
- `accepted`: the user has completed the decision process and at least one candidate has been approved.
- `rejected`: the user explicitly rejects the proposal without approving a candidate.
- `failed`: generation or validation failed before any candidate became reviewable.
- `stale`: the character profile revision no longer matches the proposal's base revision.

A terminal state must not be reopened by mutating the same record. A new attempt creates a new proposal with a new ID and current base revision.

### Candidate states

- `staged`: validated candidate available for preview.
- `approved`: explicitly approved and durably registered as a Creative character image asset.
- `rejected`: explicitly rejected by the user.
- `expired`: staged bytes removed by retention cleanup before a decision.
- `failed`: candidate failed validation or could not be staged.

Generation alone never approves a candidate and never changes the canonical profile or approved references.

## 6. Approval semantics

Approval is an explicit, candidate-level operation and must:

1. Confirm the proposal belongs to the current project and character.
2. Confirm the proposal is reviewable and the candidate is staged.
3. Re-read the current canonical profile revision and reject approval if it differs from the proposal base revision.
4. Resolve the candidate bytes from trusted local staging, not from a browser-supplied path or URL.
5. Revalidate the bytes at the asset boundary.
6. Register the image through `GeneratedImageAssetService` and create the existing character asset association with a documented purpose.
7. Mark the candidate approved only after asset registration and association succeed.
8. Preserve existing approved references unless the user explicitly selects a separate operation to designate a primary reference.

If persistence fails after asset registration, rollback must remove the newly created association and asset/storage object where safe. If cleanup itself fails, preserve enough diagnostic state to reconcile the orphan; do not silently report success.

Rejecting a candidate must not delete an already approved asset. Rejecting a proposal must not alter the character profile or approved references.

## 7. Variations

A variation request creates a new proposal (or a clearly linked child proposal) with a new proposal ID and correlation ID. It records the source candidate ID as provenance, loads and integrity-checks the source bytes from private staging or approved Creative asset storage, and passes them as provider-neutral reference-image input. The selected provider must explicitly advertise reference-image conditioning; unsupported providers fail before invocation rather than silently producing an unconditioned image. The source candidate is never modified or overwritten. Variation count remains bounded by the existing AI image-generation service limits and any stricter Studio policy.

## 8. Retention and cleanup

- Staged, undecided candidate bytes have a configurable bounded retention period (default seven days). The host invokes the idempotent cleanup operation directly or schedules the local cleanup endpoint; the library does not create a hidden background thread.
- Approved candidates are retained through Creative asset storage and are no longer governed by temporary-candidate cleanup.
- Rejected and expired staged bytes are eligible for cleanup after the retention window.
- Cleanup is idempotent, scoped to the proposal/candidate staging namespace, and must never delete a Creative asset that has been approved or associated elsewhere.
- Proposal metadata may be retained after staged bytes are removed so the user can see the decision/history and understand why a preview is no longer available.
- Cleanup failures are observable and retryable; they must not corrupt canonical project data.

## 9. Persistence and compatibility

- Visual proposal state is stored separately from the canonical Creative project model, using a versioned Studio sidecar/store.
- The store is bound to the project ID and validates all references against the currently opened project.
- Existing schema-v9 project files and existing CharacterProfileStudio state remain readable without migration.
- New state must be written atomically and validated on load.
- Missing optional visual state means no visual proposals exist; it must not prevent a legacy project from opening.
- Any future change to the canonical project schema requires a separately reviewed schema/versioning and migration plan.

## 10. Security and operational limits

- Provider credentials remain in trusted host configuration or a secret manager only.
- Do not log prompts, negative prompts, character descriptions, image bytes, provider response bodies, credentials, or provider URLs by default.
- Bound brief length, candidate count, image bytes, dimensions/pixels, generation duration, and concurrent generation.
- Do not automatically retry potentially billable generation calls.
- Browser requests may identify proposal/candidate IDs only; they cannot provide filesystem paths, storage keys, provider URLs, or asset IDs to approve.
- Keep Studio loopback-only unless a separate authentication and network-exposure review is completed.

## 11. Acceptance criteria for M35.4.1

- The proposal and candidate records, status vocabulary, identity, provenance, and revision-binding rules are documented and reviewed.
- Approval, rejection, variation, stale-revision, persistence, and retention semantics are unambiguous.
- Existing AI, Creative asset, and CharacterProfileStudio responsibilities remain separated.
- No project schema-v9 or canonical Character profile change is introduced by this contract.
- The contract maps directly to unit-testable invariants before implementation begins.

## 12. Explicitly out of scope for this contract

- A bundled concrete image-generation provider.
- Browser UI implementation and visual design.
- Provider credential setup.
- Full generation orchestration and staging implementation.
- Changes to the canonical Character model or project schema.
