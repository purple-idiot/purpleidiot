# M34 Production Integrations — Design Contract

Status: M34.1 architecture, M34.2 OTIO interchange, and M34.3 portable media package and integrity verification are complete. M34.4.1 design, M34.4.2 adapter implementation, and M34.4.3 safety/regression review and M34.4.4 direct-scripting evaluation and M34.5 integration closeout are complete. M33 Audio Production is complete.

## 1. Goal

Connect Purple Idiot's Creative production model to external editorial, audio, and media-production tools without coupling the core Creative module to a specific application, operating system, vendor SDK, or network service.

M34 provides explicit import/export and handoff boundaries. Purple Idiot remains the source of truth for its project, assets, rational-time sequence, and non-destructive edits. An integration translates or packages those records for another tool; it does not silently rewrite the source project.

## 2. Integration categories

M34 separates integrations into two layers:

1. **Interchange adapters** translate a Creative project/sequence to or from a documented, vendor-neutral interchange format. These adapters must be independently testable without launching an external application.
2. **Application adapters** add application-specific handoff, scripting, launch, or status behavior on top of a supported interchange contract. They are optional and must never be required to import the Creative module.

The first interchange target is OpenTimelineIO (OTIO), because it provides a timeline-oriented bridge across editorial tools without making any one editor the framework's owner. M34.2 validated the OTIO schema and optional Python library compatibility; the supported version range is constrained in the optional dependency extra. DaVinci Resolve was selected as the first application adapter in M34.4.

## 3. Adapter contract

An integration adapter must declare:
- Stable adapter ID and display name.
- Adapter category (interchange or application).
- Supported operations (import, export, package, launch, status, or other explicit actions).
- Supported media types, timeline features, and format/schema versions.
- Optional dependency and host-application requirements.
- A deterministic capability report.

Adapters must accept immutable input snapshots and return typed results. They must not receive or retain a mutable CreativeProject reference for background work. Import operations produce a proposed result that is validated before the host applies it to a project. Export operations do not mutate the source project.

Capability checks must happen before execution. Unsupported fields must be reported as structured issues; adapters must not silently discard unsupported tracks, clips, effects, timing, or metadata.

## 4. Timeline and metadata interoperability

Creative uses rational seconds and stable IDs. Interchange conversion must preserve exact rational values wherever the target format permits. If a target requires a different time representation, conversion must be explicit, bounded, and accompanied by a precision/loss report.

The first interchange scope covers:
- Sequence frame rate and duration.
- Ordered video and audio tracks.
- Clip source ranges and timeline placement.
- Stable project, sequence, track, clip, and asset IDs in namespaced metadata.
- Audio mute, gain, pan, and fades when the target schema supports them; otherwise retain them in a versioned Purple Idiot sidecar and report the target limitation.
- Asset references using relative paths in a staged package, never machine-specific absolute paths in project JSON.

Unsupported transitions, effects, automation, color grading, subtitles, nested sequences, and application-specific metadata must be reported, not approximated silently. A round-trip report must distinguish preserved, transformed, omitted, and unsupported features.

## 5. Portable media package and asset handoff

M34.3 defines a portable directory package containing:
- An interchange timeline document.
- A versioned Purple Idiot sidecar manifest.
- Referenced media files, copied or linked only under an explicit host policy.
- Relative asset paths, stable asset IDs, MIME/category, byte size, and SHA-256 checksums.
- A package-level summary of capabilities and known fidelity limitations.

Package creation must be deterministic for the same project snapshot and source bytes. The default is copy-to-package so the handoff is portable; link mode is opt-in and must clearly identify that the package depends on external files. No credentials, signed URLs, access tokens, private local paths, or embedded secrets may enter the manifest.

The package writer must confine writes to the selected destination directory, reject path traversal and unsafe archive entries, and avoid following symlinks outside the destination. Import must verify manifest paths and checksums before making assets available to the project.

## 6. Optional dependencies and execution policy

The Creative core and default Purple Idiot install remain dependency-light. OTIO and any application SDK are optional extras or separately installed adapters. Importing `idiot.creative` must not import an optional integration library or probe for installed applications.

Application execution is always explicit. No adapter may silently launch an editor, execute a shell command, contact a remote service, upload media, or modify an external project. Any future launch/automation capability must expose its intended command/action, validate paths and arguments, use a non-shell process API, and require a host-level opt-in.

## 7. Import safety and conflict handling

Import is a staged transaction:
1. Parse the interchange document with size/depth bounds.
2. Validate schema version, identifiers, paths, asset references, and timeline values.
3. Verify package file checksums where available.
4. Produce a preview/diff and structured issue report.
5. Apply only after the host explicitly accepts the import.

Existing project assets and sequences are not overwritten implicitly. Conflicting IDs are remapped deterministically or rejected according to an explicit import policy. Unknown extension metadata is preserved in a namespaced opaque field when safe; it is never interpreted as executable instructions.

## 8. Delivery plan

- M34.1: integration architecture, adapter capabilities, interchange fidelity, package safety, and import conflict policy — complete.
- M34.2: OTIO interchange adapter for Creative sequence import/export, optional dependency boundary, and loss reporting — complete.
- M34.3: portable media package, sidecar manifest, checksum verification, and confined asset handoff — complete.
- M34.4: DaVinci Resolve application adapter — complete.
  - M34.4.1 target selection and Resolve-specific integration design contract — complete.
  - M34.4.2 optional adapter, package handoff, and OTIO import proposal — complete.
  - M34.4.3 safety, capability, package-boundary, symlink, and no-side-effect regression review — complete.
  - M34.4.4 direct-scripting evaluation — complete; implementation deferred, manual OTIO remains the supported baseline.
- M34.5: integration documentation, end-to-end production-package/OTIO handoff regression, Python 3.9–3.13 CI, and roadmap closeout — complete.

Each stage is independently reviewed and merged. M34 is complete only when an external-tool handoff can be round-tripped or its documented losses are explicitly reported, with source-project integrity preserved.

## 9. Non-goals

- Replacing Creative as the canonical project model.
- Embedding a full non-linear editor, DAW, compositor, or DCC application.
- Mandatory OTIO, vendor SDK, editor, or operating-system dependency.
- Unattended desktop control, remote uploads, cloud collaboration, or account authentication.
- Automatic destructive synchronization or overwriting external projects.
- Silently approximating unsupported effects, transitions, timing, or metadata.

 
## 10. M34.2 OpenTimelineIO adapter

The optional `OpenTimelineIOAdapter` exports and imports Creative edit sequences as OTIO timelines. The adapter is lazy-loaded: importing `idiot.creative` does not import OpenTimelineIO. Install the `otio` extra to use it. The initial compatibility target is OpenTimelineIO 0.18.1; the optional dependency is constrained to the 0.18 release line and is installed in the Python 3.9–3.13 CI matrix.

Creative rational seconds and stable IDs are retained in the `purple_idiot` metadata namespace, because OTIO's in-memory time values are floating-point rational-time pairs. Audio overlaps on one Creative track are represented as deterministic OTIO lanes carrying the same source track ID; import merges those lanes back into one Creative audio track. Empty gaps are represented explicitly. Media is referenced, not embedded: the default reference is a `purple-idot://asset/<id>` URI, and callers may supply safe relative paths. Importing foreign OTIO media requires an explicit asset resolver.

The adapter supports sequence frame rate, video/audio tracks, clip source ranges and placement, asset IDs, clip/track IDs, gain, pan, mute, and fades through namespaced metadata. It rejects unsupported track items such as transitions rather than silently dropping them. File read/write uses OTIO's standard adapters; M34.3 will add portable media packaging and relative-reference resolution.

 
## 11. M34.3 portable media package

M34.3 implements a portable directory package rather than a machine-specific project dump or archive. The package contains `timeline.otio`, a deterministic `manifest.json`, and copied media under `media/`. Every timeline media reference is a relative path inside the package. The manifest records stable asset IDs, display names, categories, MIME types, byte sizes, and SHA-256 digests; storage provider IDs, opaque storage keys, and source filesystem paths are deliberately excluded.

Package creation requires the exact project asset storage providers and copies referenced assets only. It verifies stored size/checksum metadata when available, writes into a temporary sibling directory, and renames the completed package into a destination that must not already exist. Verification checks the manifest schema, safe relative paths, absence of symlink traversal, regular-file status, byte sizes, and SHA-256 checksums before exposing package paths to the caller. Verification does not mutate a Creative project; the host controls any later asset import or project merge.


## 12. M34.4.1 DaVinci Resolve application adapter

DaVinci Resolve is the first application-specific target. The baseline integration is a safe OTIO handoff built on the existing portable production package; Resolve remains optional and is never launched automatically. The adapter will return a verified package and timeline path for the user to import in Resolve. The reverse path accepts a user-exported OTIO timeline, resolves foreign media only through an explicit resolver, and returns a proposed Creative sequence for host review. Direct Resolve scripting is a separately detected optional capability; Workflow Integration plugins are not a baseline requirement. See `docs/davinci-resolve-integration.md` for the full boundary, safety rules, capability model, and acceptance criteria.

## 13. M34.4.2 Resolve adapter implementation

The optional `DaVinciResolveAdapter` exposes a side-effect-free capability report, verified portable-package handoff, and OTIO import proposal. Host-provided Resolve detection values remain explicitly optional; the adapter does not inspect machine paths, connect to Resolve, launch the application, or import its SDK. The import proposal delegates to the existing `OpenTimelineIOAdapter`, including explicit foreign-media resolution, and never mutates a Creative project. See `docs/davinci-resolve-integration.md` for the public API and safety contract.


## 14. M34.4.3 Resolve safety and regression review

The Resolve adapter regression suite covers host-supplied capability values, invalid capability types, verified-package path confinement, symlink rejection before parser invocation, inaccessible input paths, and fresh-process import isolation. The baseline adapter remains non-launching and non-mutating; it returns a proposal for the host to review and apply explicitly.


## 15. M34.4.4 direct-scripting decision

M34.4.4 evaluated direct Resolve scripting and deliberately deferred implementation. The current OTIO workflow provides deterministic, testable import/export and portable-media handoff without requiring Resolve to be installed or running. A scripting path would depend on Resolve edition, host preferences and permissions, application availability, and a live process; these cannot be validated in the Resolve-independent Python 3.9–3.13 CI matrix.

No scripting SDK, generated script, automatic launch, remote connection, or preference mutation is added. The existing host-supplied scripting capability field remains informational and does not imply that scripting has been tested or enabled. Revisit only with a concrete workflow benefit, a documented supported configuration matrix, and a safe test strategy. See docs/davinci-resolve-integration.md for the full decision record.


## 16. M34.5 end-to-end production integration and closeout

M34.5 closes the first production-integration milestone with a CI-covered end-to-end regression that creates a Creative project with video and audio assets, builds a portable production package, verifies the package, prepares the DaVinci Resolve manual OTIO handoff, and reads the packaged timeline back as a reviewable import proposal. The test resolves package-relative media references through an explicit asset resolver, checks sequence identity, frame rate, track types, asset IDs, and rational timeline placement, and confirms the source project serialization is unchanged.

The automated test exercises Purple Idiot's package and adapter boundaries; it does not launch or control DaVinci Resolve. Actual editor import/export remains a user-driven operation and Resolve-specific feature fidelity is not claimed beyond the documented OTIO contract. The existing CI workflow installs the optional OpenTimelineIO dependency and runs the complete test suite on Python 3.9–3.13. All five versions passed for the M34.5 pull request.

M34 is complete. The supported baseline is provider-neutral OTIO interchange, checksum-verified portable media packaging, and a non-launching/non-mutating Resolve handoff adapter. Direct scripting remains deliberately deferred.
