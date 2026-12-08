# UEIF Q1.7 — TACTO and Quenting Domain Bridges

Status: Complete; merged in [PR #301](https://github.com/purple-idiot/purpleidiot/pull/301).
Prerequisites: Q1.1–Q1.6 merged.
Packages:
- `src/idiot/tacto/ueif.py`
- `src/idiot/quenting/ueif.py`

## Purpose

Q1.7 connects the two existing engineering domains to the shared UEIF envelope without merging their design models or changing their established workflows.

These are domain translation bridges, not external CAD/EDA provider implementations. They create neutral project and request records that a host can pass to the Q1.4 adapter registry and Q1.5 job service.

## TACTO bridge

Import `idiot.tacto.ueif` explicitly to use:

- `serialize_tacto_product_document(product)` returns canonical UTF-8 JSON bytes for host-controlled storage
- `build_tacto_project_manifest(product, payload_ref, ...)`
- `build_tacto_eda_request(manifest, request_id, operation, ...)`

The bridge uses the TACTO product ID/name, canonical digest of the validated product document, latest recorded product revision (or the explicit label `unrevised`), and product metadata. The host supplies the payload reference and any artifact references. The bridge does not write a workspace file or invent a payload URI.

## Quenting bridge

Import `idiot.quenting.ueif` explicitly to use:

- `serialize_quenting_netlist(netlist)` returns canonical UTF-8 JSON bytes after logical validation
- `build_quenting_project_manifest(netlist, project_id, design_id, design_revision, payload_ref, ...)`
- `build_quenting_eda_request(manifest, request_id, operation, ...)`

The bridge validates the existing Quenting logical netlist, binds its existing deterministic digest, and records the logical-connectivity-only validation scope. The host supplies project/design identity, revision, payload reference and artifacts.

The bridge does not infer a PDK, create physical geometry, run DRC/LVS, invoke a solver, or claim foundry sign-off.

## Independence and compatibility

- Neither bridge is imported by the default TACTO or Quenting package initializer.
- TACTO imports only UEIF neutral contracts; Quenting imports only UEIF neutral contracts.
- TACTO and Quenting do not import one another.
- Existing TACTO models/workspaces and Quenting Q7 public APIs, schemas, digests and execution boundaries remain unchanged.
- No universal component, schematic, net, geometry, PDK or BOM schema is introduced.
- No external tool is selected or executed by either bridge.

## Q1.7 acceptance criteria

1. TACTO Product records produce a neutral manifest with a stable product digest and explicit revision semantics.
2. Quenting Netlist records produce a neutral manifest only after logical connectivity validation.
3. Both bridges build requests only from manifests owned by their respective domains.
4. Host-supplied payload references and artifact references are preserved; no storage URI is invented.
5. Default domain package imports do not activate the UEIF bridge.
6. Existing TACTO tests and Quenting Q7 regression tests pass unchanged.
7. Python 3.9–3.13 and MPS optional-extra CI pass.

## Post-Q1.7 boundary

Completing Q1.7 delivers the first shared integration path. It does not mean Purple Idiot contains a CAD engine or a bundled EDA vendor tool. Hosts still select and configure actual external providers through the UEIF adapter registry.
