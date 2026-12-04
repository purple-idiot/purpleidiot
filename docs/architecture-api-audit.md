# Architecture and Public API Audit

Status: **in progress**. This document records the current architecture/API review and the remaining pre-release decisions. It is not a release approval.

## Scope

This audit checks Python package boundaries, public import surfaces, optional integrations, Creative production APIs, dependency metadata, documentation accuracy, and the Python 3.9–3.13 build/test workflow.

## Architecture boundary review

- `idiot.core` owns runtime, module, provider, configuration, and event contracts.
- `idiot.ai` and `idiot.frs` are separate built-in modules. The default runtime registers AI, Creative, and FRS modules; applications can construct a runtime without built-ins when they do not want those defaults.
- `idiot.creative` owns the creative project and production workflow. AI-assisted drafting is an integration, not a required Creative dependency.
- OpenTimelineIO is an optional extra. Importing `idiot.creative` must not require it to be installed or import its package.
- FFmpeg is an optional host executable. Importing the package must not probe for or launch it.
- DaVinci Resolve integration is a manual OTIO handoff only. The adapter must not launch Resolve, connect to its scripting API, execute generated scripts, or mutate an external project.
- Studio is an optional local FastAPI host. Its CLI binds to loopback; the host is not a remotely secured multi-user service.

## Public API review

The package exposes APIs through `idiot`, `idiot.core`, `idiot.ai`, `idiot.creative`, and `idiot.frs`; selected FRS contracts are also re-exported from `idiot`. Regression tests verify that declared `__all__` symbols exist, export lists contain no duplicates, and a fresh-process Creative import does not load OpenTimelineIO.

These checks establish export consistency and an optional-import boundary. They do not replace a human review of naming consistency, long-term signature stability, or whether every low-level implementation type should remain public. Those design decisions remain open.

The documented Creative production surface includes screenplay structure, continuity, scene breakdown/storyboards, media asset lifecycle, editing timelines, audio mix planning, audiovisual rendering, OTIO interchange, portable production packages, and the supported manual Resolve handoff. Workspace and Character Studio foundations provide project persistence and reviewable character-profile proposals/version history; they should not be represented as a finished generative image canvas or complete end-to-end film-production UI.

## Findings corrected

1. **README and roadmap alignment:** the README and roadmap describe the delivered M34 production integration scope and the deliberate deferral of direct Resolve scripting.
2. **Architecture serialization version:** the architecture document now identifies Creative project schema v9 and the loader's supported schema versions 1–9. See AUD-01 and [PR #140](https://github.com/purple-idiot/purpleidiot/pull/140).
3. **Creative production integration entry points:** the public API guide documents OTIO, portable packages, and the supported manual Resolve handoff.
4. **Detailed M34 closeout:** the roadmap records M34.5 as complete.

## Packaging and CI evidence

The current project metadata declares:

- Distribution name: `purple-idiot`; Python import namespace: `idiot`.
- Current version: `0.2.0`, with the alpha development-status classifier.
- Python requirement: `>=3.9`; CI matrix: Python 3.9, 3.10, 3.11, 3.12, and 3.13.
- No mandatory runtime dependencies.
- Optional extras: `otio` (OpenTimelineIO constrained to `>=0.18.1,<0.19`), `studio` (FastAPI, Uvicorn, and `opentelemetry-api>=1.44,<1.46` on Python 3.10+ for the currently supported FastAPI logging API), and `images` (Pillow for generated-image decoding/validation).
- Studio CLI entry point: `purple-idiot-studio`.

The current CI workflow builds both a wheel and source distribution, audits selected required package files and distribution metadata, installs the built wheel, installs the Studio test dependencies, Pillow, and OTIO integration, compiles the package, runs the unit test suite, and performs clean virtual-environment installation checks for the wheel, source distribution, OTIO extra, and images extra. It also uploads the built distributions as a workflow artifact. The clean wheel/sdist import smoke tests currently omit `idiot.frs`; the required-file audit does not assert the FRS or Studio package files or Studio static assets. Those omissions remain tracked as AUD-001.

This is materially stronger than the earlier initial audit. It provides automated evidence for the supported Python matrix and packaging/install checks. It does not establish that every optional integration has been exercised against all real external applications or that a release has been published.

## Remaining release-readiness decisions

- **Distribution-name availability:** the chosen name is `purple-idiot`, matching the product brand; keep the Python import namespace `idiot`. A definitive PyPI registry availability check is still required immediately before publication. Do not publish unless the name is confirmed available.
- **Public API design review:** review names, signatures, compatibility commitments, and the intended status of low-level public types. Existing tests verify declared exports exist and are unique; they do not make these design decisions.
- **Release policy:** decide whether the first public release remains alpha, establish versioning/changelog/release-note policy, and approve the release contents. Current metadata is version `0.2.0` and alpha.
- **Real integration acceptance:** define and run any required acceptance tests with actual FFmpeg, OTIO consumer applications, and DaVinci Resolve handoff workflows. The CI packaging checks and unit tests do not prove compatibility with every external production environment.
- **Documentation/product completeness:** continue the Creative and Studio end-to-end review. The current Studio host is a local authoring foundation, not a finished multi-user production application.

## Packaging gate

No package split, dependency reorganization, version bump, PyPI upload, or release tag is authorized by this audit. Packaging and publication remain gated on review of the remaining decisions above. A green CI run is necessary evidence, not release authorization.
