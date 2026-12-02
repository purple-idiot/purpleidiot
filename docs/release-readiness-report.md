# Purple Idiot — Release Readiness Report

**Review date:** 2026-12-02  
**Reviewed branch:** `main`  
**Reviewed commit:** `ab55de3e24528c66c7f0d9f73fe36b226312757d`  
**Current distribution metadata:** `purple-idiot==0.2.0`  
**Import namespace:** `idiot`

## Executive decision

**Engineering and packaging validation: PASS. Public release readiness: CONDITIONAL — DO NOT PUBLISH YET.**

The completed Core, AI, and Creative implementation has passed the repository's Python 3.9–3.13 CI matrix. Wheel and source-distribution builds, archive-content checks, clean installation checks, and the optional OpenTimelineIO extra all passed.

A public release should wait until the remaining release-management decisions are closed: PyPI name eligibility, version/release-channel policy, changelog and release notes, and final publication metadata. This report does not authorize a version bump, release tag, or PyPI upload.

## 1. Verified implementation and packaging

- Creative production workflow is complete through M34, including screenplay structure, character continuity, scene/shot/storyboard planning, asset management, non-destructive editing, audio production, audiovisual rendering, OTIO interchange, portable production packages, and manual DaVinci Resolve handoff.
- Resolve scripting/control is intentionally deferred. The supported adapter prepares a manual handoff and reviewable import proposal; it does not launch or control Resolve.
- Core, AI, and Creative packages are included in built distributions.
- Base runtime dependencies are empty; OpenTimelineIO is optional through the `otio` extra.
- FFmpeg remains an optional host-installed executable, not a Python package dependency.
- The package import namespace is `idiot`; the distribution name is `purple-idiot`.
- The project declares Python `>=3.9`.
- MIT license text is present and the project metadata declares MIT.
- The wheel excludes tests; the source distribution includes tests, as expected.

### CI evidence

The post-merge workflow run for the current main commit is [run #369](https://github.com/purple-idiot/purpleidiot/actions/runs/46868259450), completed successfully on 2026-12-02.

All five jobs passed: Python 3.9, 3.10, 3.11, 3.12, and 3.13. Each job completed wheel/sdist build and audit, package install, optional OTIO setup, compilation, unit tests, public import smoke test, clean wheel install, clean sdist install, and optional-extra install.

The audited distribution artifact is retained by GitHub Actions for a limited period (reported expiry: 2026-12-16). Preserve a release copy before that expiry if the artifacts are needed as release evidence.

## 2. Current metadata review

| Item | Current state | Assessment |
|---|---|---|
| Distribution name | `purple-idiot` | Chosen in repository; registry eligibility still unconfirmed |
| Version | `0.2.0` | Existing version; no release decision recorded |
| Python floor | `>=3.9` | CI validates 3.9–3.13 |
| License | MIT | License file and metadata present |
| Base dependencies | None | Good minimal baseline |
| Optional integration | `otio = OpenTimelineIO>=0.18.1,<0.19` | Optional install tested |
| FFmpeg | External executable | Correctly not a Python dependency |
| Development classifier | Alpha | Decide whether this matches the intended first public release |
| README | Present | Describes completed M34 scope |
| Changelog | No root `CHANGELOG.md` found | Add a curated first-release changelog/release notes |
| Project URLs | No `[project.urls]` table found in current metadata | Add canonical source, documentation, and issue-tracker links before publication |
| Author/maintainer metadata | Author name only | Decide whether to add a public contact/maintainer field |

## 3. Outstanding release gates

### Gate A — PyPI name eligibility

The metadata now uses `purple-idiot`, but the review did not establish definitive PyPI eligibility. A missing public project page or empty search result is not sufficient proof: PyPI may reserve names, reject confusingly similar names, or hold names that have no published release.

**Required:** verify the normalized name and similarity/reservation rules immediately before first upload. Treat the name as unconfirmed until PyPI accepts the first publication workflow. Do not upload as a test.

### Gate B — Version and release channel

The current version is `0.2.0`, while the classifier says `Development Status :: 3 - Alpha`. Decide whether the first public release is an alpha/pre-release (with a corresponding pre-release version such as an `aN` suffix) or a non-prerelease version that intentionally remains classified as alpha software. Do not change the version until this decision is approved.

### Gate C — Changelog and release notes

No root `CHANGELOG.md` was found. Prepare release notes that clearly describe:
- Core runtime and module lifecycle capabilities;
- AI provider, agent, memory, and retrieval capabilities;
- Creative's full production workflow and supported interchange/handoff;
- optional dependencies and external FFmpeg requirement;
- Python support range;
- known limitations, especially manual-only Resolve handoff and the absence of direct Resolve scripting.

### Gate D — Public project metadata

Before release, add canonical project URLs (repository, documentation, issue tracker) and decide the appropriate public maintainer/contact metadata. Ensure README installation instructions and optional-extra examples match the final version and distribution name.

### Gate E — Final release artifact verification

The current CI validates clean installs on Python 3.9–3.13. Before publication, build the exact approved release version once, run a metadata/readme check (including rendered long description), inspect wheel and sdist contents, record artifact hashes, and retain the exact artifacts that will be uploaded. Do not rebuild or alter artifacts after approval.

## 4. Risks and deliberate non-goals

- **No package split:** Core, AI, and Creative remain within the current single distribution. Do not split distributions as part of this first release unless a separate architecture decision is approved.
- **No required AI or media backend:** Core Creative use must remain independent of AI, OTIO, and FFmpeg unless the caller explicitly opts into those integrations.
- **No automatic Resolve control:** the current supported workflow is manual OTIO handoff; do not market it as live Resolve integration.
- **No publication authorization:** this report records readiness findings only. It does not authorize a tag, version change, release, or PyPI publication.

## 5. Recommended order of work

1. Confirm PyPI name eligibility for `purple-idiot`.
2. Agree the first-release version and alpha/stability policy.
3. Add `CHANGELOG.md`, project URLs, and final public metadata.
4. Prepare and review release notes and known-limitations statement.
5. Build and verify the exact release artifacts; record hashes.
6. Present a final go/no-go checklist for explicit release approval.

## Final assessment

**The software and packaging pipeline are validated. The release process is not yet fully ready.** Close the release-management gates above, then request explicit approval before tagging or publishing.
