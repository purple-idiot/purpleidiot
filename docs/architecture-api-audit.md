# Final Architecture and Public API Audit

Status: initial audit findings recorded; release-readiness review remains in progress.

## Scope

This audit checks the Python package boundaries, public import surfaces, optional integrations, Creative production API, dependency metadata, documentation accuracy, and the existing Python 3.9–3.13 build/test workflow. It is a pre-packaging review, not a release or publication authorization.

## Architecture boundary review

- `idiot.core` owns runtime, module, provider, configuration, and event contracts.
- `idiot.ai` is a separate built-in module and remains optional at runtime when callers construct a runtime without built-ins.
- `idiot.creative` owns the creative project and production workflow. AI-assisted drafting is an integration, not a required Creative dependency.
- OpenTimelineIO is an optional extra. Importing `idiot.creative` must not import the OTIO package or require it to be installed.
- FFmpeg is an optional host executable. Importing the package must not probe for or launch it.
- DaVinci Resolve integration is manual OTIO handoff only. The adapter must not launch Resolve, connect to its scripting API, execute generated scripts, or mutate an external project.

## Public API review

The package exposes APIs through `idiot`, `idiot.ai`, and `idiot.creative`. The audit adds regression checks that each declared `__all__` symbol exists, that export lists contain no duplicates, and that a fresh-process Creative import does not load OpenTimelineIO.

The documented Creative production surface includes screenplay structure, continuity, scene breakdown/storyboards, media asset lifecycle, editing timelines, audio mix planning, audiovisual rendering, OTIO interchange, portable production packages, and the Resolve handoff proposal.

## Findings corrected in this audit

1. The README described M34 production integrations as planned, although M34.5 was merged and the roadmap's M34 section records completion. The README now reflects the delivered scope and the Resolve scripting deferral.
2. The architecture document described Creative rendering and production pipelines as future work and referred to version-5 persistence. It now reflects the completed version-8 Creative workflow.
3. The roadmap marked M34.5 as planned in its detailed checklist despite the merged closeout. It now marks the stage complete.
4. The public API guide did not document the M34 production integration entry points. It now documents OTIO, portable packages, and the supported manual Resolve handoff.

## Open release-readiness questions

- Distribution name decision: use `purple-idiot` to match the Purple Idiot product brand; keep the Python import namespace `idiot`. This correction is made before the first public release, so there is no published-name migration to preserve. PyPI registry availability still requires a definitive pre-publication check; do not publish unless the name is confirmed available.
- Review all public exports for naming consistency, stable signatures, and whether low-level implementation types should remain public.
- Confirm the supported Python floor and optional-dependency ranges against a clean wheel/sdist install matrix.
- Decide whether the first public release remains alpha (current classifier) and establish versioning/changelog/release notes.
- Verify the built artifacts contain the intended package and documentation files and that a clean environment can install both the base distribution and the `otio` extra.

## Packaging gate

No package split, dependency reorganization, version bump, PyPI upload, or release tag is part of this audit. Packaging work begins only after the audit findings are reviewed and the public API and distribution-name decisions are settled.
