# Purple Idiot — Release Readiness Report

**Review date:** 2026-12-04  
**Reviewed branch:** `main`  
**Reviewed commit:** `1c7487d9830ef61f5f46a771395d76ea5696064b`  
**Distribution:** `purple-idiot==0.2.0`  
**Import namespace:** `idiot`

## Executive decision

**Engineering and packaging validation: PASS. Public release readiness: CONDITIONAL — DO NOT PUBLISH WITHOUT A SEPARATE RELEASE DECISION.**

The current repository includes the Core, AI, and Creative foundations through M34, the M35 provider-neutral image-generation foundation, and the provider-neutral FRS foundation. The latest main-branch CI run for the reviewed commit must complete successfully before this report is treated as final evidence.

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
| Optional extras | `otio`, `studio`, `images` | Optional integration boundaries |
| Image validation | `Pillow>=10` in `images` extra | Not a base dependency |
| FFmpeg | External executable | Not a Python package dependency |
| Project URLs | Homepage, repository, documentation, issues, changelog | Present in `pyproject.toml` |
| Changelog | Root `CHANGELOG.md` exists | Must be reconciled with actual shipped scope before release |
| Development status | Alpha classifier | Decide whether the first public release should remain alpha |

The package import namespace is `idiot`; the distribution name is `purple-idiot`. Core, AI, Creative, and FRS remain in one distribution.

## 3. CI evidence

The reviewed main commit is `1c7487d9830ef61f5f46a771395d76ea5696064b`. Its post-merge GitHub Actions run is [run #47326433913](https://github.com/purple-idiot/purpleidiot/actions/runs/47326433913).

The clean-base PR checks for the M35 image-generation foundation and FRS foundation each passed the full Python 3.9–3.13 matrix. The main-branch run above is the final post-merge verification for this reviewed commit.

## 4. Outstanding release gates

### Gate A — PyPI name eligibility
Verify normalized-name eligibility and PyPI reservation/similarity rules immediately before publication. A missing project page or empty search result is not proof that a name is available. Treat `purple-idiot` as unconfirmed until the intended publication workflow accepts it.

### Gate B — Version and release channel
The current metadata is `0.2.0` and the classifier is Alpha. Decide whether the first public artifact is an alpha/pre-release or a non-prerelease version intentionally classified as alpha software. Do not change the version until that decision is approved.

### Gate C — Changelog and release notes
The root changelog exists, but it should be reconciled with the actual release contents. Include the current M35 and FRS implementation boundaries, optional extras, Python support, external FFmpeg requirement, and known limitations. Do not imply that image generation or live FRS backends are complete.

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

**The packaging pipeline and current implementation foundations are validated, but release-management decisions remain open.** Close the release gates above and obtain explicit approval before tagging or publishing.
