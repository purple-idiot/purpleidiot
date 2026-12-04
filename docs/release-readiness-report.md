# Purple Idiot — Release Readiness Report

**Review date:** 2026-12-04  
**Reviewed branch:** `main`  
**Implementation review baseline:** `3d386999e9197a08cf4c8c4e577e3161002800bc`  
**Distribution:** `purple-idiot==0.2.0`  
**Import namespace:** `idiot`

## Executive decision

**Configured CI and settlement validation: PASS. Package-content coverage (AUD-001) and exact release-tag testing (AUD-005) are settled. Public release readiness: CONDITIONAL — DO NOT PUBLISH WITHOUT A SEPARATE RELEASE DECISION.**

The reviewed implementation baseline includes the Core, AI, and Creative foundations through M34, the M35 provider-neutral image-generation contracts/service and validated generated-image asset handoff (M35.1–M35.3), and the provider-neutral FRS foundation. M35.4 Character Studio preview/variation/approval and the M35.5 documentation and final acceptance review remain open. The FRS foundation does not include a concrete live camera or recognition backend.

This report is an assessment only. It does not authorize a version change, tag, release, or PyPI upload.

## 1. Current implementation boundary

### Core, AI, and Creative
- Python-first modular runtime, module lifecycle, registration, discovery, dependency ordering, configuration, and event delivery.
- AI provider-neutral text/embedding, agent orchestration, memory, retrieval, and provider reliability foundations.
- Creative screenplay, character, scene, storyboard, asset, editing timeline, audio, rendering, OTIO interchange, portable production package, and manual DaVinci Resolve handoff foundations.
- Creative's Character Studio/runtime/host capabilities remain subject to their documented implementation boundaries; a complete end-to-end creator workflow is not implied by the presence of these foundations.

### M35 image generation
- Provider-neutral image request/response contracts and explicit image-provider routing are present.
- Generated image bytes can be decoded/validated and handed into Creative asset storage with a character association.
- No concrete image-generation provider adapter is included.
- Character Studio preview, variation, and explicit approval workflow remain planned.
- M35 is not complete; the roadmap retains the remaining acceptance gates.

### FRS
- The built-in `idiot.frs` module provides RTSP camera configuration, normalized detection/match contracts, and a pluggable backend lifecycle boundary.
- No concrete camera capture/RTSP decoder, face inference, tracking, enrollment, biometric storage, or access-control policy is included.
- Do not describe the foundation as a completed live face-recognition engine.

## 2. Packaging and metadata review

| Item | Current state | Assessment |
|---|---|---|
| Distribution | `purple-idiot` | Name selected; PyPI eligibility still unconfirmed |
| Version | `0.2.0` | Existing metadata; no release decision recorded |
| Python floor | `>=3.9` | CI matrix covers 3.9–3.13 |
| License | MIT | License file and metadata present |
| Base dependencies | None | Dependency-light baseline |
| Optional extras | `otio`, `studio`, `images` | Optional integration boundaries; Studio constrains OpenTelemetry API to `<1.46` on Python 3.10+ for FastAPI compatibility |
| Image validation | `Pillow>=10` in `images` extra | Not a base dependency |
| FFmpeg | External executable | Not a Python package dependency |
| Project URLs | Homepage, repository, documentation, issues, changelog | Present in `pyproject.toml` |
| Changelog | Root `CHANGELOG.md` exists | Must be reconciled with actual shipped scope before release |
| Development status | Alpha classifier | Decide whether the first public release should remain alpha |

The package import namespace is `idiot`; the distribution name is `purple-idiot`. Core, AI, Creative, and FRS remain in one distribution.

## 3. CI evidence

The implementation review baseline is `3d386999e9197a08cf4c8c4e577e3161002800bc`. Its push-triggered GitHub Actions run #493 completed successfully: [run #47373466277](https://github.com/purple-idiot/purpleidiot/actions/runs/47373466277).

The clean-base PR checks for the M35 image-generation foundation and FRS foundation each passed the full Python 3.9–3.13 matrix. Run #493 validates the reviewed baseline commit; it does not validate subsequent documentation-settlement changes or close the separate FRS/Studio clean-wheel coverage finding AUD-001.

The settlement PRs also passed the full Python 3.9–3.13 matrix:
- PR #148 documentation and Studio dependency settlement: [run #47392763939](https://github.com/purple-idiot/purpleidiot/actions/runs/47392763939).
- PR #149 FRS/Studio wheel and sdist coverage: [run #47393381300](https://github.com/purple-idiot/purpleidiot/actions/runs/47393381300).
- PR #150 exact release-tag test-gate workflow change: [run #47394126636](https://github.com/purple-idiot/purpleidiot/actions/runs/47394126636).
- PR #151 memory-index pagination and multi-page cleanup: [run #47395023720](https://github.com/purple-idiot/purpleidiot/actions/runs/47395023720) (655 tests passed on each supported Python version).
- PR #152 recursive RAG/vector metadata immutability and SQLite persistence: [run #47396116850](https://github.com/purple-idiot/purpleidiot/actions/runs/47396116850) (657 tests passed on each supported Python version).
- PR #153 FRS numeric contract validation: [run #47396725237](https://github.com/purple-idiot/purpleidiot/actions/runs/47396725237) (660 tests passed on each supported Python version).
- PR #154 FFmpeg duplicate test-definition cleanup: [run #47397242502](https://github.com/purple-idiot/purpleidiot/actions/runs/47397242502) (660 tests passed on each supported Python version).

PR #150 validates the repository's normal CI matrix after the release workflow change; it does not create or publish a release tag. The release workflow's test/publish dependency and exact-SHA checks were reviewed, but the actual PyPI publication path has deliberately not been dispatched.

## 4. Outstanding release gates

### Gate A — PyPI name eligibility
Verify normalized-name eligibility and PyPI reservation/similarity rules immediately before publication. A missing project page or empty search result is not proof that a name is available. Treat `purple-idiot` as unconfirmed until the intended publication workflow accepts it.

### Gate B — Version and release channel
The current metadata is `0.2.0` and the classifier is Alpha. Decide whether the first public artifact is an alpha/pre-release or a non-prerelease version intentionally classified as alpha software. Do not change the version until that decision is approved.

### Gate C — Changelog and release notes
The changelog was reconciled in PR #148 and merged into `main` as commit `7af70ac984d8b5cebfc264adcdcc41865a0bc0da`. The merged entry describes the implemented M35.1–M35.3 and FRS boundaries, optional extras, Python support, external FFmpeg requirement, and known limitations. The PR's full Python 3.9–3.13 CI matrix passed (run #47392763939). Do not imply that a concrete image-generation provider, Character Studio visual approval workflow, or live FRS backend is complete.

### Gate D — Public metadata
Project URLs are already present. Decide whether public maintainer/contact metadata needs to be added, and verify that README installation instructions, changelog, optional-extra examples, and metadata all describe the same release.

### Gate E — Exact artifact verification
For the approved release candidate, build the wheel and source distribution once, validate rendered long-description metadata, inspect archive contents, record hashes, and retain the exact artifacts approved for upload. Do not rebuild or modify the approved artifacts.

### Gate F — Explicit authorization
Present a final go/no-go checklist and obtain explicit release approval before creating a tag or publishing to PyPI.

## 5. Deliberate non-goals

- No package split; Core, AI, Creative, and FRS remain in the unified distribution.
- No mandatory AI, image, media, or camera runtime dependencies in the base install.
- No claim of direct DaVinci Resolve control; the supported integration remains manual OTIO handoff.
- No claim of completed image generation or live FRS recognition.
- No version bump, tag, release, or PyPI publication as part of this report.

## Final assessment

**The reviewed baseline and settlement PR CI matrices passed.** AUD-001 package-content coverage was settled in PR #149, and AUD-005 exact release-tag validation was settled in PR #150. All registered review findings DOC-001 through DOC-007 and AUD-001 through AUD-009 are now settled through the reviewed PRs. This does not itself authorize a public release. PyPI eligibility, release channel/version decision, final artifact verification, and explicit release authorization remain outstanding. Close the remaining release gates above and obtain explicit approval before tagging or publishing.
