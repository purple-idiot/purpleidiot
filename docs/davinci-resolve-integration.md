# M34.4.1 DaVinci Resolve Application Adapter — Design Contract

Status: M34.4.1 design, M34.4.2 adapter implementation, M34.4.3 safety/regression review, M34.4.4 direct-scripting evaluation, and M34.5 integration closeout complete.

## 1. Target and intent

The first application-specific production integration is **DaVinci Resolve**. The adapter connects Purple Idiot Creative to Resolve while keeping Creative's project model canonical and preserving the existing OTIO interchange and portable-package contracts.

The initial deliverable is a safe, provider-neutral Python adapter around Resolve's documented OpenTimelineIO handoff. Direct Resolve scripting is an optional enhancement, not a prerequisite for the adapter or the default Purple Idiot installation.

## 2. Verified application boundaries

Resolve supports OpenTimelineIO timeline import/export. Blackmagic Design's Resolve 18.5 New Features Guide documents both `.otio` (timeline metadata with external media references) and `.otioz` (timeline plus bundled media), including the File > Import/Export > Timeline workflows:
- https://documents.blackmagicdesign.com/SupportNotes/DaVinci_Resolve_18.5_New_Features_Guide.pdf

Purple Idiot already creates a portable directory package containing `timeline.otio`, `manifest.json`, and checksum-verified media files. The adapter will use this package and will not create a competing package format.

Resolve's scripting and Workflow Integration APIs are separately documented by Blackmagic Design in the application Developer documentation. Workflow Integration plugins are described as Studio-only in Blackmagic's Resolve manual. Therefore:
- Do not make Electron Workflow Integration a baseline requirement.
- Do not assume scripting API access or edition parity.
- Treat scripting as a separately detected capability and fail with a clear diagnostic when unavailable.
- Do not infer Resolve installation, edition, or scripting permissions from operating system paths alone.

Reference: https://www.blackmagicdesign.com/support/family/davinci-resolve-and-fusion

## 3. Adapter responsibilities

The Resolve adapter may:
- Report deterministic capabilities and detected prerequisites.
- Validate a completed Purple Idiot production package before handoff.
- Prepare an explicit handoff result containing the package directory and `.otio` timeline path.
- Optionally generate a user-invoked Resolve script or invoke an already-authorized scripting bridge in a later implementation stage.
- Parse an exported Resolve `.otio` timeline through the existing `OpenTimelineIOAdapter` and return a proposed Creative sequence for host review.

The adapter must not:
- Launch Resolve automatically.
- Execute arbitrary shell commands or generated code.
- silently import, overwrite, or mutate an external Resolve project.
- silently apply an imported timeline to a Creative project.
- assume Resolve is installed or available on the machine running Purple Idiot.
- bypass package checksum verification or media path confinement.

## 4. Initial workflow

### Purple Idiot → Resolve

1. Host explicitly requests a handoff for a selected project and sequence.
2. Existing `create_production_package` creates a new portable package.
3. Adapter verifies the package with `verify_production_package`.
4. Adapter returns the exact package path, `timeline.otio` path, and a user-facing instruction to import the timeline in Resolve.
5. User opens Resolve and imports the OTIO timeline. The adapter does not launch Resolve or alter a project.

### Resolve → Purple Idiot

1. User exports a timeline from Resolve as `.otio` and supplies the file to the host.
2. Adapter reads it through `OpenTimelineIOAdapter`.
3. Foreign media references require an explicit asset resolver; no implicit filesystem scan or media import is allowed.
4. The result is a proposed sequence plus structured unsupported-feature diagnostics.
5. The host validates and explicitly accepts the proposed import before project mutation.

## 5. Fidelity and safety

- Preserve exact Purple Idiot rational timing and stable IDs where its namespaced metadata survives the Resolve round trip.
- Resolve may rewrite or omit application metadata; missing Purple Idiot metadata must not be guessed. Use the existing OTIO fallback frame-rate and asset-resolver contracts.
- Treat Resolve effects, grades, transitions, Fusion compositions, titles, retiming, keyframes, markers, and other app-specific data as unsupported unless proven by tests. Report losses; never claim they round-trip.
- Package-relative media references remain confined to the verified package.
- Reject unsafe paths, missing media, malformed OTIO, duplicate/conflicting IDs, and unsupported timeline structures before import.
- No credentials, network access, upload, or external project write is part of M34.4's initial scope.

## 6. Capability model

The adapter's capability report must distinguish:
- `otio_handoff`: available when the OTIO dependency and package are valid; does not require Resolve to be installed.
- `resolve_detected`: informational only; detection must not be treated as proof of scripting availability.
- `resolve_scripting`: optional and only true after a safe, explicit probe confirms a usable scripting connection.
- `workflow_integration`: out of scope for the baseline and separately edition-gated.

Capability detection must be side-effect-free. A probe must not launch the application, change preferences, enable network scripting, or contact a remote host.

## 7. Implementation sequence

- M34.4.1: this target-specific design contract — selected.
- M34.4.2: optional Resolve adapter contracts, capability report, verified package handoff, and OTIO import proposal — complete.
- M34.4.3: package-boundary, symlink, capability-validation, and no-side-effect regression review — complete.
- M34.4.4: direct-scripting evaluation — complete; decision: defer implementation and retain manual OTIO handoff as the supported baseline.
- M34.5: end-to-end production-package/OTIO handoff regression, documentation, Python 3.9–3.13 CI, and integration closeout — complete.

## 8. Acceptance criteria

- Importing `idiot.creative` never imports a Resolve SDK or probes for Resolve.
- The default package install remains dependency-light; OTIO remains optional.
- A valid portable package produces a deterministic handoff result without launching Resolve.
- Invalid or tampered packages are rejected before handoff.
- Resolve-exported OTIO is parsed through the existing adapter and returned as a proposal, not applied automatically.
- Foreign media requires an explicit resolver.
- Unsupported or lost features are surfaced; no silent data loss.
- Tests run on Python 3.9–3.13 without requiring Resolve to be installed.

## 9. M34.4.2 adapter surface

The optional `DaVinciResolveAdapter` is exposed from `idiot.creative` and provides:

- `capabilities(...)`: a deterministic report for OTIO availability and host-supplied Resolve detection/scripting state. It does not inspect installation paths, import the Resolve SDK, connect to Resolve, or alter preferences. Unknown Resolve state remains `None`.
- `prepare_handoff(package_directory)`: verifies the existing portable package and returns its canonical package directory and confined `timeline.otio` path with manual import instructions. It does not launch Resolve.
- `propose_import(timeline_path, ...)`: accepts a regular `.otio` file, delegates parsing and media resolution to `OpenTimelineIOAdapter`, and returns a `ResolveImportProposal`. The host must review and explicitly apply the proposed sequence.

Public result types are `ResolveCapabilities`, `ResolveHandoff`, and `ResolveImportProposal`; `ResolveIntegrationError` reports invalid handoff/import paths. The adapter imports no Resolve SDK and introduces no new runtime dependency.


## 10. M34.4.3 safety and regression review

The regression suite explicitly covers invalid capability values, symlink rejection before OTIO parsing, inaccessible/missing timeline paths, and rejection of a verified-package handoff whose timeline resolves outside the package root. Existing checks continue to verify that core Creative import does not load the Resolve SDK or OpenTimelineIO, Resolve detection is host-supplied, and handoff/import proposals do not launch or mutate an external application or Creative project.

The baseline remains manual OTIO handoff only. Direct Resolve scripting is not enabled by this milestone.


## 11. M34.4.4 direct-scripting evaluation and decision

**Status: complete — direct scripting deferred.** The supported Resolve integration remains the explicit, manual OTIO handoff in both directions.

The evaluation considered whether Purple Idiot should connect to Resolve's scripting API or generate/invoke Resolve-side scripts as part of this milestone. That would add a second integration path beyond the already implemented OTIO interchange, with behavior dependent on the installed Resolve edition, host configuration, scripting permissions, application availability, and a live Resolve process. Those prerequisites cannot be established or exercised reliably in the project's Resolve-independent Python 3.9–3.13 CI matrix.

Implementing a nominal scripting wrapper without a reproducible integration test would overstate support and weaken the current deterministic, side-effect-free contract. It could also encourage implicit application connection, launch, preference changes, or project mutation. The expected benefit does not justify those risks at this stage.

Accordingly:

- Do not add a Resolve SDK dependency, scripting bridge, generated executable script, automatic launch, remote scripting connection, or preference modification in M34.
- Keep resolve_scripting informational and host-supplied; do not claim scripting is available unless a future, separately reviewed probe can establish it safely.
- Continue to support verified portable-package handoff and user-directed OTIO import/export.
- Keep external project changes and application execution outside the adapter's default behavior.
- Reconsider scripting only when there is a concrete user workflow that materially benefits, a supported and documented Resolve edition/configuration matrix, and a safe integration-test strategy that does not make Resolve mandatory for core CI.

This is a deliberate scope decision, not a claim that Resolve scripting is impossible. It preserves a useful integration that is testable without installing or launching Resolve.


## 12. M34.5 end-to-end workflow and validation

The integrated, supported Purple Idiot workflow is:

1. The host selects a Creative project and sequence and supplies the registered asset storage providers.
2. `create_production_package(...)` writes a portable directory containing `timeline.otio`, `manifest.json`, and copied media files with SHA-256 checksums and confined relative paths.
3. `verify_production_package(...)` validates the package before it is exposed for handoff.
4. `DaVinciResolveAdapter.prepare_handoff(...)` returns the verified package directory, timeline path, and instructions for the user to import the OTIO timeline in Resolve.
5. When the user later supplies an OTIO timeline, `propose_import(...)` parses it through the existing OTIO adapter and returns a proposal. Foreign media must be mapped through an explicit asset resolver; the host reviews and explicitly applies the proposal.

The M34.5 integration regression exercises package creation, verification, handoff preparation, package-relative media resolution, import-proposal construction, rational timeline values, and source-project immutability in one test. CI runs this alongside the full suite on Python 3.9–3.13 with the optional OpenTimelineIO dependency installed.

This automated test validates Purple Idiot's integration boundary; it does not launch or automate DaVinci Resolve. The actual editor import/export operation remains manual, and editor-specific effects, grades, titles, retiming, and other unsupported metadata are not promised to round-trip. See the M34.4.4 decision record for why direct scripting remains deferred.
