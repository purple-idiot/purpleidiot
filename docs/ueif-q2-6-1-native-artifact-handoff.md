# UEIF Q2.6.1 — Trusted Native Artifact Handoff

**Status:** Implemented in branch `ueif/q2-6-1-native-artifact-handoff`; CI verification pending.  
**Scope:** Host-side immutable artifact ingestion and selection for configured EDA adapters.

## Why this exists

The TACTO project snapshot and Quenting logical-netlist snapshot are domain payloads, not universal native EDA inputs. KiCad, KLayout, ngspice and OpenROAD need their own compatible native artifacts. Q2.6.1 adds a narrow handoff so a trusted host can attach actual bytes already owned by TACTO, Quenting or another approved source without accepting client-supplied filesystem paths.

## Host-only ingestion

The in-process host facade exposes:

```python
workspace.attach_native_artifact(
    project_id,
    artifact_id,
    media_type,
    content_bytes,
    suffix,
)
```

- `content_bytes` must be bytes supplied by trusted host code. The method does not open a path or interpret a client filename.
- `suffix` is restricted to lowercase alphanumeric/underscore characters, 1–16 characters.
- Each artifact is limited to 64 MiB; each project may reference at most 32 native artifacts.
- Only input-role artifacts can be attached through this method.
- IDs are immutable: reusing an ID for different content or metadata is rejected.
- Bytes are stored atomically under a SHA-256 content-addressed filename in the Studio EDA artifact store.
- The UEIF manifest records an `ArtifactRef` with media type, byte count, digest and a workspace-scoped URI.
- Reads and adapter resolution verify URI shape, workspace containment, symlink safety, byte count and SHA-256 digest.

The method is deliberately not exposed as an HTTP endpoint. The normal Studio API does not accept local paths, arbitrary URLs or raw artifact locations.

## Trusted adapter resolver

Provider adapters already require a host-supplied `artifact_resolver` callable. Configure it with the store's `resolve_native_artifact_path` method (or an equivalent trusted resolver). The resolver accepts an `ArtifactRef`, verifies the content-addressed object, and returns its local path. The provider adapter remains responsible for its own native format validation and execution constraints.

The resolver must be bound to the same EDA workspace root used by Studio. It must not accept arbitrary client paths or URLs. Do not use a resolver that simply returns `artifact.location` or trusts a path from request options.

## Selecting artifacts for a UEIF operation

The existing validation and job submission routes accept an optional `artifact_ids` list:

- `POST /api/eda/projects/{project_id}/validate`
- `POST /api/eda/projects/{project_id}/jobs`

Example request body:

```json
{
  "adapter_id": "host-configured-adapter",
  "operation": "drc",
  "artifact_ids": ["board-revision-a"]
}
```

The identifiers must already exist in that project's manifest. The server resolves them to stored `ArtifactRef` records, verifies every byte sequence and checks every media type against the selected adapter's declared input formats. Multiple artifacts can be selected in a stable caller-specified order for providers such as OpenROAD that require multiple inputs. If `artifact_ids` is omitted, the existing domain-payload behavior is preserved for backward compatibility.

No filesystem path, URI, executable, script, provider credential or adapter selection override is accepted through `artifact_ids`.

## Current implementation boundary

- Native artifact storage, manifest attachment, digest verification, restart persistence, safe suffix validation, host resolver and explicit artifact selection are implemented.
- Existing KiCad, KLayout, ngspice and OpenROAD adapters already use trusted host-supplied artifact resolvers; this change supplies a verified resolver target.
- The TACTO bridge still snapshots Product JSON. A trusted TACTO host integration must obtain the actual native bytes from its own authoritative store and attach them to the corresponding immutable UEIF project.
- The Quenting bridge still exports a logically validated netlist. A trusted Quenting integration must separately supply actual physical/native artifacts when a provider requires them.
- This implementation does not synthesize native files, infer a PDK, generate constraints, or claim a real-tool run. Live-tool smoke evidence remains a separate Q2.6 acceptance item.

## Acceptance tests

The Studio EDA tests cover host-side attachment, SHA-256 identity, resolver path bytes, multi-artifact request selection, unsupported path-like identifiers, unsafe suffix rejection, immutable ID reuse, and restart persistence. CI verifies software behavior; it does not replace real provider execution.
