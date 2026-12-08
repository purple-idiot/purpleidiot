# UEIF Q2.5.3 — KiCad IPC-First Adapter

Status: Initial adapter implementation in progress. Fake-client and fake-CLI tests are included; no real KiCad installation is available in hosted CI.

## Scope

The first KiCad adapter adds a provider-specific implementation behind the existing UEIF EDAAdapter contract. It does not change the neutral core or make KiCad a mandatory dependency.

Implemented operations:

- board.inspect — read-only board inventory through the KiCad IPC API.
- board.export_gerbers — Gerber export through the IPC API.
- schematic.export_netlist — schematic netlist export through the IPC API.
- board.drc — fixed-argument kicad-cli fallback when a trusted CLI path is configured.
- schematic.erc — fixed-argument kicad-cli fallback when a trusted CLI path is configured.

The adapter advertises DRC/ERC only when the host supplies a CLI executable path. It does not claim that DRC/ERC are IPC operations.

## Version and API boundary

The adapter uses the official kicad-python package, which wraps KiCad's Protobuf/NNG IPC API. The adapter imports it lazily, and the optional dependency is installed with the kicad extra. The default factory starts a headless KiCad session and therefore targets KiCad 11's headless API-server support.

KiCad 9 and 10 IPC support is GUI-session based and limited to PCB Editor plugins; headless API-server support and Schematic Editor IPC support are KiCad 11 additions. Hosts that need a live GUI connection can supply a trusted client_factory, but must only advertise operations supported by their installed KiCad version.

The legacy SWIG pcbnew bindings are not used. They are deprecated from KiCad 9 and removed in KiCad 11.

## Trust and execution model

- Adapter registration is explicit; no provider discovery, installation, or import-by-string.
- artifact_resolver and client_factory are trusted host callbacks, never request fields.
- CLI path is fixed at adapter construction; request options cannot choose executables, flags, environment variables, or filesystem paths.
- CLI calls use a fixed argv list and shell=False.
- Only one native KiCad input artifact is accepted per operation, with an operation-specific extension and media type.
- Input symlinks are rejected.
- Outputs are written under the trusted output_root, checked for symlinks and workspace escape, bounded by file-count and aggregate-size limits, and digest-bound as UEIF ArtifactRefs.
- Artifact reads re-check size and SHA-256.
- CLI validation reports are retained even when KiCad returns a non-zero exit code for design violations; a missing report is an execution failure.
- IPC and CLI calls are synchronous in this first adapter. Cancellation is not claimed; cancel returns false.
- Provider results describe the exact input request and are not fabrication sign-off or independent verification.

## Tests and limitations

The tests use a fake IPC client and fake CLI runner. They cover board inspection, artifact integrity, fixed CLI argv, violation exit-code handling, missing reports, unsupported capabilities, native file constraints, symlink rejection, and timeout behavior.

No real KiCad binary or editor is run in GitHub Actions. A host with KiCad 11 and representative .kicad_pcb/.kicad_sch projects must run the real-tool smoke tests before the adapter is marked production-ready. KiCad CLI report formats and API coverage must be validated against each supported KiCad release.

## References

- KiCad IPC API: https://dev-docs.kicad.org/en/apis-and-binding/ipc-api/
- KiCad add-on developer limitations and version support: https://dev-docs.kicad.org/en/apis-and-binding/ipc-api/for-addon-developers/
- Official kicad-python API reference: https://docs.kicad.org/kicad-python/
- Official kicad-python package: https://pypi.org/project/kicad-python/
