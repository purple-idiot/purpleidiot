# Q11.5 — Adapter Management and Integrated Release Gate

## Scope

Q11.5 adds a local Studio workspace for registering provider-neutral adapter metadata, reviewing declared capabilities and permissions, changing an adapter's administrative state, and explicitly selecting one configured adapter. It adds a fail-closed local completeness gate for the selected adapter and API/UI integration tests.

## Adapter inventory

Adapter records are stored atomically in `<Studio data directory>/quenting-adapters/adapters.json`. Each record contains a stable adapter ID, display name, kind, version, optional package label, operator-declared state, capabilities, explicit operation permissions, optional opaque credential reference and timestamps. Unknown fields are rejected. Credential material is never accepted or stored.

States are `offline`, `configured`, `blocked` and `disabled`. These are administrative declarations, not verified provider connectivity. Only a record explicitly marked `configured` can be selected. Selection is explicit and persisted; there is no automatic provider fallback.

Permissions are allowlisted operation names: `discover`, `read_status`, `submit_job`, `cancel_job`, `read_results`, `export_evidence` and `layout_export`. The registry stores grants as metadata only; it does not authorize or execute a provider operation. Host-side Q8.5 credential policy remains the separate security boundary.

## API and UI

- `GET /api/quenting/adapters` — list adapter records and current selection.
- `POST /api/quenting/adapters` — register metadata.
- `GET /api/quenting/adapters/{adapter_id}` — inspect one record.
- `PATCH /api/quenting/adapters/{adapter_id}` — update display name, state, capabilities, permissions or opaque credential reference.
- `POST /api/quenting/adapters/{adapter_id}/select` — explicitly select a configured adapter.
- `DELETE /api/quenting/adapters/selection` — clear selection.
- `GET /api/quenting/release-gate` — report local adapter inventory, selection, state and permission completeness.
- `GET /quenting/adapters` — open the accessible Adapter Management workspace.

## Integrated release gate

The local gate reports `blocked` until a configured adapter is explicitly selected and has at least one explicit operation permission. Once these metadata checks pass, it reports `ready_for_operator_review`, not production-ready or physically connected. The optional opaque credential reference is informational and is not a universal requirement for offline/local adapters.

The acceptance gate also requires the repository's Python 3.9–3.13 build/test matrix, all five MPS optional-extra jobs, focused API/store tests and packaged UI asset/accessibility-structure tests to pass. No release is marked verified until post-merge CI and tracker deployment succeed.

## Security, accessibility and boundaries

- Raw credentials and unknown secret-bearing fields are rejected; only opaque credential references may be recorded.
- No dynamic plugin import, entry-point loading, credential resolution, provider discovery, network connection, instrument operation or job dispatch is performed.
- Adapter state is operator-declared metadata; `configured` does not mean online or authenticated.
- UI controls use associated labels, native form controls, status regions and keyboard-operable buttons.
- Existing Q8.5 host-managed credential grants, secret resolver and audit facilities are not bypassed or replaced.
- The local release gate is a completeness checklist, not a security certification, authorization engine, hardware qualification or production approval.
