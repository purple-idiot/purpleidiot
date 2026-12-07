# Q11.3 — Results and evidence workspace

## Scope

Q11.3 adds a project-scoped Results & Evidence workspace at `/quenting/results`. It archives caller-supplied result snapshots and exposes a project-level export. The workspace supports five explicit artifact types: simulation result, diagnostic, benchmark comparison, evidence bundle and other. Every artifact requires an explicit evidence classification: simulated, user measurement, hardware observation, reference data or software validation.

The workspace does not execute simulations, collect instrument data, infer provenance, or promote simulated data into measured evidence. The caller supplies the JSON result and provenance records.

## API

- `POST /api/quenting/projects/{project_id}/results` — append an immutable artifact snapshot.
- `GET /api/quenting/projects/{project_id}/results` — list project artifacts without returning large payloads.
- `GET /api/quenting/results/{artifact_id}` — retrieve and verify one artifact's SHA-256 content digest.
- `GET /api/quenting/projects/{project_id}/results/export` — download a deterministic project bundle with all artifact snapshots and a bundle digest.
- `GET /quenting/results?project_id={id}` — open the project-aware workspace.

## Record contract

Each artifact stores schema version, artifact ID, project ID/name, title, artifact type, explicit evidence classification, summary, UTC creation timestamp, JSON data, JSON provenance and a SHA-256 content digest. Data and provenance must be finite JSON objects and are limited to 2 MiB combined. Unknown top-level fields are rejected. Artifacts are append-only; no edit or delete API is exposed.

Records are stored atomically in `<Studio data directory>/quenting-results/results.json`, separate from the Q11.1 project metadata registry. Project references are validated. Archived projects remain readable/exportable but cannot receive new artifacts.

## Evidence and integrity boundaries

- Classification is a caller declaration, not an independently authenticated fact.
- Provenance is retained as supplied; the workspace does not verify external source identity.
- SHA-256 detects accidental or unauthorized content changes when the expected digest is trusted; it is not a digital signature, trusted timestamp or external anchoring.
- Export bundles preserve artifact payloads and their individual digests. No hardware operation, cloud upload, external adapter call or production approval occurs.

## Acceptance

- Save and list project-scoped artifacts across a Studio restart.
- Require an explicit supported artifact type and evidence classification.
- Reject unknown fields, non-object JSON, non-finite values, oversized payloads, missing projects and writes to archived projects.
- Verify artifact digests on retrieval and provide a digest-protected project export.
- Expose the workspace as an interactive ninth Studio domain while preserving the eight Q11.2 workspaces.
- Keep simulation, user measurement, hardware observation, reference data and software validation visibly distinct.
- Preserve existing project lifecycle, circuit/layout workbench and Creative/TACTO routes.
