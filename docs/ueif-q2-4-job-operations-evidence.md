# UEIF Q2.4 — Job Operations and Evidence

Status: Complete (PR #308; merged to main as `ac2a99c7024d80f26b0fdcaa4ca926267cfbd2e1`).
Prerequisites: Q2.1 shared workbench architecture, Q2.2 project onboarding and Q2.3 explicit adapter selection merged.
Branch: `ueif/q2-4-job-operations-evidence` (merged).

## Objective

Connect the shared EDA workbench to the existing UEIF job lifecycle. Users explicitly submit a validated project/adapter/operation selection, monitor and refresh jobs, request cancellation, and inspect result/evidence records.

## Job persistence and lifecycle

- Jobs and their immutable requests are stored in a local atomic JSON registry under the Studio EDA workspace.
- The store persists job identity, request digest, adapter ID, state, timestamps, provider job ID, bounded error details and result digest.
- Request envelopes are stored alongside jobs so their digest and provenance can be reconstructed after Studio restarts.
- The existing UEIF `EDAService` remains responsible for validation, submission, status transitions and cancellation semantics.
- Adapter instances remain trusted host-supplied code and must be registered again after restart. Provider credentials and executable configuration are not persisted in job records.
- Cancellation acceptance produces `cancel_requested`; only a later provider status of `cancelled` is terminal completion.

## Result and artifact evidence

- An adapter may optionally expose `result(provider_job_id)` returning a UEIF `EDAResult`. The returned request digest, adapter ID and terminal status are checked before acceptance.
- If no structured result is supplied, Studio records an explicit provider-state summary without inventing output artifacts.
- Input project snapshots are represented as UEIF input `ArtifactRef` values and verified against the content-addressed workspace bytes.
- An adapter may optionally expose `read_artifact(artifact_ref)` to make output bytes available for digest and size verification. Unreadable external artifacts are marked `unavailable`, never claimed verified.
- A provenance record links project manifest digest, design identity, request digest, result digest, job, adapter/tool versions and per-artifact verification outcomes.
- Job, request, result and provenance records are persisted locally. External provider artifact bytes are not copied into Studio by this milestone.
- Provider metadata, provider-scoped job IDs, raw artifact IDs and external artifact locations (including signed URLs) are not exposed to the browser. Output artifact IDs are replaced with stable opaque IDs in provenance.
- Request options containing credential-like keys or bearer tokens are rejected; credentials belong in trusted host adapter configuration, not project/job records.
- Adapter error text and provider summaries are bounded; credential patterns and signed URL query strings are redacted.

## API surface

- `GET /api/eda/jobs` — list persisted jobs.
- `POST /api/eda/projects/{project_id}/jobs` — submit the explicit adapter selection.
- `GET /api/eda/jobs/{job_id}` — inspect job, request operation and result summary.
- `POST /api/eda/jobs/{job_id}/refresh` — poll provider state and finalize terminal evidence.
- `POST /api/eda/jobs/{job_id}/cancel` — request cancellation.
- `GET /api/eda/jobs/{job_id}/evidence` — inspect result and provenance.

## Workbench UI

The EDA Workbench provides job submission beside the selected project/tool, a persisted job list, explicit refresh and cancellation controls, and a detail/evidence panel. UI language distinguishes cancellation requests from confirmed cancellation and distinguishes verified, mismatched and unavailable artifacts.

## Boundaries

- No automatic adapter selection, tool discovery, installation, shell execution or arbitrary provider command.
- No credentials, secrets, raw environment variables or provider configuration in browser-visible job records.
- No provider success is represented as fabrication signoff, DRC/LVS signoff or physical qualification.
- Structured result retrieval and artifact byte access are optional adapter capabilities; missing evidence is disclosed as unavailable.
- Provider-specific execution remains inside the explicitly registered adapter instance.

## Acceptance criteria

1. Submit creates a durable job record bound to the exact request digest and adapter ID.
2. Job list/detail survive a Studio restart; adapters must be explicitly reconfigured by the host.
3. Refresh persists legal provider state transitions and terminal states do not regress.
4. Cancellation remains pending until the provider confirms terminal cancellation.
5. Structured results are accepted only when request digest, adapter ID and terminal status match.
6. Input payload integrity is verified from the content-addressed project snapshot.
7. Output artifact integrity is verified only when bytes are supplied by the adapter; otherwise evidence is marked unavailable.
8. Provenance binds project, request, result, job and artifact verification records.
9. Missing job IDs return not-found responses; errors remain bounded and provider-neutral.
10. Python 3.9–3.13 build/test, Studio UI checks and MPS optional-extra CI pass.
