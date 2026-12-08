# UEIF Q2.3 — Explicit Adapter Configuration and Request Validation

Status: Complete; merged in [PR #306](https://github.com/purple-idiot/purpleidiot/pull/306).
Prerequisite: Q2.1 architecture and Q2.2 workbench onboarding merged.
Branch: `ueif/q2-3-adapter-configuration`.

## Objective

Make host-configured EDA adapters visible and selectable in the shared Studio workbench. Validate a user's explicit project/adapter/operation/format selection against declared capabilities and the adapter's own validation method, without submitting work to an external provider.

## Trusted adapter configuration

- Studio hosts pass constructed adapter instances through `create_app(..., eda_adapters=(...))`.
- The EDA workspace registers those instances in the existing UEIF `AdapterRegistry`.
- Adapter code is trusted host code, not user-supplied browser input.
- The UI cannot install packages, import module names, provide executable paths, or register arbitrary adapter objects.
- Configured adapter instances are process-local and must be supplied again on host restart. Q2.3 does not persist executable objects or credentials.
- The empty/default configuration exposes an empty tool list and does not select a fallback adapter.

## Capability discovery and selection

The workbench reads `GET /api/eda/tools`, which returns a browser-safe capability projection: adapter/tool IDs and versions, supported operations, and input/output formats. Adapter metadata and arbitrary provider configuration are not exposed.

The user must explicitly select:
- An onboarded UEIF project.
- A configured adapter.
- An operation declared by that adapter.
- An optional output format declared by that adapter.
- A JSON object of bounded request options.

The workbench does not automatically choose the first or "best" adapter. A capability match is not a recommendation or guarantee of physical tool suitability.

## Request validation API

`POST /api/eda/projects/{project_id}/validate` accepts only `adapter_id`, `operation`, optional `output_format`, and `options`.

The Studio service:
1. Resolves the selected project and explicitly registered adapter.
2. Confirms operation and project input media type against the adapter's declared capabilities.
3. Confirms an optional output format against declared output formats.
4. Rejects unknown fields, reserved UEIF option keys, non-JSON/non-finite options and options larger than 64 KiB.
5. Builds an immutable `EDARequest` with the project `DesignRef` and reserved `ueif_input_format`, `ueif_output_format`, and opaque `ueif_payload_ref` context in request options.
6. Calls only `adapter.validate(request)`.
7. Returns the request digest and `submitted: false` on success.

Adapter validation exceptions are normalized to bounded provider-neutral errors. Unknown adapter and project identities return not-found responses. Capability mismatches and invalid requests return client errors.

## Execution boundary

Q2.3 does not call `adapter.submit`, `status`, or `cancel`. It creates no job, starts no subprocess, invokes no external CAD tool and performs no provider network access. Submission and lifecycle management remain a later milestone.

## Acceptance criteria

1. Default Studio exposes no adapters and makes no implicit selection.
2. Trusted host-supplied adapter instances register through the app factory.
3. Duplicate adapter IDs fail closed unless host code explicitly opts into replacement.
4. Tool listing is deterministic and excludes adapter metadata/provider configuration.
5. User-selected adapter, operation and formats are checked against declared capabilities.
6. Adapter-specific validation runs only after capability checks and receives a digestible UEIF request.
7. Unknown adapter/project, unsupported operation/format, reserved options and oversized options are rejected.
8. Successful validation explicitly reports that no job was submitted.
9. UI and API tests plus Python 3.9–3.13 and MPS CI pass.
