# PURPLE IDIOT

## Master Repository Review & Resolution Register

**Repository:** `purple-idiot/purpleidiot`  
**Review baseline:** `main`  
**Baseline commit:** `92ad8937edbb88b88ecfb6b8c7871cb630681249`  
**Initial register commit:** `0c0e07940a98feff6b9247a7977250c628a0ac62`  
**Register location:** `docs/master-repository-review-register.md`  
**Document status:** Settlement complete — post-settlement main CI passed for final review commit `18f4623eaca3b819ba98e6bae894446169b890fe` (run #47398010715)  
**Purpose:** Consolidate repository review findings, resolve inconsistencies, establish a verified baseline, and authorize the next development stage only after review closure.

---

## 1. Project execution policy

The work will follow three distinct stages:

1. **Review:** Inspect the repository, code, architecture, documentation, tests, packaging and release readiness.
2. **Settlement:** Resolve the findings identified during the review, validate corrections and consolidate the repository.
3. **Further development:** Begin new feature development only after the review and settlement stages are formally closed.

### Preservation rules

- No branch deletions until Round 1 full design deployment is complete.
- Preserve all existing branches and repository history.
- No force pushes or history rewriting.
- No release, version bump, tag or PyPI publication without separate approval.
- No finding is considered resolved until its correction has been verified.
- Do not mark a feature complete based solely on its design documentation.
- This register is the single source of truth for review findings; add new findings here rather than maintaining disconnected lists.
- Developer-facing documentation in `docs/user-guide.md` must be reviewed whenever this register changes; implementation status and setup claims must be verified against code and tests.
- The requested register commit is documentation-only. It does not authorize implementation changes, branch cleanup, release actions or other repository mutations.

---

## 2. Documentation findings register

| ID | Document | Finding | Priority | Status |
| --- | --- | --- | --- | --- |
| DOC-001 | Release Readiness Report | Reviewed commit is outdated relative to current main | High | Closed |
| DOC-002 | Roadmap | M35.3 implementation status requires reconciliation | High | Closed |
| DOC-003 | Image Generation | Design document contains outdated implementation context | High | Closed |
| DOC-004 | Roadmap | FRS foundation needs a corresponding roadmap entry | High | Closed |
| DOC-005 | Changelog | M35 and FRS foundations need to be reflected accurately | High | Closed |
| DOC-006 | Architecture | Image-generation service and architecture boundaries need updating | Medium | Closed |
| DOC-007 | README | Current project status needs to reflect the M35 foundation | Medium | Closed |

### DOC-001 — Release readiness report

**Required action:**

- Update the reviewed commit reference.
- Reconcile the report with the current main branch.
- Verify the latest CI evidence.
- Preserve the conditional release decision.

**Acceptance:** The report identifies the exact reviewed commit and contains evidence corresponding to that commit.

### DOC-002 — Roadmap

**Required action:**

- Reconcile M35.3 with the actual generated-image validation and Creative asset-handoff implementation.
- Verify remaining M35.4 and M35.5 acceptance gates.
- Keep incomplete work explicitly marked incomplete.

**Acceptance:** Every M35 milestone has a status supported by implementation, tests and documentation.

### DOC-003 — Image-generation documentation

**Required action:**

- Reconcile the original design context with the merged implementation.
- Document the implemented provider-neutral contracts and service.
- Document image validation and Creative asset handoff.
- Retain the limitations around concrete providers and Character Studio preview/approval.

**Acceptance:** Design, implementation and remaining work are clearly distinguished.

### DOC-004 — FRS roadmap entry

**Required action:**

- Record the merged provider-neutral FRS foundation.
- Identify the camera configuration and backend lifecycle boundary.
- Keep actual capture, inference, tracking, enrollment and biometric storage as separate implementation work.

**Acceptance:** The roadmap accurately represents the delivered FRS foundation without claiming a complete live engine.

### DOC-005 — Changelog

**Required action:**

- Record the relevant M35 and FRS foundations.
- Include their implementation limitations.
- Preserve the current alpha status and optional-dependency boundaries.

**Acceptance:** Changelog claims match the actual package contents.

### DOC-006 — Architecture

**Required action:**

- Document the image-generation service and provider registration.
- Explain the AI-to-Creative asset handoff.
- Preserve optional dependency boundaries and security requirements.

**Acceptance:** Architecture documentation matches the implemented public contracts.

### DOC-007 — README

**Required action:**

- Update the project status to mention the M35 foundation.
- Clearly distinguish provider-neutral contracts from actual provider availability.
- Preserve the FRS limitations already documented.

**Acceptance:** A new developer can understand what is implemented and what still requires integration.

---

## 3. Additional review areas

The seven findings above are the initial documentation register, not the entire repository review.

The following areas must also be checked before settlement:

- [ ] Core runtime and module architecture
- [ ] AI provider contracts and integrations
- [ ] Agent orchestration and tool calling
- [ ] Memory, retrieval and vector storage
- [ ] Creative project and character architecture
- [ ] Image-generation integration
- [ ] FRS architecture and implementation boundary
- [ ] Studio, Developer Console and Character Canvas
- [ ] Public API consistency
- [ ] Serialization and backward compatibility
- [ ] Test coverage and regression validation
- [ ] Python 3.9–3.13 compatibility
- [ ] Build, wheel and source-distribution validation
- [ ] Optional dependencies and installation experience
- [ ] Security and dependency boundaries
- [ ] Examples, tutorials and developer experience
- [ ] Release readiness and packaging accuracy
- [ ] Branch and pull-request preservation audit

---

## 4. Settlement procedure

After the full review is finished:

**Step A — Consolidate**

Bring all findings into one final register. Remove duplicates and identify dependencies between corrections.

**Step B — Prioritize**

Classify findings as:

- Critical: correctness, security or release-blocking issues.
- High: architectural, implementation or documentation inconsistencies.
- Medium: usability, maintainability or incomplete developer experience.
- Low: cosmetic and non-blocking improvements.

**Step C — Resolve**

Prepare reviewed changes in focused branches and pull requests. Preserve the existing branch history.

**Step D — Validate**

Run the relevant regression tests, full supported Python matrix, package checks and documentation checks.

**Step E — Close**

Record the resolution commit, pull request, validation evidence and final status for every finding.

No finding is closed merely because a correction was proposed.

---

## 5. Development authorization gate

Further development begins only after the following conditions are met:

- [ ] Full repository review completed.
- [ ] All review findings consolidated.
- [ ] Critical and high-priority findings settled or explicitly accepted as deferred.
- [ ] Documentation reconciled with implementation.
- [ ] Regression and packaging validation passed.
- [ ] Final repository status report prepared.
- [ ] Review closure approved.

**Important:** Closing the repository review does not automatically authorize a public release or branch deletion. Those remain separate decisions.

---

## 6. Current progress record

| Area | Current status |
| --- | --- |
| Branch preservation inventory | Completed |
| Closed-unmerged PR reconciliation | Completed |
| Branch/PR SHA reconciliation | Completed |
| Main CI verification | Post-settlement main CI passed for final review commit `18f4623eaca3b819ba98e6bae894446169b890fe` as run #47398010715 |
| Initial documentation settlement group | Completed and CI-verified; DOC-001 through DOC-007 and AUD-007 through AUD-009 closed |
| Full implementation review | Completed for the audited Phase 4 scope |
| Finding settlement | Completed; all DOC-001 through DOC-007 and AUD-001 through AUD-009 findings are closed |
| Final repository validation | Completed; all PR matrices and post-settlement main CI passed |
| Further development | Not started under this plan |

### Initial findings

Seven documentation findings were initially recorded as open. DOC-001 through DOC-007 were settled by PR #148 and verified by its full Python 3.9–3.13 CI matrix.

### Repository changes made during this review

At initial register creation, no implementation or existing-file changes had been made. Subsequent settlement changes are recorded in the dated sections below.

### Branch deletions made during this review

None.

### Phase 1 — Branch preservation inventory

- Read-only branch inventory completed.
- A preservation register was generated separately.
- No branch was deleted or modified.

### Phase 2 — Closed-unmerged PR and unmatched-branch reconciliation

- Eight closed-unmerged PRs and four branches without PRs were reconciled.
- Superseded work and ancestry relationships were identified.
- `docs/m32-4-ffmpeg-closeout` was held for additional review because it contains unique documentation commits.
- No repository refs were changed.

### Phase 3 — Branch and PR reconciliation

- Branch and PR inventories were refreshed.
- PR-associated branch tips matched their PR head SHAs.
- Refreshed inventory: 152 branches total, including `main`; 151 non-main branches.
- 150 non-main branches were identified as potential retirement candidates for a later, separately authorized cleanup stage; one branch was held for review.
- These are inventory classifications only, not deletion approval.
- No branches were deleted.

### Phase 4 — Documentation reconciliation review

**Review baseline:** `92ad8937edbb88b88ecfb6b8c7871cb630681249`

Related merged work reviewed:

- [PR #144 — Image-generation foundation](https://github.com/purple-idiot/purpleidiot/pull/144): provider-neutral image request/response contracts, explicit provider registry, bounded service, optional Pillow-backed validation and Creative character-asset handoff. No concrete image provider or complete Character Studio preview/approval workflow.
- [PR #145 — FRS foundation](https://github.com/purple-idiot/purpleidiot/pull/145): provider-neutral FRS configuration, detection/match contracts and backend lifecycle boundary. No concrete camera capture, RTSP decoder, inference, tracking, enrollment, biometric storage or access-control policy.
- [PR #146 — Release readiness refresh](https://github.com/purple-idiot/purpleidiot/pull/146): refreshed release-readiness assessment against the then-current reviewed baseline; no version bump, tag, release or PyPI publication.
- [PR #147 — Creative completion plan reconciliation](https://github.com/purple-idiot/purpleidiot/pull/147): reconciled the Creative completion plan with implemented foundations and remaining work.

The Phase 4 review identified the seven open documentation findings in Section 2. The README, changelog, roadmap, architecture, release-readiness report, image-generation design, Creative completion plan, local Studio documentation, production-integration documentation and relevant implementation/tests were inspected.

**Important status distinction:** M35 image-generation foundations are implemented, but a concrete provider and full preview/variation/approval workflow remain outstanding. The FRS foundation is provider-neutral and is not a complete live recognition engine. Creative end-to-end workflow work also remains.

### Evidence and limitations

- Main CI for the audited baseline was previously verified across Python 3.9–3.13.
- This register records the audit state and evidence known at the time of review; CI must be rechecked against the exact commit when the final review is closed.
- No implementation changes were made as part of the audit.
- The seven findings are not yet resolved.

---

## 7. Final objective

The objective is not simply to make the repository look clean.

We want a repository in which:

- The implementation matches the architecture.
- The architecture matches the documentation.
- The roadmap reflects actual completion.
- The tests prove the claimed behaviour.
- The package installs and works as documented.
- Developers can understand and extend the framework.
- The project is ready for its next development stage without carrying unresolved inconsistencies.

**Operating principle: Review completely → Settle systematically → Validate thoroughly → Develop further.**

*This document is the master review register. New findings should be added here rather than tracked in disconnected lists.*


---

## 8. Implementation and package audit — review slice 1

**Audit baseline:** `1b69f70b283cc03bf8a7939a59581ae7bdfb640d`  
**Scope inspected:** package tree, public package exports, Core runtime/registry/configuration, public API tests, FRS tests, Studio server, packaging metadata, CI and publish workflows, and the public API guide.

### Verified observations

- The source tree is organized into Core, AI, Creative, FRS and Studio packages.
- The repository contains dedicated test modules for Core, public API, AI/providers, Creative, FRS and Studio.
- Core tests cover module dependency ordering, duplicate registration, missing/circular dependencies, startup rollback, reverse-order shutdown and aggregated shutdown errors.
- Public API tests verify that names declared in `__all__` exist and are unique for the top-level, Core, AI, Creative and FRS modules.
- Studio's normal launcher binds to `127.0.0.1` and selects an available local port. The server's intended normal launch path is loopback-only.
- The API guide documents the FRS backend boundary and explicitly states that the package does not itself decode RTSP streams or perform inference.
- The current CI run for this audit baseline passed: [run 47342331176](https://github.com/purple-idiot/purpleidiot/actions/runs/47342331176).

### New finding

| ID | Area | Finding | Priority | Status |
| --- | --- | --- | --- | --- |
| AUD-001 | Wheel/sdist validation | CI package-content and clean-install assertions did not explicitly verify the FRS package or Studio package/static assets | Medium | Closed |

#### AUD-001 — Packaging validation coverage

**Evidence:**

- `.github/workflows/build.yml` defines a required package-file list for wheel and source-distribution checks, but the list does not include `idiot/frs` or `idiot/studio` files.
- Its clean wheel and source-distribution import smoke checks import `idiot.core`, `idiot.ai` and `idiot.creative`, but not `idiot.frs`.
- Studio is tested in the main CI job after installing the optional Studio dependencies, but the workflow does not explicitly assert that the built wheel contains the Studio Python package and its `static/*` package data, nor does it run the Studio tests from a clean wheel installation context.

**Required action during settlement:**

- Add FRS modules to the wheel and sdist required-file assertions.
- Import and smoke-test `idiot.frs` from clean wheel and sdist installations.
- Assert that the Studio package and its static HTML/CSS/JS assets are present in the built wheel.
- Add a clean optional-extra installation check that imports Studio and verifies its packaged static assets without relying on the repository checkout.

**Acceptance:** CI proves that FRS is present in clean wheel and sdist installations and that the optional Studio extra includes the runnable package and its static UI assets.

**Classification note:** This is a validation-coverage gap, not evidence that the current wheel is broken. The setuptools package discovery and package-data configuration appear intended to include these files; the workflow currently does not explicitly prove that outcome.

### Review-slice outcome

- Core lifecycle and registry implementation reviewed at source level; no confirmed defect recorded in this slice.
- Public API export checks reviewed; no confirmed missing export recorded in the tested modules.
- FRS API boundary and its documentation are consistent at the inspected level.
- Packaging-validation coverage gap AUD-001 added for later settlement.
- No source code, build workflow, branches or releases were changed during this review slice.
- This slice originally left AUD-001 open; it was settled by PR #149 and is recorded in section 17.

## 9. AI, memory, and vector-store audit — review slice 2

### AUD-002 — Memory index cleanup has a fixed enumeration ceiling

- **Priority:** Low
- **Status:** Closed
- **Area:** Memory lifecycle / vector-index consistency

**Evidence**
- `MemoryVectorIndex.clear()` enumerates the bound memory scope with `limit=1000000`, then clears the entire authoritative memory scope and deletes vectors only for the enumerated IDs.
- `MemoryVectorIndex.purge_expired()` uses the same fixed enumeration limit before purging all expired authoritative records.
- The memory-store API accepts a caller-supplied limit and the authoritative `clear()` / `purge_expired()` operations are not limited to the enumerated subset.

**Impact**
If a single owner/namespace contains more than 1,000,000 records, records beyond the first enumerated page can be removed from authoritative memory without their auxiliary vector records being deleted. Those vectors are not authoritative and retrieval revalidates against memory, but they remain orphaned in the vector store and consume storage.

**Required settlement action**
Replace the fixed-size enumeration dependency with a bounded, complete pagination/batch deletion strategy, or add a scope-aware vector cleanup mechanism that cannot silently leave orphaned records after a full clear or expiry purge.

**Acceptance**
A test with a controllable paginated/fake store demonstrates that clear and expiry purge remove vectors for every affected memory across multiple batches, without touching another owner/namespace.

**Review note**
This is a scale-boundary lifecycle issue, not evidence of cross-owner retrieval or current data disclosure. The inspected memory and vector adapters derive physical scope from owner plus namespace, and semantic retrieval revalidates each candidate against the authoritative memory service.

**Settlement evidence — PR #151**

- PR #151 added validated offset pagination to `MemoryService.list()` and `SQLiteMemoryStore.list()`.
- `MemoryVectorIndex.clear()`, `purge_expired()`, and `rebuild()` now iterate bounded pages of 1,000 entries without a fixed total-record ceiling.
- Vector deletion is performed page-by-page before authoritative clear/purge, so a vector-store failure does not first erase the source memory records. Expiry scanning and deletion use one shared cutoff timestamp.
- Regression tests force a page size of two and exercise five-record rebuild, clear, and expiry purge operations across multiple pages, including cross-owner/namespace isolation.
- [PR #151](https://github.com/purple-idiot/purpleidiot/pull/151) merged as `71025aa6404677378729b2f63cb7cb53ef36896a`.
- [CI run #47395023720](https://github.com/purple-idiot/purpleidiot/actions/runs/47395023720) passed all 655 tests on Python 3.9, 3.10, 3.11, 3.12, and 3.13.

AUD-002 is closed. No schema migration, dependency change, release action, or branch deletion was performed.



---

## 10. AI provider, native tool-calling, and RAG audit — review slice 3

**Audit baseline:** `097c3c284c2061aaf0856a103dfd873d8915dec3`  
**Scope inspected:** Anthropic and OpenAI-compatible provider adapters, embedding adapter, AI service routing and native tool-call validation, agent execution, RAG chunking/ingestion/retrieval/answering, document catalogue, and focused provider/agent/RAG tests.

### Verified observations

- Provider adapters validate configuration, normalize HTTP/connection failures, and reject malformed response structures.
- Anthropic and OpenAI-compatible adapters implement native tool calling; provider tests cover request/response mapping, multiple tool calls, malformed calls, invalid arguments, incomplete responses and HTTP failures.
- `AIService.generate_with_tools()` validates tool definitions and call arguments before returning provider tool calls.
- Native `Agent` execution requires explicit JSON Schema parameter definitions, validates schemas and returned arguments, correlates tool-call IDs in history, limits total tool executions and bounds serialized tool-result content.
- RAG validates document identity and text, chunks deterministically with bounded overlap, embeds chunks, stores source metadata, supports persistent document catalogues, removes stale chunks on replacement, and abstains when retrieval returns no sources.
- SQLite-backed RAG tests cover persistence across restart, stale-chunk replacement, rollback after failed re-ingestion, catalogue deletion and cleanup of legacy uncatalogued chunks.
- No confirmed provider-routing, native tool-execution or RAG persistence defect was established in the inspected paths.

### New finding

| ID | Area | Finding | Priority | Status |
| --- | --- | --- | --- | --- |
| AUD-003 | RAG document metadata | Frozen document/chunk/catalogue/vector records previously protected only the outer metadata mapping | Low | Closed |

#### AUD-003 — Nested metadata is not recursively immutable

**Evidence**

- `Document.__post_init__()` and `DocumentChunk.__post_init__()` in `src/idiot/ai/rag.py` use `MappingProxyType(dict(self.metadata))`, which protects only the outer mapping.
- `DocumentCatalogEntry.__post_init__()` in `src/idiot/ai/document_catalog.py` uses the same shallow-copy pattern.
- `VectorRecord.__post_init__()` in `src/idiot/ai/vector_store.py` also wraps only the outer metadata mapping.
- The existing document metadata test mutates a top-level key and verifies it is blocked, but does not test nested dictionaries or lists.
- The AI contracts module already provides `freeze_json_value()`, which recursively copies and freezes JSON-compatible mappings and sequences, demonstrating an established deep-freeze utility elsewhere in the package.

**Impact**

A caller can retain a nested dictionary or list supplied as document metadata and mutate it after the `Document` is created. That mutation remains visible through the supposedly frozen document metadata and can flow into generated chunks and in-memory vector records. Nested values exposed through a catalogue or vector record can likewise be modified even though the dataclasses are frozen. This weakens metadata snapshot integrity and can make in-memory results diverge from the metadata snapshot persisted by a backing store.

**Required settlement action**

Decide and document whether RAG metadata is restricted to JSON-compatible values. If so, use the existing recursive freeze utility (or an equivalent validated metadata freezer) consistently for Document, DocumentChunk, DocumentCatalogEntry and VectorRecord. If arbitrary Python objects are intentionally supported, define a safe immutable-copy policy instead of implying deep immutability.

**Acceptance**

Add tests using nested dictionaries and lists to prove that (1) mutating the caller's original nested objects after construction does not change stored metadata, and (2) nested values exposed by each frozen record cannot be mutated. Verify the same guarantee across RAG ingestion and persistent catalogue readback.

**Classification note**

This is a low-priority immutability/data-integrity gap. It is not evidence of cross-owner access, prompt injection or a current persistent-store corruption event. The issue concerns nested metadata values, not the primary document text or vector dimensions.

### Review-slice outcome

- Provider adapters and native tool-calling paths reviewed at source and focused-test level.
- Agent tool execution has explicit schemas, validation, call correlation, execution bounds and result-size bounds.
- RAG chunking, persistent catalogue lifecycle, replacement rollback and no-source abstention paths reviewed.
- AUD-003 added for shallow metadata immutability; AUD-001 and AUD-002 remain open.
- No implementation fixes were made. Review remains read-only and in progress.


---

## 11. Creative production, Studio, and FRS contract audit — review slice 4

**Audit baseline:** `813fdb278b8ebe566604a3924f17721cf13c9743`  
**Scope inspected:** Creative workspace path validation and persistence, local Studio workspace/API, character profile proposal persistence, asset storage, render request/coordinator lifecycle, FRS configuration and event contracts, and focused workspace/render/Studio/FRS tests.

### Verified observations

- Creative workspace department names reject absolute paths, traversal components, reserved metadata paths and escaping symlinks; tests cover these cases.
- Workspace project and manifest writes use temporary files followed by atomic replacement. Existing incompatible manifests are checked before the project file is overwritten.
- Local Studio's normal launcher binds to loopback. Its documentation explicitly warns against network exposure without authentication and security review.
- Studio profile proposals are persisted separately from canonical project JSON; accepting a proposal updates the canonical project and revision history with rollback if sidecar persistence fails.
- Asset storage uses opaque generated keys, exclusive file creation, regular-file checks and no-follow opening where supported.
- Render requests capture immutable sequence/track/clip records and a matching asset manifest. The coordinator validates timeline state, backend transitions, monotonic progress, output project identity and diagnostic redaction.
- FRS remains a provider-neutral backend boundary. The inspected service does not claim to implement camera decoding, inference, tracking or biometric storage itself.

### New finding

| ID | Area | Finding | Priority | Status |
| --- | --- | --- | --- | --- |
| AUD-004 | FRS input validation | Numeric configuration and event contract fields previously accepted booleans or non-finite values | Low | Closed |

#### AUD-004 — FRS numeric contract validation is incomplete

**Evidence**

- In `src/idiot/frs/config.py`, `FRSConfig.__post_init__()` checks that frame dimensions and target FPS are greater than zero, but does not reject booleans explicitly. Since `bool` is a subclass of `int`, values such as `frame_width=True` or `target_fps=True` pass those checks.
- The same configuration accepts `detection_interval=float("nan")` and positive infinity: the current `<= 0` check does not reject either non-finite value.
- In `src/idiot/frs/contracts.py`, `FaceDetection.timestamp` is not validated for numeric type, finiteness or a documented timestamp range.
- `FaceDetection.confidence` and `FaceMatch.confidence` use range comparisons without explicitly rejecting booleans; `True` is accepted as confidence 1.0.
- The focused `tests/test_frs.py` covers duplicate camera IDs, RTSP URL shape, credential rejection, basic confidence range, backend configuration and lifecycle, but not these boolean/non-finite cases.

**Impact**

A backend can receive configuration or event records containing values that are syntactically accepted by the public contracts but are not meaningful numeric inputs. Non-finite detection intervals can cause backend-specific scheduling or comparison behavior; boolean dimensions/rates and confidence values weaken the advertised typed boundary.

**Required settlement action**

Use explicit numeric type checks that reject booleans and require finite values for all floating-point FRS fields. Validate positive integer frame dimensions and FPS as actual integers. Define and document the timestamp unit/range before enforcing its allowed values. Add focused tests for booleans, NaN, positive/negative infinity, and invalid timestamp types.

**Acceptance**

Tests prove that FRS configuration rejects boolean dimensions/FPS and non-finite/non-positive detection intervals; detection and match contracts reject boolean/non-finite confidence values; and detection timestamps satisfy the documented finite numeric contract.

**Classification note**

This is a low-priority input-contract validation gap. It is not evidence of a camera pipeline implementation defect, biometric data exposure or a functioning live-recognition engine. The FRS backend remains an explicitly configured host extension.

**Settlement evidence — PR #153**

- `FRSConfig` now requires actual positive integers for frame width, frame height and target FPS, and a positive finite detection interval.
- `FaceDetection.timestamp` is defined as finite, non-negative UTC Unix-epoch seconds and is normalized to float.
- `FaceDetection` and `FaceMatch` confidence values must be finite numeric values in the inclusive range 0–1; booleans are rejected. Boolean bounding-box coordinates are also rejected.
- Focused tests cover boolean and float dimensions/FPS, NaN, positive/negative infinity, non-numeric intervals, timestamp types/range, confidence types/range, and boolean coordinates.
- Architecture documentation records the timestamp unit and numeric bounds.
- [PR #153](https://github.com/purple-idiot/purpleidiot/pull/153) merged as `1807de6b5a9e7521b742494007701aa23877c9c3`.
- [CI run #47396725237](https://github.com/purple-idiot/purpleidiot/actions/runs/47396725237) passed all 660 tests on Python 3.9, 3.10, 3.11, 3.12 and 3.13.

AUD-004 is closed. The change does not add a camera backend or live recognition capability.

### Review-slice outcome

- Creative workspace, Studio, storage and render lifecycle paths reviewed; no confirmed defect recorded in those inspected paths.
- FRS provider-neutral contracts and lifecycle reviewed.
- AUD-004 was added in this review slice and later settled by PR #153; AUD-001 through AUD-003 are settled in later sections.
- No implementation, workflow, branch or release changes were made during this review slice.


---

## 12. Creative integrations, release workflow, and test traceability — review slice 5

**Audit baseline:** `3314561dd7c4b06c1d57e0c65595161884671cf3`  
**Scope inspected:** FFmpeg audiovisual rendering and audio mix plan, OpenTimelineIO interchange, production-package/Resolve handoff, Creative integration tests and documentation, wheel/sdist CI, PyPI publishing workflow, and current push CI result.

### Verified observations

- FFmpeg remains an optional host-installed executable; the Python package does not add it as a mandatory dependency. The backend stages media through the host asset-reader contract, invokes FFmpeg with `shell=False`, uses a confined temporary directory, exposes output only after success, and supports cancellation.
- Audio mixing is represented by a deterministic immutable plan. The reviewed documentation specifies stereo output, supported sample rates, track/clip gain and pan semantics, fades, mute handling, and video-duration alignment.
- OpenTimelineIO remains an optional extra. The adapter uses namespaced metadata for exact Purple Idiot round-trip fields and rejects unsupported metadata rather than silently claiming preservation.
- Production packages are checksum-verified and path-confined before the manual Resolve handoff. The Resolve adapter does not launch Resolve or mutate an external project; imported timelines are returned as proposals for host review.
- Focused tests exist for FFmpeg, audio mixing, OTIO, production-package verification, Resolve handoff, and end-to-end production integration.
- The current push CI run for the audit baseline completed successfully. This confirms that run only; it does not establish that a release tag was tested.
- The publishing workflow checks that the selected tag matches the package version, builds wheel/sdist, runs `twine check`, and publishes through PyPI Trusted Publishing. It does not run the unit/integration suite or verify a successful CI run for the checked-out tag commit.
- The FFmpeg backend test module defines `make_audiovisual_request`, `test_audio_tracks_are_mixed_and_mapped_to_audiovisual_output`, and `test_render_profile_validates_audio_output_settings` twice in the same test class. Python retains only the later definition for each name; the earlier test/helper definitions are silently replaced.
- No separate top-level `examples/` directory exists in the audited repository tree. This is recorded as an inventory observation, not as a defect by itself.

### New findings

| ID | Area | Finding | Priority | Status |
| --- | --- | --- | --- | --- |
| AUD-005 | Release assurance | PyPI publishing workflow did not validate the exact tag commit before publication | Medium | Closed |
| AUD-006 | Creative FFmpeg tests | Duplicate method definitions silently replaced earlier test/helper definitions in the same class | Low | Closed |

#### AUD-005 — Release workflow does not validate the checked-out tag with CI

**Evidence**

- `.github/workflows/build.yml` runs on pushes to `main`, pull requests targeting `main`, and manual dispatch; it does not declare a tag-push trigger.
- `.github/workflows/publish.yml` checks out the release tag (or manually supplied tag), verifies that the tag text matches the version in `pyproject.toml`, builds wheel and source distribution, runs `python -m twine check dist/*`, and publishes.
- The publishing workflow contains no unit/integration test step and does not query or require a successful CI check for the exact checked-out tag SHA.
- The inspected `main` branch metadata reports branch protection disabled, with no required status checks configured.

**Impact**

A version-matching tag can reach the PyPI publishing step after packaging validation even if the exact tagged source has not passed the repository test suite. A passing CI run on a different `main` commit is not proof that the tag's commit passed tests.

**Required settlement action**

Add a release gate that tests the exact checked-out tag commit before publishing, or require and verify a successful CI workflow run/status for that exact commit. Keep the version/tag check and Trusted Publishing environment controls.

**Acceptance**

A release attempt for a tag whose test suite fails cannot reach the PyPI publish step; a successful release records the tested tag SHA and the successful validation run.

**Classification note**

This is a release-assurance gap, not evidence that a release has been published incorrectly or that the current package build is broken. No release or PyPI action was performed during this audit.

#### AUD-006 — Duplicate FFmpeg test definitions are silently shadowed

**Evidence**

- In `tests/test_creative_ffmpeg_backend.py`, `make_audiovisual_request` is defined at lines 83 and 196.
- `test_audio_tracks_are_mixed_and_mapped_to_audiovisual_output` is defined at lines 138 and 251.
- `test_render_profile_validates_audio_output_settings` is defined at lines 167 and 284.
- These definitions occur in the same class body. The later definitions replace the earlier names at class creation, so unittest discovers only the surviving test methods and the earlier helper/test bodies are not executed.

**Impact**

The file gives a misleading impression of duplicated coverage, and future edits to the earlier definitions would have no effect on the executed suite. This makes test maintenance and coverage review less reliable.

**Required settlement action**

Consolidate each duplicate into one canonical helper/test definition, retaining the strongest assertions and removing the shadowed copies.

**Acceptance**

Each intended test method has exactly one definition, and unittest discovery runs the consolidated FFmpeg test cases.

**Classification note**

This is a low-priority test-maintenance and coverage-clarity issue. It does not establish a defect in FFmpeg runtime behavior.

### Review-slice outcome

- Creative production integrations and their focused documentation/tests were reviewed; no confirmed new runtime defect was established in the inspected paths.
- AUD-005 and AUD-006 were added in this review slice. AUD-005 was settled by PR #150 and AUD-006 by PR #154.
- Current audit-baseline push CI is successful; the release-tag validation gap remains open.
- No implementation, workflow, branch, tag, version, release, or PyPI changes were made. Branch preservation remains in force; no deletions are authorized before Round 1 full design deployment is complete.


---

## 13. Public documentation and release-claim traceability — review slice 6

**Audit baseline:** `369e9825af6e9e5f52e24005648afa094dc34ed0`  
**Scope inspected:** README project status and module descriptions, roadmap milestone status, public API documentation examples and milestone sections, changelog scope claims, and release-readiness report commit/CI evidence.

### Verified observations

- README accurately describes FRS as a provider-neutral configuration/contracts/backend boundary and explicitly says concrete capture/inference backends are not bundled.
- README accurately describes the supported Creative production integrations: optional FFmpeg, OTIO interchange, portable packages, and manual Resolve handoff. It states that Resolve scripting is deferred.
- The roadmap records M27–M34 as completed and retains M35.3 as in progress, M35.4 and M35.5 as planned. It does not mark M35 complete.
- The public API guide contains usage sections for Creative rendering/audio/OTIO/Resolve and FRS, with explicit limitations for optional dependencies and external backends.
- The release-readiness report explicitly states that the complete end-to-end creator workflow is not implied by the existing foundations, and that no live FRS backend or concrete image-generation provider is included.
- Existing documentation findings DOC-001, DOC-005, and DOC-007 remain relevant: the release report's reviewed commit/CI evidence is older than current main; the changelog still lacks accurate M35/FRS implementation-boundary entries; and the README project-status paragraph stops at M34 without identifying the M35 foundation.
- No independent examples directory exists in the current repository tree; API documentation is the principal usage-example source.

### New finding

| ID | Area | Finding | Priority | Status |
| --- | --- | --- | --- | --- |
| AUD-007 | Changelog scope accuracy | Creative release summary called the current capabilities an “end-to-end production workflow,” overstating the implemented Creative scope | Medium | Closed |

#### AUD-007 — Changelog overstates end-to-end Creative workflow completeness

**Evidence**

- `CHANGELOG.md` under `0.2.0 — Alpha / Creative` describes an “End-to-end production workflow spanning concept, story, screenplay, characters, scenes, storyboards, assets, editing, audio, rendering, and production handoff.”
- `docs/release-readiness-report.md` under “Current implementation boundary / Core, AI, and Creative” states that Character Studio/runtime/host capabilities remain subject to documented implementation boundaries and that a complete end-to-end creator workflow is not implied by the foundations.
- The roadmap separately identifies further Creative production integrations as planned and retains M35 image-generation acceptance work as incomplete.

**Impact**

The changelog can lead users to interpret the Creative module as a fully integrated creator product, rather than a set of substantial production foundations and explicit handoff integrations with documented boundaries. This is a release-description accuracy issue, not evidence that the implemented screenplay, timeline, audio, rendering, or handoff components are absent.

**Required settlement action**

Replace the “end-to-end production workflow” claim with wording that describes the implemented Creative foundations and supported handoffs without implying a complete integrated creator experience. Keep the release-readiness report as the authority for remaining implementation boundaries.

**Acceptance**

The changelog's Creative summary agrees with README, roadmap, API documentation, and release-readiness boundaries; it does not imply a complete end-to-end creator workflow or unsupported automation.

**Classification note**

This is a medium-priority public-claim and release-documentation consistency issue. No package, code, release, or publication action was performed.

### Review-slice outcome

- README, roadmap, API guide, changelog, and release-readiness claims reviewed for scope consistency.
- AUD-007 added. DOC-001, DOC-005, DOC-007 and AUD-001 through AUD-006 remain tracked; no duplicate entries were created for the existing documentation findings.
- No code, documentation outside this append-only register update, workflow, branch, tag, version, release, or PyPI changes were made.
- Branch preservation remains in force; no deletions are authorized before Round 1 full design deployment is complete.



---

## 14. Architecture/API audit document freshness — review slice 7

**Audit baseline:** `3ea1da091bdc0cf4d8c471b84ab4b16257ab15e6`  
**Scope inspected:** `docs/architecture-api-audit.md` claims about public namespaces, optional dependency extras, and build/CI coverage, compared with package exports, `pyproject.toml`, and `.github/workflows/build.yml`.

### Verified observations

- `docs/architecture-api-audit.md` says the public API is exposed through `idiot`, `idiot.core`, `idiot.ai`, and `idiot.creative`. The current package also exposes the FRS API through `idiot.frs` and selected top-level `idiot` exports; `tests/test_public_api.py` imports and checks `idiot.frs`.
- The audit document lists only the `otio` and `studio` optional extras. Current `pyproject.toml` also declares the `images` extra with Pillow.
- The audit document's CI summary omits the current dedicated image-extra clean-wheel installation check. The workflow installs the Studio and image extras and checks the wheel's image integration separately.
- This is a stale audit-document description, not evidence that the FRS namespace, image extra, or CI checks are missing.

### New finding

| ID | Area | Finding | Priority | Status |
| --- | --- | --- | --- | --- |
| AUD-008 | Architecture/API audit freshness | The architecture/API audit document understated the current public namespace and optional-extra/CI coverage | Low | Closed |

#### AUD-008 — Architecture/API audit document understates current package surface

**Evidence**

- `docs/architecture-api-audit.md`, “Public API review,” names only `idiot`, `idiot.core`, `idiot.ai`, and `idiot.creative`.
- `src/idiot/frs/__init__.py` defines the public FRS exports; `src/idiot/__init__.py` re-exports FRS types; and `tests/test_public_api.py` imports `idiot.frs` and validates its declared exports.
- `pyproject.toml` declares `images = ["Pillow>=10"]` in addition to `otio` and `studio`.
- `.github/workflows/build.yml` installs the optional image dependency and validates the image extra from the built wheel.

**Impact**

The audit document no longer accurately inventories the public module surface or optional packaging checks. This can mislead future reviewers about what is shipped and which optional integrations have automated installation coverage.

**Required settlement action**

Update the architecture/API audit document to include the FRS public namespace and the `images` optional extra, and describe the current Studio and image-extra checks accurately. Preserve the distinction between automated package installation checks and real external-provider/application acceptance.

**Acceptance**

The document's public namespace list, optional-extra inventory, and CI summary match the current source, package metadata, and workflow. It does not overstate live FRS, image-provider, or external-application integration.

**Classification note**

Low-priority documentation freshness issue. No implementation, workflow, release, or publication change is required to correct the document.

### Review-slice outcome

- Public namespace, optional-extra, and CI descriptions compared against current package source and workflow.
- AUD-008 added. Existing DOC-001 through DOC-007 and AUD-001 through AUD-007 remain tracked; no duplicate finding was created for existing M35/image-generation documentation boundaries.
- The push-triggered CI run for the audit baseline commit `3ea1da091bdc0cf4d8c471b84ab4b16257ab15e6` completed successfully (run `47372195695`). This confirms the current workflow run, not the unclosed packaging-coverage finding AUD-001.
- No implementation, workflow, branch, tag, version, release, or PyPI changes were made.
- Branch preservation remains in force; no deletions are authorized before Round 1 full design deployment is complete.


---

## 15. Studio optional dependency compatibility — validation-discovered finding

**Validation baseline:** PR #148 head `bf86b5d936e3175153b022ad768bb853029fb3c9`  
**Scope inspected:** CI matrix failure after unbounded resolution of the optional Studio dependencies.

### Verified observations

- The Studio extra previously declared `fastapi>=0.110` and `uvicorn>=0.27` without constraining FastAPI's OpenTelemetry API dependency.
- The successful main-baseline CI run #493 resolved `fastapi 0.165.1` with `opentelemetry-api 1.45.3` and passed the 651-test suite on Python 3.12.
- The PR validation run #47392033194 resolved `opentelemetry-api 1.46.0` with FastAPI 0.162.5/0.165.1 on Python 3.10–3.13. Four Studio HTTP tests failed with `TypeError: get_logger() takes 1 positional argument but 3 positional arguments (and 1 keyword-only argument) were given`.
- Python 3.9 resolved FastAPI 0.128.8 without the affected telemetry path and passed the same suite.
- FastAPI's telemetry adapter calls OpenTelemetry's `get_logger` with positional version/provider arguments. OpenTelemetry API 1.46.0 exposes the changed keyword-only signature; 1.45.3 retains the positional signature used by the installed FastAPI versions.

### New finding

| ID | Area | Finding | Priority | Status |
| --- | --- | --- | --- | --- |
| AUD-009 | Studio optional dependency compatibility | Unbounded Studio dependency resolution permitted an OpenTelemetry API version incompatible with the FastAPI telemetry call used by the Studio test host | Medium | Closed |

#### AUD-009 — Studio optional dependency set is not version-compatible

**Impact**

A clean installation of the Studio extra can resolve a dependency combination that breaks Studio HTTP requests and causes the CI suite to fail on Python 3.10–3.13. This is dependency-resolution drift, not a defect in the documentation changes or the Studio route handlers.

**Required settlement action**

Constrain the Studio extra to a compatible OpenTelemetry API range, or update the FastAPI integration once a compatible upstream release is available. Add validation through the full supported Python matrix.

**Proposed compatibility bound**

`opentelemetry-api>=1.44,<1.46; python_version >= '3.10'` in the `studio` optional extra. OpenTelemetry API 1.44+ requires Python 3.10+, while Python 3.9 resolves an older FastAPI release that does not use the affected telemetry path.

**Acceptance**

A clean install of `purple-idiot[studio]` resolves a compatible OpenTelemetry API and all Studio HTTP tests pass on Python 3.9–3.13. The resolved versions are visible in CI logs.

**Classification note**

Medium-priority dependency compatibility issue discovered by the settlement PR's CI. The compatibility bound is being tested; AUD-009 remains open until the updated matrix passes.

### Review-slice outcome

- AUD-009 added following reproducible CI failures.
- The Studio extra was updated on the settlement branch with `opentelemetry-api>=1.44,<1.46`.
- No main-branch, release, version, tag, or PyPI changes were made.
- Branch preservation remains in force; no branch deletions are authorized before Round 1 full design deployment is complete.


---

## 16. Settlement group 1 — public documentation and Studio dependency compatibility

**Pull request:** [PR #148](https://github.com/purple-idiot/purpleidiot/pull/148)  
**Merged commit:** `7af70ac984d8b5cebfc264adcdcc41865a0bc0da`  
**PR head validated:** `a2e757a41290ed30e4c42a7b3c5c64046dc114db`  
**CI run:** [run #47392763939](https://github.com/purple-idiot/purpleidiot/actions/runs/47392763939) — completed successfully across Python 3.9, 3.10, 3.11, 3.12, and 3.13.

### Settled findings

| Finding | Settlement | Evidence |
| --- | --- | --- |
| DOC-001 | Release-readiness report now identifies the exact implementation review baseline and its successful CI run; release decision remains conditional | Report records baseline `3d386999e9197a08cf4c8c4e577e3161002800bc` and successful run #493 |
| DOC-002 | M35.3 marked complete; M35.4 remains planned and M35.5 is in progress | Updated `docs/roadmap.md` |
| DOC-003 | Image-generation guide distinguishes implemented contracts/service and asset handoff from the incomplete Character Studio workflow | Updated `docs/image-generation.md` and `docs/api.md` |
| DOC-004 | FRS foundation and explicit remaining backend work recorded in roadmap | Updated `docs/roadmap.md` |
| DOC-005 | Changelog now describes shipped M35/FRS foundations and limitations without claiming an end-to-end creator product | Updated `CHANGELOG.md` |
| DOC-006 | Architecture documents `AIService.images`, provider registration, Creative asset handoff and remaining UI limitations | Updated `docs/architecture.md` |
| DOC-007 | README project status now reflects M35 and the FRS implementation boundary | Updated `README.md` |
| AUD-007 | Unsupported end-to-end Creative workflow claim removed from changelog | Updated `CHANGELOG.md` |
| AUD-008 | Architecture/API audit now lists `idiot.frs`, the `images` extra and current CI checks while retaining AUD-001 coverage gaps | Updated `docs/architecture-api-audit.md` |
| AUD-009 | Studio extra now constrains OpenTelemetry API to `>=1.44,<1.46` on Python 3.10+; Python 3.9 retains its compatible dependency resolution | Updated `pyproject.toml`; full CI matrix passed |

### AUD-009 validation detail

The initial PR run exposed four Studio HTTP test failures on Python 3.10–3.13 when the resolver selected OpenTelemetry API 1.46.0. The compatibility bound was refined with a Python-version marker because OpenTelemetry API 1.44+ does not support Python 3.9. The final run resolved OpenTelemetry API 1.45.3 on Python 3.10+ and ran all 651 unit tests successfully on every supported Python version. Python 3.9 resolved FastAPI 0.128.8 without the OpenTelemetry API dependency and also passed all 651 tests.

### Current open findings

None — all registered DOC-001 through DOC-007 and AUD-001 through AUD-009 findings are closed.

### Scope and preservation

- PR #148 changed documentation and the Studio optional dependency constraint; it did not change application runtime code, CI workflow, version, tag, release, or PyPI publication.
- PR #148 was merged only after its full supported Python matrix passed.
- No branch was deleted, no history was rewritten, and no force push was performed.
- Round 1 full design deployment branch-preservation rule remains in force.


---

## 17. Settlement group 2 — FRS and Studio package validation coverage

**Pull request:** [PR #149](https://github.com/purple-idiot/purpleidiot/pull/149)  
**Merged commit:** `7aece44056a3d91f815f272ccfc0fdce8164c9cb`  
**PR head validated:** `453d4a40a0a8ba1c38c85662714d60a6416d8bbc`  
**CI run:** [run #47393381300](https://github.com/purple-idiot/purpleidiot/actions/runs/47393381300) — completed successfully across Python 3.9–3.13.

### AUD-001 settlement

- Added FRS modules and Studio package files to the required wheel and source-distribution archive assertions.
- Added all five Studio static UI assets to the required archive-content list.
- Extended clean wheel and source-distribution import smoke tests to include `idiot.frs` and the base `idiot.studio` namespace.
- Added a clean `[studio]` wheel installation test that imports the Studio server, verifies the `purple-idiot-studio` console entry point, and confirms that `index.html`, `studio.css`, `studio.js`, `canvas.html`, and `canvas.js` are available from installed package resources.
- The complete Python 3.9–3.13 matrix passed. AUD-001 is closed.

### Scope and preservation

- CI workflow validation only; no runtime code, dependencies, version, release or publication changes.
- No branch deletions or history rewriting.
- Round 1 full design deployment branch-preservation rule remains in force.


---

## 18. Settlement group 3 — exact release-tag validation before PyPI publication

**Pull request:** [PR #150](https://github.com/purple-idiot/purpleidiot/pull/150)  
**Merged commit:** `62de38cb61de3112a6d3e1496be86095d0109e0f`  
**PR head validated:** `517af7d321a5be7a0359f5a43a0d8dc9b1e7c9ce`  
**CI run:** [run #47394126636](https://github.com/purple-idiot/purpleidiot/actions/runs/47394126636) — completed successfully across Python 3.9–3.13.

### AUD-005 settlement

- Added a release-resolution job that checks out the requested release tag and records its exact commit SHA.
- Added a full Python 3.9–3.13 test matrix against that same tag.
- Each matrix job verifies that the checked-out commit SHA matches the resolved SHA before running compile and full unit-test validation.
- The PyPI build/publish job now depends on successful completion of the entire matrix.
- The publish job checks the checked-out SHA again and refuses publication if the tag moved after validation.
- The release workflow records the tested tag, exact commit SHA, workflow run URL and Python matrix in the GitHub Actions run summary.
- Existing tag/version matching, wheel/sdist build, Twine validation, PyPI environment and Trusted Publishing behavior are preserved.

AUD-005 is closed based on workflow inspection and passing PR CI. No release tag was created or dispatched, no GitHub release was published, and no PyPI upload was attempted. The actual publication path remains gated on a separately approved release.

### Scope and preservation

- Release workflow only; no version, tag, release, artifact or PyPI changes.
- No branch deletions or history rewriting.
- Round 1 full design deployment branch-preservation rule remains in force.


---

## 19. Settlement group 4 — complete memory vector-index pagination

**Pull request:** [PR #151](https://github.com/purple-idiot/purpleidiot/pull/151)  
**Merged commit:** `71025aa6404677378729b2f63cb7cb53ef36896a`  
**PR head validated:** `7b84673fc9a2ef7a728566141588c79cd2c7c7fd`  
**CI run:** [run #47395023720](https://github.com/purple-idiot/purpleidiot/actions/runs/47395023720) — completed successfully across Python 3.9–3.13, with 655 tests passing on each version.

### AUD-002 settlement

- Added validated offset pagination to the memory-store protocol, `MemoryService.list()`, and `SQLiteMemoryStore.list()`.
- Replaced the one-million-record enumeration ceiling in `MemoryVectorIndex.clear()`, `purge_expired()`, and `rebuild()` with bounded page iteration.
- The page size is 1,000; tests patch it to two to prove multiple-page behavior without million-record fixtures.
- Clear and expiry purge remove vectors in pages before deleting authoritative records. A vector-store failure therefore does not first erase the authoritative source memories.
- Expiry scanning and authoritative expiry deletion use the same timestamp cutoff.
- Tests verify rebuild idempotency, multi-page clear, multi-page expiry purge, and owner/namespace isolation.

AUD-002 is closed. No schema migration, dependency, version, release, or publication change was made.

### Scope and preservation

- No branch deletions or history rewriting.
- Round 1 full design deployment branch-preservation rule remains in force.


---

## 20. Settlement group 5 — recursive immutability for RAG and vector metadata

**Pull request:** [PR #152](https://github.com/purple-idiot/purpleidiot/pull/152)  
**Merged commit:** `4b950a26284142fa5360e70d261bf46cb885ee52`  
**PR head validated:** `67b45d3d1ccd8b2b4d90ee4a2d87d3f3ec13af93`  
**CI run:** [run #47396116850](https://github.com/purple-idiot/purpleidiot/actions/runs/47396116850) — completed successfully across Python 3.9–3.13, with 657 tests passing on each version.

### AUD-003 settlement

- Replaced shallow `MappingProxyType(dict(metadata))` wrappers with the shared recursive `freeze_json_value()` helper in `Document`, `DocumentChunk`, `DocumentCatalogEntry`, and `VectorRecord`.
- Nested dictionaries are copied into immutable mappings; nested lists and tuples become immutable tuples. Invalid non-JSON values, non-finite numbers, non-string object keys and circular references are rejected at the record boundary.
- Updated SQLite vector and document-catalogue serialization to use `thaw_json_value()` before JSON encoding, preserving nested metadata persistence.
- Added tests for mutation of retained input references and nested values exposed by all four record types.
- Added SQLite RAG/catalogue and vector-record persistence/reload checks for nested metadata.
- An existing test was updated to assert that non-JSON metadata is rejected at record construction rather than later during SQLite upsert.
- Full Python 3.9–3.13 CI passed; 657 tests passed on each supported version.

AUD-003 is closed. No schema migration or dependency change was required.

### Scope and preservation

- Metadata validation, immutability and persistence only.
- No branch deletions or history rewriting.
- Round 1 full design deployment branch-preservation rule remains in force.


---

## 21. Settlement group 6 — FRS numeric contract validation

**Pull request:** [PR #153](https://github.com/purple-idiot/purpleidiot/pull/153)  
**Merged commit:** `1807de6b5a9e7521b742494007701aa23877c9c3`  
**PR head validated:** `a761439e2f51084c65e39b799ddd0b46f6844f9b`  
**CI run:** [run #47396725237](https://github.com/purple-idiot/purpleidiot/actions/runs/47396725237) — completed successfully across Python 3.9–3.13, with 660 tests passing on each version.

### AUD-004 settlement

- FRS frame width, frame height and target FPS require positive integer values; booleans and floats are rejected.
- Detection interval requires a positive finite numeric value and is normalized to float.
- Face-detection timestamps are documented and validated as finite, non-negative UTC Unix-epoch seconds.
- Detection and match confidence values require finite numeric values in the inclusive range `[0, 1]`; booleans are rejected.
- Bounding-box coordinates reject booleans and are normalized to a tuple.
- Tests cover the invalid type and non-finite boundaries and pass across all supported Python versions.

AUD-004 is closed. No camera backend, inference, tracking, biometric storage, schema migration, dependency, release or publication change was made.

### Scope and preservation

- FRS configuration/contracts, tests and architecture documentation only.
- No branch deletions or history rewriting.
- Round 1 full design deployment branch-preservation rule remains in force.


---

## 22. Settlement group 7 — FFmpeg test definition deduplication

**Pull request:** [PR #154](https://github.com/purple-idiot/purpleidiot/pull/154)  
**Merged commit:** `c8eb93e910b073800f004395e8a88d901d63d61c`  
**PR head validated:** `1612548a76ec668c1b331ba615794706e0c6552c`  
**CI run:** [run #47397242502](https://github.com/purple-idiot/purpleidiot/actions/runs/47397242502) — completed successfully across Python 3.9–3.13, with 660 tests passing on each version.

### AUD-006 settlement

- Removed the second definitions of `make_audiovisual_request`, `test_audio_tracks_are_mixed_and_mapped_to_audiovisual_output`, and `test_render_profile_validates_audio_output_settings` from `FFmpegBackendTests`.
- Retained one canonical helper and one definition of each test.
- Kept the stronger original audio-mix assertions, including exact argument ordering for audio mapping, audio codec, sample rate, channel count and output duration.
- Confirmed each of the three names now has exactly one definition in the file.
- Full Python 3.9–3.13 CI passed; 660 tests passed on each supported version.

AUD-006 is closed. No production FFmpeg implementation was changed.

### Scope and preservation

- Test maintenance only.
- No branch deletions or history rewriting.
- Round 1 full design deployment branch-preservation rule remains in force.


---

## 23. M35.6.1 — Real image provider integration inventory

**Pull request:** [PR #155](https://github.com/purple-idiot/purpleidiot/pull/155)  
**Plan:** [M35.6 provider acceptance plan](character-studio-m35.6-provider-acceptance-plan.md)

### Review findings

- Confirmed the provider-neutral image-generation request/response contract and explicit image-provider registry are already implemented in `idiot.ai`.
- Confirmed the Studio visual proposal workflow uses the provider-neutral service and requires explicit reference-image capability before variation requests.
- Confirmed existing image-generation tests use a fake provider; no concrete image provider adapter is bundled or claimed.
- Confirmed the existing OpenAI-compatible text provider is not an image provider and must not be assumed to support image generation.
- Recorded concrete adapter requirements for credentials, timeouts, concurrency, rate limits, safe remote image retrieval, response validation, redaction, reference conditioning, and opt-in real-provider tests.

### Phase status

- M35.6.1 repository inventory and acceptance plan: complete.
- M35.6.2 selected provider adapter: blocked on provider selection and host configuration.
- M35.6.3 real-provider smoke/reference-conditioning acceptance: pending adapter implementation.
- M35.6.4 Character Studio end-to-end and Python 3.9–3.13 CI closeout: pending.

### Scope and preservation

- Documentation and roadmap status only; no provider code, SDK dependency, credentials, or network behavior added.
- PR #155 remains open and unmerged.
- No release, schema migration, or canonical character-profile change.


### M35.6.2 — Self-hosted runtime decision

- Project owner confirmed self-hosting as the required operating model.
- Selected ComfyUI as the local inference runtime, accessed through its documented HTTP/WebSocket API.
- Adapter design uses named/versioned workflow profiles; reference-image capability must be declared and tested per workflow.
- No personal workstation is a framework-wide target or acceptance requirement. The consuming application/deployment operator supplies and manages the ComfyUI host, model weights, custom nodes, workflow profiles, and lifecycle.
- No provider SDK, model weights, credentials, custom nodes, or generated images are added to the repository at this stage.
- Local endpoint defaults to loopback. Non-loopback exposure requires a separate security review.
- Hardware capability discovery and profile assessment are framework utilities for host policy; they do not make Purple Idiot a desktop installer or autonomous model manager.


### M35.6.2 — Host-controlled runtime and hardware boundary

- Purple Idiot is a reusable developer framework, not a desktop image-generation application or model installer configured around one person's PC.
- The consuming application/deployment operator supplies and manages the ComfyUI service, model weights, custom nodes, versioned workflows, storage, and runtime lifecycle.
- Optional hardware inventory and profile assessment expose local capability facts to host policy; they do not install, download, launch, or silently switch models.
- Lightweight and quality are host-defined profile labels, not hardcoded framework tiers or guaranteed model choices.
- Hardware discovery is local and privacy-preserving. Do not transmit hardware inventory or device identifiers.
- Exact model/workflow requirements remain uncommitted until representative host-environment benchmarks establish reliable requirements.
- A profile is not marked compatible solely from GPU model name; use explicit requirements and measured backend/workflow behavior.


### M35.6.2a — Local hardware discovery implementation

- Added `src/idiot/ai/image_runtime.py` with local hardware facts, NVIDIA CUDA discovery, profile validation/assessment, and priority-based selection.
- Added `tests/test_image_runtime.py` covering resource thresholds, missing/unknown GPU, free versus total VRAM, benchmark gating, CPU profiles, duplicate IDs, privacy-safe report shape, and detector fallback.
- The profile selector fails closed: pending/unbenchmarked profiles cannot be auto-selected.
- The model candidates are FLUX.1 Schnell (lightweight) and Qwen-Image (quality); minimum requirements and reference-image support remain unverified until measured against pinned ComfyUI workflows.
- Detector currently has an NVIDIA `nvidia-smi` probe only. AMD ROCm, Apple Metal, Intel and CPU inference are not yet declared supported.
- Local focused test run: 14 tests passed. Added multi-GPU and available-system-RAM regression checks. Added a multi-GPU regression check so VRAM requirements must be met by the same accelerator. This is not a substitute for full repository CI.


### M35.6.2a — Cross-vendor local hardware inventory

- Extended `idiot.ai.image_runtime` with optional AMD ROCm, Intel XPU-SMI and macOS System Profiler probes, preserving the NVIDIA CUDA probe.
- AMD VRAM is accepted only from explicit byte-valued fields. Intel/Apple/Windows inventory memory is intentionally unknown; Apple unified memory and Windows WMI AdapterRAM are not labelled as reliable dedicated VRAM.
- Vendor probes use fixed command arguments, no shell, finite timeouts and bounded output parsing. Unknown schemas do not produce guessed hardware values.
- Added parser tests for AMD byte fields, invalid memory units, Intel device names/duplicate rows, macOS Apple/AMD model names and malformed JSON.
- The module still does not certify model runtime compatibility. Each ComfyUI model/workflow profile needs pinned dependencies and real benchmark evidence before it can be auto-selected.
- Twenty-five focused hardware/profile tests are present; full repository CI is required to validate the complete supported Python matrix.


### M35.6.2c — ComfyUI adapter implementation

- Added `src/idiot/ai/comfyui_provider.py` implementing the existing image-provider protocol through ComfyUI API-format workflows.
- Workflow profile binds only declared node inputs and a declared output node. Reference-image support requires explicit LoadImage input bindings.
- Hardware selection helper requires a benchmark-validated profile and exact profile/model/backend/reference-capability agreement before registering the provider.
- Loopback-only HTTP boundary; no redirects; no arbitrary output URLs/paths; finite timeouts; bounded concurrency; no generation retries; image/JSON byte limits; safe descriptor and signature validation.
- Reference uploads are stored in ComfyUI's input area and persist until host/operator cleanup. No hidden deletion is attempted.
- Added 20 deterministic fake-transport tests for prompt mapping, reference upload, history polling, output retrieval, timeout interruption, malformed responses, byte limits, redirect policy and hardware-profile registration. Together with 25 hardware/profile tests, all 45 focused tests passed in the 726-test full suite and Python 3.9–3.13 matrix in CI run #665 (see sections 25–26).
- No live ComfyUI instance or model was run. Model loading, performance, image quality and real reference conditioning remain unaccepted until a controlled PC test.

## 24. Developer documentation synchronization control

**Controlled document:** `docs/user-guide.md`  
**Authority:** This master register, together with verified implementation, public API contracts, tests, and the current roadmap.

### Mandatory update rule

Whenever this register is changed, the Developer User Guide must be reviewed in the same documentation-maintenance task and updated when the register change affects developer-facing behaviour, availability, maturity, setup, limitations, security responsibilities, or examples.

The synchronization review must:

1. Compare new and changed register entries with the current user guide.
2. Check affected claims against implementation and public API; a register entry alone is not proof that a capability shipped.
3. Add newly verified developer-facing capabilities and required setup instructions.
4. Correct or qualify statements affected by regressions, deferred work, changed interfaces, or newly discovered limitations.
5. Preserve distinctions between implemented foundations, optional integrations, host-supplied backends, planned work, and release authorization.
6. Keep installation commands, package extras, import paths, Python support, and examples aligned with repository metadata and tested public APIs.
7. Verify the updated guide and its README link after committing.

A register-only administrative change with no user-facing documentation impact still requires the synchronization review; record that the guide was checked and no content change was necessary. Do not mechanically copy internal audit findings into the user guide.

### Current synchronization baseline

- The Developer User Guide is available at `docs/user-guide.md`, and the README links to it.
- M35.4 Character Studio visual proposals and approval workflow are implemented; M35.5 regression hardening is documented.
- M35.6.2a hardware inventory and M35.6.2c ComfyUI adapter are implemented. The original 45 focused tests passed in the 726-test full suite in CI run #665. The follow-up host-verified backend gate and 3 new tests passed in CI run #680: 48 focused tests within 729 total tests on each Python 3.9–3.13 matrix job, with package builds, clean installs, optional extras, and Studio asset checks also passing. Live ComfyUI/model/reference-conditioning and benchmark acceptance remain outstanding.
- No live ComfyUI server/model run or real reference-conditioning acceptance is recorded. Model profiles remain benchmark-gated; the adapter's loopback and host-supplied workflow constraints remain in force.
- The release-readiness assessment remains conditional. No version bump, tag, public release, or PyPI publication is authorized by this documentation work.
- FRS remains a provider-neutral integration boundary and is not a complete live recognition engine.

**Operating rule:** Update register → review documentation impact → reconcile the Developer User Guide → verify both documents and links. This is a continuing maintenance requirement, not a one-time task.


---

## 24. Phase 1 — Core runtime characterization and release-blocking findings

**Audit branch:** `test/phase1-core-runtime-characterization`  
**Pull request:** [PR #156 — Phase 1 core runtime characterization](https://github.com/purple-idiot/purpleidiot/pull/156)  
**Review baseline:** `69c619129e6880218202ae5e996d09f8504fee7a`  
**Latest characterization commit at record update:** `ea8e48ffcd4873ecd494504e91b303bf253c99af`  
**Latest characterization CI:** [run #47452183325](https://github.com/purple-idiot/purpleidiot/actions/runs/47452183325) — successful across Python 3.9–3.13; 701 tests passed per version (3,505 matrix executions).  
**Status:** Audit in progress; Phase 1 not accepted. CORE-001 has a CI-verified correction on the draft audit branch; not merged to main.

### CORE-001 — Runtime lifecycle is unsafe under concurrent and re-entrant calls

**Priority:** Critical / Phase 1 release blocker  
**Area:** `src/idiot/core/runtime.py` — `Runtime.start()`, `Runtime.stop()`, module registration and lifecycle event publication  
**Status:** Implemented and regression-verified on PR #156; not yet merged to `main`.

**Original finding**

The baseline implementation had no transitional states or lifecycle synchronization. Two concurrent `start()` calls could initialize a module twice and publish duplicate `runtime.started` events. Re-entrant startup could initialize a module twice while retaining only one shutdown entry. A module could register another module or call `stop()` during initialization, creating an incomplete startup sequence or contradictory lifecycle events.

**Impact**

Duplicate module initialization could duplicate background workers, camera sessions, model loads, open handles, subscriptions, or other external resources. Incomplete lifecycle tracking could leave resources unclosed or produce contradictory lifecycle observations. This was correctly classified as a core reliability release blocker.

**Implemented correction**

- Added explicit `STARTING` and `STOPPING` states.
- Added a runtime lifecycle `RLock` to serialize concurrent lifecycle operations.
- Added a transition guard so recursive lifecycle calls from module hooks or lifecycle observers are rejected with `RuntimeStateError` instead of re-entering the transition.
- Concurrent `start()` calls serialize; after the first successful startup, subsequent calls observe `RUNNING` and return idempotently.
- A concurrent `stop()` waits for startup to finish, then performs shutdown.
- The runtime-owned `ModuleRegistry` holds the runtime lifecycle lock across registration and discovery and rejects mutations after startup begins, including direct calls through `runtime.modules.register()` and `runtime.modules.discover()`.
- Dependency resolution remains before `STARTING`, preserving the repair-and-retry behavior for missing dependencies.
- Initialization rollback continues in reverse order and attempts cleanup of the module whose initialization raised.

**Regression evidence**

- `test_concurrent_start_calls_initialize_module_once`
- `test_concurrent_stop_waits_for_start_and_runs_once`
- `test_reentrant_start_is_rejected_and_rolls_back`
- `test_module_cannot_stop_runtime_during_initialization`
- `test_module_registration_is_rejected_during_initialization`
- `test_direct_module_registry_registration_is_rejected_during_initialization`
- `test_lifecycle_observer_cannot_reenter_transition`

**Validation**

- Runtime lifecycle correction commit: `2b43e9f4e427751c8f19c6e42a8d5abd38957766`.
- Runtime-owned registry guard commits: `ec108ed28a23a18188baa78d076662339706086a` and `3d7d223a12cd73e8b9ddf25be8e36f92856fe108`.
- Regression-test commits: `714ff8ef95cff8a4b85c810edf68c2cb4d3baec4` and `ea8e48ffcd4873ecd494504e91b303bf253c99af`.
- CI run: [run #47452183325](https://github.com/purple-idiot/purpleidiot/actions/runs/47452183325) — all five Python 3.9–3.13 jobs passed.
- Python 3.9 log confirms `Ran 701 tests` and `OK`; all five jobs also completed packaging, clean-install and optional-extra checks.

**Remaining qualification**

CORE-001 is corrected and regression-verified on the audit branch, not yet merged or deployed from `main`. The PR remains draft. CORE-002 through CORE-006 have also been corrected or explicitly dispositioned in their sections below. Phase 1 as a whole remains pending final review, explicit acceptance, merge approval, and post-merge `main` CI.

**Acceptance evidence required for final closure:** documentation-sync CI passes; the PR receives review and is merged only after approval; post-merge `main` CI passes on Python 3.9–3.13.
### CORE-002 — Discovery can leave partial module registration

**Priority:** Medium  
**Status:** Implemented and regression-verified on PR #156; not yet merged to `main`.

**Original finding**

The baseline implementation registered each discovered entry point immediately. If a later entry point failed to load or validate, earlier modules from the same discovery call remained registered.

**Implemented correction**

- Discovery now stages modules in an isolated `ModuleRegistry` seeded with the existing registrations.
- All entry points must load, instantiate and pass duplicate/contract validation before the live registry is updated.
- If any load or registration fails, the original live registry remains unchanged.
- External side effects performed by third-party entry-point loading or constructors cannot be rolled back; the atomic guarantee applies to registry state.

**Regression evidence**

- `test_discovery_failure_does_not_register_partial_modules`
- `test_discovery_duplicate_does_not_commit_staged_modules`
- Existing modern and legacy entry-point API compatibility tests remain in the suite.

**Validation**

- Discovery correction commit: `7fc3e138ae673a65a459ed54bf45663fc0ed106b`.
- Regression-test commit: `e737520fc1fe0fb76104b029c62ba6e10cae775d`.
- CI run: [run #47450529602](https://github.com/purple-idiot/purpleidiot/actions/runs/47450529602) — all five Python 3.9–3.13 jobs passed; Python 3.9 log confirms 695 tests and `OK`.

**Acceptance evidence required for final closure:** documentation-sync CI passes; PR review and merge occur only after approval; post-merge `main` CI passes across Python 3.9–3.13.
### CORE-003 — Lifecycle observer exceptions affect caller-visible outcomes

**Priority:** Medium  
**Status:** Contract defined, correction implemented and CI-verified on PR #156; not yet merged to `main`.

**Defined contract and correction**

- Lifecycle state is changed before the corresponding `runtime.started` or `runtime.stopped` event is published. An observer exception can therefore reach the caller after the transition has completed.
- EventBus remains fail-fast: a handler exception aborts delivery to later handlers in that publication snapshot and propagates to the publisher.
- If a `runtime.stopped` observer fails and module shutdown also produced errors, the observer exception is appended to the `RuntimeShutdownError.errors` aggregate and chained as its cause. It no longer masks module cleanup failures.
- If no module shutdown errors occurred, a stopped-observer exception is propagated directly.

**Regression evidence**

- `test_stopped_event_exception_is_included_in_shutdown_aggregation`
- `test_stop_event_handler_exception_leaves_runtime_stopped`
- Event dispatch snapshot and fail-fast characterization tests.

**Validation:** [CI run #47451012729](https://github.com/purple-idiot/purpleidiot/actions/runs/47451012729) passed across Python 3.9–3.13; Python 3.9 reports 696 tests and `OK`.

**Disposition:** Observer exceptions are not silently swallowed. The caller-visible state and fail-fast dispatch semantics are now explicit and tested.


### CORE-004 — Rollback and context-manager exception contracts are ambiguous

**Priority:** Medium  
**Status:** Correction implemented and CI-verified on PR #156; not yet merged to `main`.

**Defined contract and correction**

- Startup rollback attempts shutdown in reverse order for all modules whose initialization was attempted, including the module whose initialization raised.
- Rollback continues after individual cleanup failures.
- `RuntimeStartError.cleanup_errors` exposes all rollback cleanup exceptions as a tuple; the original initialization exception remains the `__cause__`.
- During context-manager exit, if the context body and shutdown both fail, the body exception remains primary and the shutdown failure is chained as its cause.
- `RuntimeShutdownError.errors` exposes module shutdown failures. A stopped-event observer failure is included when module shutdown errors also occurred.

**Regression evidence**

- `test_startup_rollback_continues_after_shutdown_failure`
- `test_context_manager_shutdown_error_masks_body_error` (now asserts that the body error is preserved)
- `test_context_manager_preserves_body_error_when_stopped_observer_fails`
- `test_stopped_event_exception_is_included_in_shutdown_aggregation`

**Validation:** [CI run #47451012729](https://github.com/purple-idiot/purpleidiot/actions/runs/47451012729) passed across Python 3.9–3.13; Python 3.9 reports 696 tests and `OK`.


### CORE-005 — Core input validation and immutability boundaries

**Priority:** Medium  
**Status:** Corrected and regression-verified on PR #156; not yet merged to `main`.

**Implemented corrections**

- `ModuleMetadata` requires string name/version fields, a non-string iterable of dependency names, and unique non-empty string dependency values. Duplicate, whitespace-only, non-string, and self-dependency values are rejected at metadata construction.
- `ProviderRegistry` requires a non-empty string name. An explicit `None` selects the provider object's name; an explicit empty string is rejected rather than falling back.
- `Runtime` requires a non-empty string name.
- `RuntimeConfig.environment` must be a non-empty string, and `settings` must be a mapping with non-empty string keys.
- Runtime configuration recursively freezes mappings, lists, tuples, sets and frozensets. Unsupported custom objects and mutable values are rejected rather than silently retained by reference.

**Regression evidence**

- `test_module_metadata_rejects_duplicate_dependencies`
- `test_string_module_dependencies_are_rejected`
- `test_non_string_dependency_is_rejected_at_metadata_boundary`
- `test_module_metadata_rejects_non_string_dependency_and_name_fields`
- `test_provider_registry_rejects_whitespace_explicit_name`
- `test_empty_explicit_provider_name_is_rejected`
- `test_provider_registry_rejects_non_string_names`
- `test_whitespace_only_runtime_environment_is_rejected`
- `test_runtime_config_rejects_mutable_custom_objects`
- `test_runtime_config_rejects_non_string_environment_and_keys`
- `test_runtime_config_rejects_non_mapping_settings`
- `test_runtime_rejects_non_string_name`

**Validation:** [CI run #47451311468](https://github.com/purple-idiot/purpleidiot/actions/runs/47451311468) passed across Python 3.9–3.13; Python 3.9 reports 700 tests and `OK`.


### CORE-006 — Event dispatch and payload semantics

**Priority:** Low / Medium  
**Status:** Dispatch contract documented and unsubscribe registration bug corrected; all five Python CI jobs passed on PR #156. Not yet merged to `main`.

**Defined contract and correction**

- Each publication takes a snapshot of the current subscriptions. Subscriptions added during dispatch begin on the next publication; subscriptions removed during dispatch still run if present in the current snapshot.
- Handlers run in subscription order. A handler exception stops delivery to later handlers and propagates to the publisher.
- Nested publication is synchronous and depth-first.
- Duplicate subscriptions are permitted. Each unsubscribe closure now owns a unique registration token and removes only that registration; repeated calls to the same closure do not remove other duplicate registrations.
- Event payloads are shallow read-only: the outer mapping cannot be changed, but nested values are not recursively frozen. This is an explicit API boundary, not a deep-immutability guarantee.

**Regression evidence**

- `test_unsubscribe_closure_removes_only_its_own_duplicate_registration`
- `test_repeated_unsubscribe_is_safe`
- `test_unsubscribing_later_handler_during_publish_keeps_current_snapshot`
- `test_handler_subscribed_during_publish_starts_on_next_publish`
- `test_nested_event_publish_dispatches_depth_first`
- `test_event_handler_exception_stops_dispatch_to_later_handlers`
- `test_event_payload_outer_mapping_is_read_only_but_nested_list_is_mutable`

**Validation:** [CI run #47451581958](https://github.com/purple-idiot/purpleidiot/actions/runs/47451581958) passed across Python 3.9–3.13; Python 3.9 confirms 700 tests and `OK`.



---

## 25. Phase 1 — Final audit report

### 25.1 Test definition

Phase 1 evaluates the core runtime contracts and failure boundaries:

- Runtime creation, startup, shutdown and context-manager lifecycle.
- Module registration, entry-point discovery and dependency ordering.
- Runtime configuration and metadata validation.
- Provider registry naming and registration.
- Event subscription, publication snapshots, nested dispatch and failure behavior.
- Startup rollback, shutdown aggregation and exception precedence.
- Re-entrant and concurrent lifecycle operations.
- Packaging, clean wheel/source-distribution installation and optional integration checks.

### 25.2 Procedure

1. Pinned the audit to the preserved `main` baseline `69c619129e6880218202ae5e996d09f8504fee7a`.
2. Added characterization tests on `test/phase1-core-runtime-characterization` and recorded observed baseline behavior before changing contracts.
3. Implemented focused corrections on that branch only.
4. Replaced baseline-behavior assertions with regression assertions for corrected contracts.
5. Ran GitHub Actions across Python 3.9, 3.10, 3.11, 3.12 and 3.13.
6. Verified build, wheel/source distribution, clean installation, optional extras and Studio package assets as part of the matrix.
7. Reconciled architecture, API and developer user-guide documentation against the verified implementation.

**Final validation:** [CI run #47452183325](https://github.com/purple-idiot/purpleidiot/actions/runs/47452183325) — five of five Python jobs successful; 701 tests per version (3,505 matrix executions). Python 3.9 log confirms `Ran 701 tests` and `OK`.

**Execution limitation:** Verification was performed through GitHub Actions. No local checkout or local shell test run is claimed.

### 25.3 Findings

| Finding | Outcome on audit branch |
| --- | --- |
| CORE-001 — Concurrent/re-entrant lifecycle and registry mutation | Corrected with transitional states, lifecycle lock, transition guard and guarded runtime-owned registry |
| CORE-002 — Partial entry-point discovery registration | Corrected with staged, atomic registry commit |
| CORE-003 — Lifecycle observer exceptions and shutdown aggregation | Defined and tested; observer failure no longer masks module shutdown errors |
| CORE-004 — Rollback and context-manager exception precedence | Corrected; rollback cleanup errors retained and context-body exception preserved |
| CORE-005 — Core metadata/configuration validation | Corrected with strict type, name, dependency and immutable-settings validation |
| CORE-006 — Event dispatch and unsubscribe semantics | Defined/documented; unsubscribe closures now remove only their own duplicate registration; shallow payload boundary documented |

### 25.4 Pros verified

- Concurrent lifecycle callers are serialized; repeated successful startup is idempotent.
- Recursive lifecycle calls are rejected rather than silently re-entered.
- Module registration/discovery is guarded even through direct access to the runtime-owned registry.
- Entry-point registration is atomic with respect to registry state.
- Initialization and shutdown cleanup failures remain observable without losing the primary exception.
- Invalid metadata and mutable custom configuration values fail at public boundaries.
- Event dispatch snapshot and unsubscribe behavior is deterministic and covered by tests.
- The full supported Python matrix and package-install checks pass.

### 25.5 Cons and explicit residual behavior

- Event dispatch remains fail-fast: an exception from one handler prevents later handlers in that publication snapshot from running.
- Event payload immutability is shallow. Nested lists and custom objects are not recursively frozen; callers must avoid mutating shared nested payload values during dispatch.
- Lifecycle observer exceptions can still propagate after the associated state transition has completed. The behavior is now documented; shutdown observer failures are combined with module shutdown errors when both occur.
- Atomic discovery protects registry state only. Side effects performed by imported entry-point code or constructors cannot be rolled back.
- Rollback cleanup failures are retained on `RuntimeStartError.cleanup_errors`; callers should inspect this tuple when initialization fails.

### 25.6 Fixes

All six CORE findings have a correction or explicit contract disposition on the Phase 1 audit branch. The code and regression tests are not merged to `main`. No dependency, package version, release tag, public release or publication was changed.

### 25.7 Phase acceptance

**Technical audit result:** Ready for final review on the audit branch.  
**Formal Phase 1 acceptance:** Pending explicit approval.  
**Merge/release status:** PR #156 remains draft and unmerged. `main` remains untouched.  
**Next gate:** Review this report and the complete PR diff; if approved, authorize PR finalization/merge separately, then require post-merge `main` CI across Python 3.9–3.13 before Phase 1 is formally closed. Phase 2 must not begin before that gate passes.

The Developer User Guide was reviewed and synchronized with the final verified runtime, registry, configuration and event contracts.


---

## 26. TACTO development record — Phase 1 and Phase 2

TACTO is being developed on feature branch feature/tacto-module-foundation and draft PR #157. The main baseline is preserved; no merge or release is authorized by this work.

| Milestone | Delivered scope | Evidence / status |
| --- | --- | --- |
| TACTO Phase 1 | Opt-in module lifecycle, top-level export, package checks and documentation boundary | Commit d0fe27cc6c5ed2b701f0f9f71a332787c6ba79eb; Python 3.9–3.13 CI passed |
| TACTO Phase 2 | Product identity, requirements, scalar specifications, revision history and local JSON workspace | Commit `f0b92c177ccf97118891240c79bcf80344a263f7`; Python 3.9–3.13 CI passed (run #47446618227) |

Phase 2 does not claim subsystem configuration, CAD/EDA integration, BOM, verification execution, lifecycle gates, manufacturing, certification, or quality/change-control functionality. The Phase 2 test procedure covers model validation, revision increments, JSON round-trip, workspace create/open/save/list, non-empty target protection, manifest validation and path traversal rejection. The full supported Python matrix passed.


## 27. TACTO development record — Phase 3

| Milestone | Delivered scope | Evidence / status |
| --- | --- | --- |
| TACTO Phase 3 | Product subsystems; hardware/software architecture components; component interfaces and metadata; requirement references; revision tracking; transactional validation of product updates | Commit `43e0ebd030b94e9fc89a3aecd0672088d30a3124`; Python 3.9–3.13 CI passed (run #47447541928) |

Phase 3 validation procedure covers supported subsystem categories; hardware/software discipline validation; component-to-subsystem parent integrity; requirement reference integrity; duplicate-ID rejection; scalar attribute validation; JSON round-trip; revision history updates; and transactional rejection of invalid product updates without partial mutation. GitHub Actions run [#47447541928](https://github.com/purple-idiot/purpleidiot/actions/runs/47447541928) completed successfully on Python 3.9, 3.10, 3.11, 3.12 and 3.13. The run also compiled the package, built and audited wheel/source distributions, installed them in clean environments, and smoke-tested public imports. The records are descriptive architecture metadata only. No CAD/EDA editing, schematic generation, netlist validation, electrical simulation, RF/thermal simulation, software build, or compatibility verification is claimed.


---

## 28. TACTO development record — Phase 4

| Milestone | Delivered scope | Evidence / status |
| --- | --- | --- |
| TACTO Phase 4 | Structured BOM items linked to architecture components; multiple supplier sources; alternate item references; lifecycle status; quantity/unit; designators; supplier cost/currency/lead-time metadata; independent BOM revision history | Validated on feature branch at commit `9f5df78c868a794f0f7019a917e6d222cdc0e6eb`; Python 3.9–3.13 CI passed (run [#47448876963](https://github.com/purple-idiot/purpleidiot/actions/runs/47448876963)) |

Phase 4 validation procedure covers supplier cost/currency/lifecycle validation; rejection of string-valued supplier-source collections; positive finite quantities; architecture-component reference integrity; alternate reference integrity including batch additions and mutated self-references; transactional rejection without partial BOM or revision mutation; duplicate IDs and reference designator rejection; sequential BOM revision history; JSON round-trip; and workspace persistence. GitHub Actions run [#47448876963](https://github.com/purple-idiot/purpleidiot/actions/runs/47448876963) completed successfully for Python 3.9, 3.10, 3.11, 3.12 and 3.13 against the validated code commit above. The Developer User Guide was reviewed and synchronized with a concrete supplier/BOM usage example and the current validation boundaries. Supplier and costing records are descriptive metadata only. No live inventory/pricing lookup, purchase-order execution, ERP/MRP integration, landed-cost calculation, or supplier qualification is claimed.


---

## 29. TACTO development record — Phase 5

| Milestone | Delivered scope | Evidence / status |
| --- | --- | --- |
| TACTO Phase 5 | Verification cases; supported methods; ordered procedure steps; acceptance criteria; requirement/subsystem/architecture-component/BOM traceability; verification-plan revision history; transactional batch validation; schema-version-1 backward compatibility | Implementation validated at commit `e2fa394308df6f98bdd90e3d5c2a1c31bee4c7bd`; Python 3.9–3.13 CI passed (run [#47450427575](https://github.com/purple-idiot/purpleidiot/actions/runs/47450427575)); documentation synchronized at commit `2e75b7addf96cb58b97427caa0ec1ce75bd6ca75` and its Python 3.9–3.13 CI passed (run [#47450598135](https://github.com/purple-idiot/purpleidiot/actions/runs/47450598135)) |

Phase 5 test procedure covers supported verification methods; required requirement references, procedure steps and acceptance criteria; optional subsystem/component/BOM reference integrity; alignment with a requirement's declared verification method; transactional rejection of invalid cases; batch additions; duplicate IDs and revision sequencing; JSON round-trip; workspace persistence; and loading existing schema-version-1 product records without verification fields. The full Python 3.9–3.13 matrix completed successfully on the implementation commit. The initial CI run exposed two incorrect expected product-revision counts in the new tests; the assertions were corrected in the follow-up commit before the successful run. The test logs confirmed the corrected suite passed across all five Python versions.

**Scope boundary:** Verification cases are plans only. No test execution, measurements, results, evidence attachment, requirement verification status transition, defect management, or product certification is implemented in this phase.



---

## 30. TACTO development record — Phase 6

| Milestone | Delivered scope | Evidence / status |
| --- | --- | --- |
| TACTO Phase 6 | Append-only verification run records linked to a verification case and plan revision; outcomes passed/failed/blocked/inconclusive/not_run; expected and actual result; operator and environment metadata; external evidence references with type and optional SHA-256 format validation; repeat-run retention; workspace persistence and schema-version-1 backward compatibility | Implementation commit `c11880a421b53d930dda254840d9a5c46833e9bb`; Python 3.9–3.13 CI passed (run [#47466920534](https://github.com/purple-idiot/purpleidiot/actions/runs/47466920534)); developer/architecture documentation commit `e904cf491f48ec8673ed168ffeebba204d9ab3c9`; Python 3.9–3.13 CI passed (run [#47467095308](https://github.com/purple-idiot/purpleidiot/actions/runs/47467095308)) |

Phase 6 test procedure covers valid failed and passing runs for the same case; retention of prior outcomes; rejection of unknown verification cases and plan revisions; duplicate run IDs; invalid evidence types and checksum formats; rejection of string-valued evidence collections; JSON round-trip; local workspace persistence; and loading legacy schema-version-1 product documents without verification-run fields. All five supported Python CI jobs passed on both implementation and documentation commits. The implementation also corrected the TACTO service import so the existing `create_verification_case` factory resolves its model correctly.

The Developer User Guide and architecture documentation were reviewed and synchronized. The master register was reviewed against both documents; no further guide changes are needed for this register-only evidence update.

**Scope boundary:** Verification runs are operator-reported records, not a test runner. TACTO does not execute procedures, control lab instruments, capture measurements, authenticate operator identity, inspect or hash referenced evidence bytes, transition requirements to `verified`, create defects, or certify products. Evidence URIs/paths are references only; files are not copied or managed. A recorded pass is not independent proof that a physical test occurred or passed. Requirement status remains unchanged by adding a run.


---

## 31. TACTO development record — Phase 7

| Milestone | Delivered scope | Evidence / status |
| --- | --- | --- |
| TACTO Phase 7 | Lifecycle gate definitions for Concept, Feasibility, EVT, DVT, PVT and MP; stable required/optional entry and exit criteria; append-only review decisions; reviewer/rationale and criteria-met records; verification-run/evidence references; sequential approval enforcement; finality of approved gates; workspace persistence and schema-version-1 backward compatibility | Implementation commit e8f212c65001a2a6ad45f185f51b1feed5aa512e; Python 3.9–3.13 CI passed (run [#47469286923](https://github.com/purple-idiot/purpleidiot/actions/runs/47469286923)) |

Phase 7 test procedure covers lifecycle stage and criterion validation; duplicate gate stages and IDs; review-to-gate and review-to-criterion integrity; verification-run and evidence-reference integrity; rejection of approval while required criteria remain unmet; sequential stage approval; rejection of later-stage approval before the preceding gate; finality of an approved gate; append-only review history; product revision updates; JSON round-trip; local workspace persistence; and loading schema-version-1 product records without lifecycle gate fields. The final implementation CI run completed successfully on Python 3.9, 3.10, 3.11, 3.12 and 3.13.

The first Phase 7 CI attempt found a malformed serialization line; the follow-up exposed missing test imports. Both were corrected. A further hardening change made an approved gate final and added a regression test. The final code commit above passed all five supported Python jobs, including package compilation, unit tests, distribution checks, clean installation checks and public import smoke tests.

The Developer User Guide and architecture documentation were synchronized in documentation commit `89b4ed333c0a7ead1dbefbca38671e1d0e2d1573`; Python 3.9–3.13 CI passed (run [#47469465977](https://github.com/purple-idiot/purpleidiot/actions/runs/47469465977)). The Developer User Guide was then reviewed against this final register evidence update; no further content change was necessary.

**Scope boundary:** Gate decisions are human-supplied records, not automated proof of readiness. TACTO does not authenticate reviewers, determine whether criteria are truly met, enforce separation of duties, automatically change product status, authorize purchasing or manufacturing, control engineering builds, or certify products. Verification evidence references point to existing TACTO records; referenced external bytes are not independently inspected. No manufacturing execution, supplier qualification, quality/NCR/CAPA, or change-control workflow is implemented in this phase.


---

## 32. TACTO development record — Phase 8

| Milestone | Delivered scope | Evidence / status |
| --- | --- | --- |
| TACTO Phase 8 | DFM/DFA findings and dispositions; ordered manufacturing operations linked to BOM items; per-operation versioned work instructions; tooling and fixture metadata; pilot lots pinned to product and BOM revisions; production-readiness checklists and append-only human decisions; JSON/workspace persistence and schema-version-1 backward compatibility | Final implementation/test commit `e8d11fca3de90d8c8119da2ded5878684fb9d5e6`; Python 3.9–3.13 CI passed (run [#47471737016](https://github.com/purple-idiot/purpleidiot/actions/runs/47471737016)); developer/architecture documentation commit `6c07ba8d6b46e578b768e418ada7f1c0566cdacb`; Python 3.9–3.13 CI passed (run [#47471605776](https://github.com/purple-idiot/purpleidiot/actions/runs/47471605776)) |

**Test procedure:** Validate DFM/DFA discipline, severity, disposition and component/BOM references; validate manufacturing operation sequence uniqueness and BOM references; validate work-instruction operation references, non-empty steps and per-operation revision uniqueness; validate tooling identifiers and status; validate pilot lot quantity and references to existing product/BOM revisions; validate production-readiness review decisions, criterion references, assessment/lot/tooling references, mandatory criteria and critical-finding blocking; verify product revision increments; verify JSON round-trip, workspace save/load, and loading legacy schema-version-1 product records without manufacturing fields. The final test run completed successfully on Python 3.9, 3.10, 3.11, 3.12 and 3.13.

**Findings and fixes:** The initial Phase 8 CI run found missing public exports for the new manufacturing records; the module import list was corrected and the public API suite passed. Further validation hardened uniqueness checks for operation sequences, instruction revisions, tooling identifiers and pilot lot numbers. Change-summary validation was moved ahead of collection mutation to preserve transactional behavior on invalid input. Production-readiness approval now requires at least one checklist criterion, every required criterion marked as met, and no open critical manufacturing finding anywhere in the product aggregate; a regression test verifies that an open critical finding cannot be omitted from the review's selected references. A workspace persistence test was added for the Phase 8 records.

**Pros:** Manufacturing metadata is linked to the existing product architecture and BOM; process operations and work instructions have stable IDs and revision controls; pilot lots pin the exact product/BOM revisions they refer to; readiness decisions preserve human rationale and criteria; no mandatory database or third-party runtime dependency was added.

**Cons / limitations:** Records and decisions are human-entered and are not independently verified. External work-instruction/tooling URIs are references only. The module does not author CAD/EDA, run DFM simulations, calculate process capability, execute factory instructions, schedule work centres, control equipment, manage inventory or supplier systems, verify physical pilot-lot results, or authorize mass production. Production-readiness approval is a recorded engineering workflow decision, not a certification or factory release.

The Developer User Guide and architecture documentation were synchronized in commit `6c07ba8d6b46e578b768e418ada7f1c0566cdacb`. The master register is now synchronized to the same Phase 8 scope and validation evidence; no change to default module registration or the main branch was made.

---

## 33. TACTO development record — Phase 9 and initial Studio UI

| Milestone | Delivered scope | Evidence / status |
| --- | --- | --- |
| TACTO Phase 9 | NCR records with requirement/component/BOM traceability; CAPA records linked to NCRs; closure checks; domain impact assessments; engineering change requests with optional references to requirements, components, BOM, verification cases and manufacturing operations; one-time reviewed approval/rejection; change orders restricted to approved requests; JSON/workspace persistence and legacy schema compatibility | Implementation/test commit `9eca608c83738f9f477bde71e48054a0abb68636`; Python 3.9–3.13 CI passed (run [#47504100068](https://github.com/purple-idiot/purpleidiot/actions/runs/47504100068)); subsequent change-decision hardening included in UI integration commit `8f268d0710ff3b4c9a22eb27abbf099a0cb5bace` |
| TACTO Studio UI.1 | Local TACTO route and API; product creation/selection; product overview; requirement entry; read-only architecture/BOM/verification/manufacturing summaries; NCR/CAPA entry; change request submission, review decisions and change-order planning; integration and persistence tests; packaged static assets | UI integration commit `8f268d0710ff3b4c9a22eb27abbf099a0cb5bace`; subsequent UI hardening commit `a26e7de73ebf4bb4294378e366428176281a2de3`; Studio home-screen entry and regression-test commit `39f616d81738da4f046ce3bd4c05b1450f91f492`; final Python 3.9–3.13 CI passed (run [#47504985982](https://github.com/purple-idiot/purpleidiot/actions/runs/47504985982)); 722 tests passed on each supported Python version |

**Test procedure:** Domain tests cover NCR/CAPA creation and traceability, closure requirements, invalid-reference transactional behavior, impact-analysis requirements, reviewer identity/rationale, single-use decisions, approved-request gating for change orders, duplicate IDs/orders, JSON round-trip and legacy product documents. Studio integration tests exercise `/tacto`, product creation, requirement entry, NCR/CAPA creation, change request review and change-order planning, persistence after reload, and controlled validation errors. The full repository test suite ran in GitHub Actions on Python 3.9, 3.10, 3.11, 3.12 and 3.13: **722 tests passed in each job**. Package validation also built and audited wheel/source distributions, installed the wheel, verified packaged TACTO static assets, and tested the Studio optional extra.

**Findings and fixes:** Change requests now accept draft/submitted states at creation and only submitted requests can receive a single approval/rejection decision. A reviewer and non-empty rationale are required; decisions are rejected if repeated or if the request is not submitted. Change orders are blocked until the linked request is approved. Cross-domain references are checked against the product aggregate. The Studio HTTP layer returns controlled validation errors, uses the existing TactoWorkspace JSON persistence, and packages the static HTML/CSS/JS assets. The UI is reachable from the Studio home screen.

**Pros:** Quality and change-control records connect to the existing product aggregate rather than creating a parallel database; traceability spans requirements, architecture, BOM, verification and manufacturing; no mandatory runtime dependency was added; the initial UI uses the existing local Studio host and persists through TactoWorkspace; CI confirms package contents and cross-version behavior.

**Cons / limitations:** NCR/CAPA and impact/decision details remain human-entered; reviewer identity is not authenticated; effectiveness checks are recorded, not independently validated; no electronic signature, certified QMS, supplier portal, CAD/EDA execution, physical verification, factory execution or production authorization is provided. The initial UI is intentionally partial: architecture, BOM, verification, manufacturing, lifecycle-gate and production-readiness records are currently summary views rather than complete authoring workbenches. Studio is loopback/local single-user software and must not be exposed as a network service without authentication, authorization, CSRF protection and deployment hardening.

**Next work:** TACTO UI.2 — editable architecture/subsystems/components, BOM/supplier/alternate management, verification plans/runs/evidence references, manufacturing/work-instruction/tooling/pilot-lot workflows, lifecycle gate review, and production-readiness review. Preserve the opt-in TACTO runtime module boundary and do not add it to default built-ins.


---

## 34. TACTO Studio UI.2 — architecture authoring slice

| Milestone | Delivered scope | Evidence / status |
| --- | --- | --- |
| TACTO Studio UI.2-A | Editable subsystem and hardware/software architecture-component creation in Studio; requirement traceability; parent-subsystem selection; API validation; existing JSON workspace persistence | Implementation commits: `3a914f514a680063c69f41fc904bae61fbcfddb5`, `1a2abf29c82ad8734fd136e1cf318b5da72a30c0`, `3048a217c5fed81f24d6057f8f147e67c470f44a`, `441fa4798d82f225d0390de2dac04665e16aa347`; integration tests added in `0477c81063265d80572973df98c82a3a3c4228f8`; GitHub Actions run [#47507520229](https://github.com/purple-idiot/purpleidiot/actions/runs/47507520229) completed successfully on Python 3.9, 3.10, 3.11, 3.12 and 3.13 |

**Test procedure:** Create a product and requirement through the Studio HTTP API; create a subsystem linked to that requirement; create a hardware/software component linked to the subsystem and requirement; reload the product and assert persisted traceability, interfaces and parent identity. Submit invalid requirement and subsystem references and assert controlled HTTP 400 responses and no partial aggregate mutation. Assert both authoring forms are served by `/tacto`.

**Findings and fixes:** The existing TACTO domain already validates subsystem and component references and records product revisions. Studio now exposes those domain operations rather than duplicating validation in the HTTP layer. The forms support multiple requirement references and component interface lists. Invalid references are rejected by the domain before workspace persistence.

**Pros:** Uses existing product aggregate, revision history and JSON persistence; preserves requirement-to-subsystem/component traceability; no new dependency or database; remains inside the opt-in TACTO Studio surface.

**Cons / limitations:** This slice creates records but does not yet edit or retire existing architecture records, draw diagrams, validate electrical/software compatibility, import CAD/EDA, or synchronize external engineering systems. The remaining UI.2 areas (BOM, verification, manufacturing, lifecycle and production readiness) remain summary-only until their own authoring slices are implemented and tested.

**Validation status:** The focused integration tests are committed. **Validation result:** GitHub Actions run #47507520229 completed successfully across all five supported Python versions. Package build, distribution audit, compile, complete unit-test step, clean wheel/source installations, optional integrations and packaged Studio asset checks passed. The architecture authoring slice is validated; remaining UI.2 areas stay open.


---

## 35. TACTO Studio UI.2 — BOM authoring slice

| Milestone | Delivered scope | Evidence / status |
| --- | --- | --- |
| TACTO Studio UI.2-B | BOM line creation linked to architecture components; quantity/unit, designators and lifecycle metadata; optional supplier source and alternate-item references; product/BOM revision persistence; Studio form and HTTP API | Implementation commits: `15fa22387d10acb14e750c2cad1c50d8f7e36839`, `5106855a2f3208384835383a445761ce33527199`, `03a3eb68a3924d1853977a7a743b229371717b2f`, `783aa704f9a96a4565e0ca392d55c9ffcc8863b0`; tests added in `c741ab95d9ec0dd30a589dae10f75f04cd8ca6d3`; GitHub Actions run [#47507734150](https://github.com/purple-idiot/purpleidiot/actions/runs/47507734150) passed on Python 3.9–3.13, including focused BOM persistence/validation tests |

**Test procedure:** Create a product, subsystem and architecture component; add a BOM line with supplier cost/currency/lead-time metadata and a reference designator; add a second line referencing the first as an alternate; reload and assert both BOM revision sequencing and metadata persistence. Submit an unknown component and a duplicate reference designator and assert controlled HTTP 400 responses and no partial persistence.

**Findings / safeguards:** The existing domain enforces positive finite quantities, supplier cost/currency pairing, valid lifecycle status, valid alternate references and globally unique reference designators. Studio delegates to those validators and saves only after the aggregate accepts the new line.

**Pros:** BOM lines remain tied to architecture components; alternate relationships and supplier metadata are persisted with BOM revision history; no external service or database is introduced.

**Cons / limitations:** The initial form exposes one supplier source per line although the domain supports multiple sources. It creates lines but does not edit/delete existing lines, compare supplier offers, perform live price/availability lookup, calculate landed cost, import/export BOM files, synchronize ERP/MRP, or create purchase orders.

**Validation status:** Focused integration tests are committed. Await the full Python 3.9–3.13 CI matrix before marking UI.2-B complete.



## 25. M35.6.2 current-head verification — first execution and correction

**Feature branch head before this documentation update:** `12727f96f5e1071f0f56ec65d43ec0dc3fcee63f`  
**CI run:** [#663](https://github.com/purple-idiot/purpleidiot/actions/runs/47472731530)  
**Verification scope:** M35.6.2a local hardware inventory, M35.6.2c loopback ComfyUI adapter, and complete repository unit suite.

### Test procedure

1. Run the repository's configured `python -m unittest discover -s tests -v` workflow on the supported Python matrix.
2. Inspect the ComfyUI transport tests, especially the assertion that the default opener does not consult environment-configured HTTP proxies.
3. Verify the ComfyUI and hardware-inventory tests are part of the complete test suite, not merely counted from source.
4. Inspect all matrix job results and package/build checks before recording acceptance.

### First execution findings

- Python 3.11 executed the complete suite: **726 tests**, with **one failure**.
- Failure: `test_default_transport_disables_environment_proxies` expected one empty `urllib.request.ProxyHandler` object in `OpenerDirector.handlers`, but observed zero.
- Inspection of CPython's `urllib.request.build_opener` behaviour confirmed that an explicitly supplied empty `ProxyHandler({})` suppresses the environment-aware default proxy handler, but is itself omitted from the final handler list because it has no protocol handler methods. Absence of a ProxyHandler in the resulting opener is therefore the correct assertion for this implementation.
- The failing assertion was a test expectation defect; no production adapter code change was required.
- The workflow's other matrix jobs also failed at the unit-test step; the Python 3.11 log provides the concrete assertion trace. Final status is recorded in section 26.

### Fix

- Updated `tests/test_comfyui_provider.py` to assert that no ProxyHandler remains in the opener's handler list and documented why this is the expected urllib behaviour.
- Fix commit: `12727f96f5e1071f0f56ec65d43ec0dc3fcee63f`.
- The test fix preserves the security requirement: environment proxy variables must not route local ComfyUI requests.

### Benefits and trade-offs

- Benefit: the test now checks the actual security property rather than an implementation detail that urllib does not guarantee.
- Benefit: no unnecessary production code change or extra dependency was introduced.
- Trade-off: the test intentionally relies on CPython's documented opener construction behaviour; supported-version CI must confirm this across Python 3.9–3.13.

### Status

- Test assertion corrected.
- Fresh full-matrix CI after the fix: **passed in run #665** (see section 26).
- Real ComfyUI server/model execution and reference-conditioning acceptance: **pending**.
- Model-profile benchmark acceptance: **pending**.
- Repository-level M35.6.2 test gate: **passed** in run #665. Full provider acceptance still requires the controlled host acceptance in section 26.


## 26. M35.6.2 repository test rerun — passed

**CI run:** [#665](https://github.com/purple-idiot/purpleidiot/actions/runs/47472816191)  
**Code/test commit:** `12727f96f5e1071f0f56ec65d43ec0dc3fcee63f`  
**Subsequent documentation-only branch head:** `d65f5de2894f37417cb87687d0dd80000dfa19ee`

### Test procedure executed

1. Ran `python -m unittest discover -s tests -v` on the supported Python matrix.
2. Executed the complete test suite, including the 25 hardware/profile tests and 20 ComfyUI adapter tests.
3. Built and audited wheel and source distributions.
4. Installed the built wheel and source distribution in clean environments.
5. Verified optional OpenTimelineIO, image, and Studio extras and packaged Studio UI assets.
6. Checked all five matrix jobs and their final conclusions.

### Findings

- The complete suite ran **726 tests** and passed on Python 3.11 (2.270 seconds in the recorded job log).
- All **45 focused M35.6.2 tests** were present in the executed log and passed.
- All five supported-Python matrix jobs (3.9, 3.10, 3.11, 3.12, 3.13) completed successfully.
- Package build, distribution audit, clean installation, optional extras, and Studio packaged-asset checks passed.
- The initial run #663 failed because the test expected an empty `ProxyHandler` instance to appear in the final opener's handler list. The corrected test now verifies the actual security property: no environment-aware proxy handler remains.
- No production ComfyUI adapter change was needed for this test issue.

### Benefits and trade-offs

- The transport's no-environment-proxy security property is now tested against actual urllib behaviour.
- The complete repository regression suite and package checks have been executed on the supported Python matrix.
- The full suite is a broad regression signal; it does not replace a real ComfyUI server/model test or model benchmark.

### Status

- Repository-level M35.6.2 test gate: **passed**.
- Live ComfyUI server/model run: **pending**.
- Real reference-conditioned generation acceptance: **pending**.
- Benchmark validation of model profiles: **pending**.
- PR #155 remains open and unmerged pending explicit user approval.

## 27. M35.6.2 — Framework scope correction

**Correction recorded:** The project owner clarified that Purple Idiot is being designed as a reusable framework tool, not as a desktop application tailored to the developer's personal PC.

### Required interpretation

- The framework's public contracts and adapters must remain hardware-, OS-, and model-neutral.
- ComfyUI is an optional host-managed inference runtime. Purple Idiot supplies an adapter; the consuming application/operator supplies the server, workflow profiles, model weights, custom nodes, configuration, and lifecycle.
- Hardware inventory/profile assessment is optional framework support for host-side policy. It is not an installer, model downloader, desktop launcher, or automatic model manager.
- Lightweight/quality are host-defined profile labels. Exact model choices and compatibility claims require representative benchmark evidence and must not be inferred from one developer workstation.
- Live acceptance validates framework interoperability with a controlled host environment. Environment details are recorded as test evidence, not as framework-wide hardware requirements.
- Privacy rule remains: local capability facts and device identifiers are not uploaded by the framework.

### Documentation reconciliation

- Updated docs/character-studio-m35.6-provider-acceptance-plan.md to define the framework/host boundary and replace the personal-PC deployment assumption.
- Synchronized docs/user-guide.md in the same documentation task to explain the host-managed runtime boundary and framework responsibilities.
- No production code, provider contract, model weights, runtime dependency, release, or publication change is authorized by this scope correction.

### Status

- Scope correction: recorded.
- Framework/host documentation alignment: complete; acceptance plan, master register, and Developer User Guide are synchronized.
- M35.6.2 repository test gate: passed (section 26).
- Real ComfyUI interoperability, model/workflow benchmarks, reference conditioning, and Character Studio end-to-end acceptance: pending.
- PR #155 remains open and unmerged.

## 28. M35.6.2d — Framework integration boundary and runtime capability audit

**Scope:** Audit of `idiot.ai.image_runtime`, `idiot.ai.comfyui_provider`, the provider-neutral image service, and focused tests after the project owner's framework-scope clarification.

### Confirmed architecture

- `ImageGenerationProvider` and `AIService.images.register_provider()` remain provider-neutral. A ComfyUI provider can be registered directly; hardware discovery and profile selection are not mandatory for ordinary provider registration or image generation.
- `ComfyUIImageProvider` consumes a host-supplied immutable workflow profile. The framework does not install ComfyUI, download model weights, or own the host runtime lifecycle.
- The ComfyUI adapter enforces its current loopback-only endpoint boundary, disables environment proxies and redirects, uses fixed API paths, validates output descriptors and image signatures, bounds timeouts/concurrency/response sizes, and does not automatically retry generation.
- Reference-image support is explicitly bound to declared LoadImage workflow inputs and is rejected before network invocation when unsupported.

### Finding and correction — inventory is not runtime availability

The original profile assessor matched a requested inference backend against accelerator inventory labels. An NVIDIA `nvidia-smi` result can identify a GPU but cannot prove that CUDA or the selected inference runtime is installed, initialized, and usable. The documentation stated this limitation, but the selection gate did not enforce it.

- Added `HardwareCapabilities.verified_inference_backends`, a host-supplied declaration of independently verified inference backends.
- Profile assessment now requires both suitable accelerator/resource inventory and an explicit verified backend declaration. CPU profiles also require the host to declare `cpu` as available.
- `detect_hardware()` remains an inventory-only function and does not invent or certify inference runtime availability.
- The ComfyUI helper uses the supplied host capability record; direct provider registration remains available without invoking local hardware detection.

### Portability limitations identified

- Built-in Linux resource discovery currently reads host `/proc/meminfo` and physical memory values and does not account for cgroup/container CPU or memory limits. Container deployments must not treat these values as effective workload limits. A dedicated cgroup-aware follow-up is required before claiming authoritative container resource assessment.
- The ComfyUI adapter intentionally permits loopback endpoints only. It does not yet support authenticated non-loopback or remote/container-network deployments. This is a deliberate security boundary, not something applications should bypass; widening it requires a separate transport/authentication/SSRF security design.
- The hardware profile selector is optional host policy. Its capability record must describe the inference host, not automatically be assumed to describe a remote ComfyUI server.

### Executed test procedure

1. Built a host capability record with sufficient resources and a detected NVIDIA accelerator but no verified backend declaration; confirmed a CUDA profile is rejected.
2. Added a host-verified `cuda` declaration and confirmed the profile becomes eligible when the other requirements pass.
3. Confirmed CPU profiles require an explicit `cpu` declaration without requiring a GPU.
4. Confirmed backend declarations normalize case/whitespace and reject empty or duplicate values.
5. Registered a ComfyUI provider directly through `AIService.images.register_provider()` and confirmed no hardware discovery is required.
6. Ran the complete unit suite, package build/audit, clean installs, optional extras, and Studio asset checks on Python 3.9–3.13.

### Benefits and trade-offs

- Benefit: prevents a hardware inventory label from being mistaken for a working inference runtime.
- Benefit: keeps direct provider registration independent from optional local hardware inventory and host profile-selection policy.
- Benefit: fails closed when runtime availability is unknown.
- Trade-off: host applications must verify their own runtime and supply the declaration; inventory alone no longer selects a profile.
- Trade-off: built-in container/cgroup limits and remote ComfyUI runtime discovery remain unsupported and are explicitly deferred.

### Tests and validation status

- Added 2 hardware/profile tests for explicit runtime backend verification and backend declaration validation.
- Added 1 ComfyUI test proving direct provider registration does not require hardware discovery.
- Focused tests: 27 hardware/profile + 21 ComfyUI adapter = 48. All 48 executed and passed within the 729-test full suite on Python 3.9–3.13 in CI run [#680](https://github.com/purple-idiot/purpleidiot/actions/runs/47474412399). All five matrix jobs also passed package builds, distribution audits, clean wheel/source installs, optional extras, and Studio asset checks.
- No live ComfyUI server, model, benchmark, or reference-conditioned variation was run as part of this audit.

### Documentation synchronization

- Updated the M35.6 provider acceptance plan with the framework/host boundary, runtime verification gate, and portability limitations.
- Updated `docs/image-generation.md` to correct the stale statement that no concrete adapter is bundled and to explain the host-verified backend declaration.
- Synchronized `docs/user-guide.md` with the ComfyUI host boundary, verified-backend requirement, and container resource limitation.

### Status

- Framework-scope correction: recorded.
- Runtime backend verification correction: implemented and validated in CI run #680.
- Container resource-limit handling: follow-up required.
- Remote ComfyUI transport: intentionally deferred pending security design.
- PR #155 remains open and unmerged; no release or publication action.


## M35.6.3 — Linux container resource limits (validated)

### Scope and implementation

- Added best-effort Linux cgroup v2 discovery for process memory limit/current usage and CPU quota, with effective cpuset restriction where exposed.
- Added conventional cgroup v1 memory and CPU controller discovery, including optional cpuset restriction.
- Resolve the process membership path from `/proc/self/cgroup`; read only fixed control-file names beneath the configured cgroup root and reject path traversal.
- Cap host physical/available RAM and CPU count by discovered cgroup limits. An unlimited, missing, unreadable, or malformed control remains unknown; no inference runtime is claimed.
- Non-Linux behavior is unchanged. Disk free space continues to be measured on the caller-selected `data_path`; no disk quota is inferred.

### Test procedure executed and validation

- Parse cpuset expressions, including ranges and malformed input.
- Simulate nested cgroup v2 membership with memory.max/current, cpu.max, and cpuset.cpus.effective.
- Verify v2 unlimited/missing values remain unknown.
- Simulate conventional v1 memory and CPU controller files.
- Run the complete supported Python 3.9–3.13 matrix and focused image-runtime suite; all five jobs passed.

### Findings, benefits, trade-offs, and limitations

- Host-wide `/proc/meminfo`, physical RAM, and `os.cpu_count()` can overstate resources available to a container; cgroup limits now cap those values when the common controller layout is visible.
- This is advisory discovery, not a scheduler or guarantee of available resources at inference time. Memory availability is computed as limit minus current cgroup usage and can change immediately.
- The implementation currently supports unified cgroup v2 and conventional v1 controller mount layouts. Unusual bind mounts or nonstandard mount roots are not resolved through `/proc/self/mountinfo`; those cases may remain undetected and require explicit host-supplied capabilities.
- Disk quotas, nested ancestor constraints not reflected in the process's effective leaf files, swap accounting, and platform-specific container APIs are not claimed as supported by this phase.
- No real provider/model acceptance is implied by unit tests.

### Status

- Initial CI run #47508036456 exposed two cgroup membership-path failures after the compile syntax defect was corrected. Root cause: the parser retained newline terminators from `/proc/self/cgroup`, so fixed cgroup control-file paths could not be resolved. The parser now strips newline terminators before path resolution.
- Follow-up full CI run [#47508501798](https://github.com/purple-idiot/purpleidiot/actions/runs/47508501798) passed on Python 3.9, 3.10, 3.11, 3.12 and 3.13. Each job ran 841 tests successfully; package compilation, build/audit, clean wheel/source installs, optional extras and packaged Studio assets also passed.


---

## TACTO UI.2 completion sprint — 2026-12-05

**Baseline:** `main` at `3531e81f97305cb3e4a2dd854bf5f480cbe939e0`  
**Work branch:** `feature/tacto-ui2-completion-sprint`  
**Pull request:** [#159 — TACTO UI.2 verification and manufacturing workbenches](https://github.com/purple-idiot/purpleidiot/pull/159)

### Findings

- TACTO domain Phases 1–9 were already present in main, including verification planning/execution records, evidence references, lifecycle gate models, manufacturing assessments/operations/work instructions/tooling/pilot lots, production-readiness reviews, NCR/CAPA and engineering change control.
- Studio UI.1 had write forms for requirements, architecture, BOM, NCR/CAPA and change control.
- Verification and manufacturing sections were read-only summaries. No Studio endpoints exposed the existing Phase 5–8 domain workflows.
- Roadmap text still described TACTO as an unmerged draft on PR #157, despite the foundation having been merged in PR #157 and subsequently included in main.

### Changes in PR #159

- Added Studio workspace facade operations and HTTP endpoints for verification cases/runs, lifecycle gates/reviews, DFM/DFA assessments, manufacturing operations, work instructions, tooling, pilot lots and production-readiness reviews.
- Added Studio forms for verification plans, operator-recorded runs/evidence references, lifecycle gate definitions/reviews, manufacturing assessments/operations, work instructions, tooling, pilot lots and production-readiness reviews.
- Added integration tests for verification/run/evidence and lifecycle review persistence, plus manufacturing/readiness persistence.
- Updated the roadmap and developer guide to describe the delivered UI.2 authoring slice and its limitations.

### Test procedure and acceptance

1. Create a product and a requirement.
2. Create a verification case linked to the requirement.
3. Record a run with an evidence reference and reopen the product to verify persistence.
4. Define a Concept gate, mark its entry/exit criteria met, record an approval, and verify the review history.
5. Create a subsystem, architecture component and BOM item.
6. Record DFM/DFA assessment, manufacturing operation, work instruction, tooling, pilot lot and production-readiness review.
7. Reopen the product and verify all records persist.
8. Run the complete Studio and repository test suite across Python 3.9–3.13.

**Status:** Implementation and acceptance validation complete on the feature branch. [Run #47509754157](https://github.com/purple-idiot/purpleidiot/actions/runs/47509754157) passed all five Python versions, including 846 tests per version, Node JavaScript syntax validation, wheel/source packaging, clean installs, optional extras and packaged Studio assets. The documentation-only final-head run [#47509803412](https://github.com/purple-idiot/purpleidiot/actions/runs/47509803412) also passed all five versions. PR #159 is ready for review; merge remains pending explicit approval. No release, tag, or branch deletion is authorized by this entry.

### Verification findings during the sprint

- The first production-readiness integration fixture attempted an approval without marking the required criterion met. The fixture was corrected to submit the explicit met-criterion description; the corrected workflow matrix passed.
- A Node syntax check subsequently identified a literal escaped newline token before the final `loadProducts()` call in `tacto.js`. The token was removed and the exact corrected head is being revalidated with the Node check enabled.
- Complete Python 3.9–3.13 matrix [#47509754157](https://github.com/purple-idiot/purpleidiot/actions/runs/47509754157) passed on the final code head, including the Node syntax check. Final documentation head [#47509803412](https://github.com/purple-idiot/purpleidiot/actions/runs/47509803412) also passed. The initial fixture and escaped-newline failures are corrected and covered by the final passing run.

### Known limitations retained

- Existing-record editing/deletion and full audit-corrective workflows are not implemented by this slice.
- External evidence URIs are references; TACTO does not inspect evidence bytes or execute physical tests.
- Supplier data remains manually entered; no live sourcing, purchasing, ERP/MRP, PLM or MES synchronization.
- Work instructions, tooling and pilot lots are human-entered planning/recordkeeping data, not factory execution.
- Lifecycle and production-readiness decisions do not authenticate reviewers or provide electronic signatures, regulatory certification, or production authorization.


### Additional UI.2 product-definition coverage

The sprint also added Studio authoring for product specifications and revisioned product-definition updates (name, family, status and description with a required change summary). Integration coverage verifies revision increments and workspace persistence. These additions are part of PR #159 and are covered by passing Python 3.9–3.13 runs #47509754157 and #47509803412.


---

## TACTO UI.3 CRM and ERP inventory foundation — 2026-12-05

**Baseline:** `main` at `4f8b0d32aabdc88ecb627e63cfbb1865f6373fc8`  
**Work branch:** `feature/tacto-ui3-crm-erp-inventory`  
**Status:** Implementation authored; validation and CI pending. This entry does not authorize merge.

### Findings

- UI.2 BOM supplier-source fields were descriptive values embedded in BOM lines. They did not reference reusable CRM contacts.
- The TACTO product workspace had no inventory movement ledger or stock-position report.
- The user requirement is developer-maintained contacts that can be linked to BOM supplier relationships, with stock reports derived from actual recorded movements.
- The prior user guide correctly listed supplier management and inventory tracking as unsupported; that statement must be superseded only for the limited capabilities implemented in this slice.

### Changes authored

- Added workspace-local CRM contact records with company/person identity, relationship type, contact details, notes and local-owner scope.
- Added separate supplier-to-BOM links referencing existing supplier/manufacturer/distributor contacts and product BOM items, including manual quote, currency, part number and lead-time metadata.
- Added an append-only stock movement ledger with receipt, issue, reserve, release, adjustment and incoming movement types.
- Added balance projections and product stock reports for on-hand, reserved, available, incoming and one-build BOM shortage.
- Added local Studio API endpoints and a CRM & ERP workbench with contact, supplier-link and stock-movement forms plus reports/history.
- Updated roadmap and developer guide with implemented scope and explicit limitations.

### Benefits and trade-offs

- Contacts are reusable across products in one workspace; supplier identity is no longer duplicated as free text on each BOM.
- Stock is auditable because balances are calculated from the movement ledger.
- Issue/reservation checks reject stock operations that would overdraw available or reserved quantities.
- Supplier links are stored separately from engineering BOM revisions, so sourcing updates do not silently rewrite product-definition history.
- The current owner value is a local-workspace scope only; no authenticated multi-user permissions are claimed.
- This is not yet a complete ERP: purchase orders, goods receipt matching, invoice/accounting, stock valuation, multi-level MRP, supplier quote comparison, external integrations and bulk import/export remain deferred.

### Test procedure and acceptance

1. Create a product, subsystem, architecture component and BOM line.
2. Create a supplier contact and confirm it appears in the workspace contact directory.
3. Link the supplier contact to the BOM line with a part number, quote and lead time.
4. Post receipt, reservation, issue and incoming movements.
5. Verify on-hand, reserved, available, incoming and BOM shortage calculations.
6. Reopen the Studio workspace and verify contacts, supplier links and movement history persist.
7. Verify duplicate contacts, non-supplier contact linking, over-issue and over-release are rejected.
8. Verify CRM/ERP forms render and the TACTO JavaScript passes Node syntax validation.
9. Run the full Python 3.9–3.13 workflow and packaging matrix.

**Validation status:** Tests have been authored in `tests/test_tacto_supply_chain.py`; no CI result is claimed yet. Record the first CI failures, corrective commits, exact final branch SHA and final passing run here before requesting review.

### Remaining limitations

- Contact editing/deletion and contact import/export are not part of this first slice.
- No authentication or per-developer access control exists; contacts are local to the single-user Studio workspace.
- Supplier prices and lead times are manually entered snapshots, not live quotations.
- Inventory is a local ledger; no purchase-order lifecycle, accounting, external ERP, warehouse scanner or live stock feed is connected.
- Stock reports currently provide product-level one-build BOM shortage, not multi-level MRP or production scheduling.


### First CI findings and corrective action

- Initial workflow run [#47513877449](https://github.com/purple-idiot/purpleidiot/actions/runs/47513877449) compiled the Python package and executed the new CRM/ERP integration tests successfully, but the pre-existing TACTO Node syntax gate failed.
- Root cause: the JavaScript insertion script left a literal `\\n` token immediately before the existing `lines()` helper. This was a source-generation defect, not a domain-test failure.
- Correction: removed the literal token and also refreshed CRM/ERP BOM selectors immediately after a new BOM item is saved.
- The exact corrected branch head is `d2be6b56928373c7438e2ec7da73382e295a0cb8`. A new full CI run is required; no pass is claimed until all five Python jobs and package checks complete successfully.


- Additional review during the corrective pass identified a unit-integrity risk: a user could otherwise post stock against a BOM item using a different unit. The movement API now requires an exact match with the BOM unit, the Studio form preselects that unit, and a regression test rejects mismatches. This is an intentional no-implicit-conversion policy; explicit unit conversion is future work.


### Corrected implementation validation

- Full validation run [#47514073962](https://github.com/purple-idiot/purpleidiot/actions/runs/47514073962) completed successfully on code head `4c29a5d44725801ce0b7adb20df4324740e38cca`.
- All five supported Python versions (3.9–3.13) passed the unit suite, including the TACTO JavaScript `node --check` gate and the new CRM/ERP tests.
- Wheel and source builds, distribution audit, clean installs, optional extras, image extra and packaged Studio UI asset validation passed across the matrix.
- This supersedes the initial failed syntax run. The final PR #160 head was merged to main as `3a4fe57dea6f770a5f98d181ee48ab4876963e0b`; post-merge main CI run #47514496269 passed all five supported Python versions. The UI.3.5 procurement work below is a separate, unmerged follow-on.


---

## TACTO UI.3.5 procurement workflow — 2026-12-05

**Baseline:** `main` at `3a4fe57dea6f770a5f98d181ee48ab4876963e0b` (PR #160 merged; post-merge main CI run #47514496269 passed).  
**Work branch:** `feature/tacto-ui35-procurement`  
**Status:** Implementation authored; full CI and review pending. No merge or release is authorized by this entry.

### Findings

- UI.3.1–UI.3.4 provided CRM contacts, BOM supplier links and a stock ledger, but quotations were only manual fields on supplier links.
- There was no quotation history or comparison view, purchase-order lifecycle, or goods-receipt-to-stock workflow.
- A PO must not compare prices across currencies, mix suppliers in one order, over-receive quantities, or leave incoming stock overstated after receipt/cancellation.
- Procurement documents must remain separate from engineering BOM revisions and must not be represented as external supplier commitments.

### Changes authored

- Added workspace-local supplier quote records with supplier/BOM references, unit price, currency, lead time, minimum order quantity, supplier part number, reference, validity date and notes.
- Added quote comparison grouped by currency; rank is based on price then lead time, with no implicit FX conversion.
- Added purchase orders with draft, issued, partially_received, received and cancelled states. One PO is restricted to one supplier, one currency and at most one quote per BOM item.
- Issuing a PO posts incoming quantities to the stock ledger. Cancelling an issued/partially received PO reverses only its outstanding incoming quantities.
- Added partial and final goods receipts. Receipts are checked against PO-line outstanding quantities and post receipt plus incoming-reduction ledger movements.
- Added Studio API routes and procurement forms for quotes, comparisons, POs, actions and goods receipts.
- Updated the developer guide, roadmap and changelog. This register records the procedure and current validation state.

### Benefits and trade-offs

- Quotation history is retained as snapshots rather than overwriting BOM data.
- Currency separation avoids misleading cross-currency price rankings.
- PO and receipt quantities reconcile against the existing append-only stock ledger.
- Partial receipts are supported and incoming stock is reduced as goods arrive or orders are cancelled.
- This remains local, manually maintained procurement recordkeeping. It does not transmit supplier orders or implement invoices, taxes, freight, landed cost, accounting, stock valuation, multi-level MRP, approval permissions or external ERP integration.
- The receipt workflow validates the requested receipt lines before posting; filesystem persistence is local JSON and does not provide multi-user transactional guarantees.

### Test procedure and acceptance

1. Create a product, subsystem, architecture component and BOM item.
2. Create two supplier contacts and record at least two quotes in one currency plus a quote in a second currency.
3. Verify comparison ranks offers only within each currency group and calculates extended unit cost using the BOM requirement.
4. Create a PO from quotes belonging to one supplier and one currency; verify mixed-supplier/currency orders and duplicate BOM-item selections are rejected.
5. Issue the PO and verify incoming quantities appear in the stock report.
6. Post a partial goods receipt; verify on-hand increases, incoming decreases, and PO status becomes partially_received.
7. Receive the remaining quantity; verify PO status becomes received and incoming reaches zero.
8. Attempt to over-receive and verify the request is rejected without changing stock.
9. Cancel an issued PO and verify outstanding incoming quantities are reversed without changing on-hand.
10. Reopen the workspace and verify quotes, POs, receipts and ledger projections persist.
11. Run focused procurement and supply-chain tests, Node syntax validation, then the full Python 3.9–3.13 workflow and package-install matrix.

**Validation status:** Final code/test head `344b666573b2bef2748064b6dcaaf1afe04c753c` passed the full Python 3.9–3.13 workflow in [run #47515314509](https://github.com/purple-idiot/purpleidiot/actions/runs/47515314509). All five jobs passed unit tests, wheel/source builds and audits, clean installs, optional extras, and packaged Studio asset checks. Python 3.13 reported 855 tests passing. The TACTO JavaScript syntax regression test passed. PR #161 is open for review; it is not merged.

### Remaining limitations

- Quotes are manually entered snapshots. Validity dates are stored but do not automatically expire quotes or trigger supplier revalidation.
- No supplier portal, email dispatch, signed PO, invoice matching, tax/freight calculation, payment, or accounting integration.
- No authenticated multi-user roles, approval chain, audit-signature identity or concurrent-write guarantees.
- No stock valuation, multi-level MRP, replenishment planning, EDI, warehouse hardware or external ERP/PLM/MES integration.
- PO and GRN records are local workspace records and do not create legal or external commitments.


### First UI.3.5 CI findings and corrective action

- Initial PR validation [#47515116438](https://github.com/purple-idiot/purpleidiot/actions/runs/47515116438) ran the new procurement tests successfully on the reported Python 3.12 job: quote comparison, purchase-order issue/partial receipt/completion, mixed-supplier rejection, over-receipt rejection and cancellation reconciliation all passed.
- The same run exposed one existing Studio regression in `test_crm_erp_navigation_and_forms_are_present`: the procurement UI insertion had replaced the stock movement history panel rather than preserving it.
- Correction: restored the original `movement-count` and `movement-list` panel before the procurement workbench in `tacto.html`.
- The corrected branch head is undergoing a new full Python 3.9–3.13 CI run. Do not mark UI.3.5 verified until every job, Node syntax validation, package build/audit and clean-install check passes.


### Final UI.3.5 validation

- Corrected code/test head: `344b666573b2bef2748064b6dcaaf1afe04c753c`.
- Full GitHub Actions run [#47515314509](https://github.com/purple-idiot/purpleidiot/actions/runs/47515314509) passed all five supported Python versions (3.9–3.13).
- Each matrix job passed unit tests, wheel and source-distribution build/audit, clean wheel and source installs, optional dependency checks, and Studio extra/packaged UI asset validation.
- Python 3.13 reported 855 tests passing. The procurement integration cases passed, including quote comparison, UI form presence, PO issue/partial/final receipt, currency/supplier restrictions, duplicate BOM-line rejection, over-receipt rejection and cancellation reconciliation.
- The TACTO JavaScript syntax regression test passed in the same workflow.
- Final documentation/register head `4666359c1d4725878db9291ef65d68dd0dc97ac1` also passed the full five-version workflow in [run #47515472494](https://github.com/purple-idiot/purpleidiot/actions/runs/47515472494), confirming the synchronized roadmap, changelog, user guide and review register are included in a green build.
- The first UI regression was corrected by restoring the stock movement-history panel. A subsequent validation-order correction ensures mixed supplier/currency PO attempts are rejected by the intended rule before duplicate BOM-line validation.
- UI.3.5 is implementation- and CI-verified on PR #161. It is not merged; merge remains subject to explicit user approval. No release, tag, version bump or branch deletion was performed.


---

## TACTO baseline closeout — 2026-12-05

**Final baseline:** `main` at `27852c7b783a878a00dc056336197ac4604830a1`.  
**Status:** Initial TACTO product-engineering baseline complete and merged; post-merge validation passed.

### Merged implementation

- [PR #157 — TACTO product-engineering architecture foundation](https://github.com/purple-idiot/purpleidiot/pull/157): opt-in module lifecycle, domain model, workspace persistence and Phases 1–9 foundation.
- [PR #159 — TACTO UI.2 verification and manufacturing workbenches](https://github.com/purple-idiot/purpleidiot/pull/159): product definition, architecture/BOM, verification, lifecycle and manufacturing Studio workflows.
- [PR #160 — TACTO UI.3 CRM, BOM supplier links and inventory ledger](https://github.com/purple-idiot/purpleidiot/pull/160): CRM, sourcing links, append-only inventory movements and stock reports.
- [PR #161 — TACTO UI.3.5 supplier quotes, purchase orders and goods receipt](https://github.com/purple-idiot/purpleidiot/pull/161): quote comparison, purchase-order lifecycle and goods-receipt posting.

### Final integration verification

- PR #161 squash merge commit: `27852c7b783a878a00dc056336197ac4604830a1`.
- Live `main` branch SHA was verified to equal that merge commit.
- Post-merge GitHub Actions run [#47536612643](https://github.com/purple-idiot/purpleidiot/actions/runs/47536612643) completed successfully on the exact main SHA.
- All five jobs passed: Python 3.9, 3.10, 3.11, 3.12 and 3.13. The workflow includes the unit suite, Node syntax gate, wheel/source builds and audits, clean installs, optional extras and packaged Studio assets.
- No release, version bump, tag, PyPI publication or branch deletion was performed.

### Completion boundary and deferred enhancements

The delivered baseline is a local, opt-in, single-user product-engineering workflow. The following are explicitly deferred and are not represented as delivered: general edit/delete for existing domain records, bulk workspace import/export, contact maintenance, authenticated multi-user roles/approval permissions, external supplier PO transmission, invoices/accounting, tax/freight/landed-cost calculations, stock valuation, multi-level MRP and external PLM/ERP/MES/warehouse integrations. Append-only verification runs, gate decisions, NCR/CAPA/change-control decisions, inventory movements and goods receipts require audit-preserving correction/supersession semantics rather than destructive editing.

### Documentation reconciliation

This entry supersedes earlier in-progress statements in the UI.3.5 work log that PR #161 was open or merge-pending. Those statements remain as historical execution notes; the final state is the merged commit and green post-merge run recorded above.


---

## 36. Quenting quantum engineering module — initial simulator foundation

**Work branch:** `feature/quenting-quantum-engineering-mainline`  
**Base branch:** `main`  
**Date:** 5 December 2026

| Milestone | Delivered scope | Evidence / status |
| --- | --- | --- |
| QNT-01 | Public `from idiot import quenting` namespace; Project/Chip facade; circuit model; X/Y/Z/H/S/T/RX/RY/RZ/CNOT/CX/CZ; dependency-free state-vector and dense density-matrix simulators; seeded shot sampling | Implementation committed on the independent Quenting branch; full CI passed on code revision b035bc3 (run 47554025922, Python 3.9–3.13) |
| QNT-02 | Stochastic Pauli bit-/phase-flip trajectories, amplitude/phase damping and depolarizing Kraus channels, readout-error sampling; validated device metadata and connectivity for superconducting, trapped-ion, neutral-atom, silicon-spin and photonic platform labels | Implementation committed; physical platform solvers are not included |
| QNT-03 | Structural design checks, verification summary and JSON engineering-manifest export | Implementation committed; manifest is explicitly not fabrication-ready |

**Test procedure:** Run `python -m pytest tests/test_quenting.py`; verify Bell-state correlations; verify deterministic X measurement and seeded shots; verify RY state amplitudes; validate platform and connectivity rejection; verify stochastic bit-flip and readout-error behaviour; verify Bell-state density matrix, purity, phase damping and amplitude damping; exercise chip-level density-simulator facade; enforce simulator qubit bounds; and confirm manifest export and its scope marker. Then run the repository's complete supported Python 3.9–3.13 CI matrix, package build/install checks and regression suite.

**Findings / fixes during implementation:** The public namespace was added without registering Quenting as a default runtime module. The package remains independent of TACTO. The Project facade received a default project name, and Chip supports both direct construction and Project-managed construction, with state-vector and density-matrix simulator access. Device metadata validation rejects invalid connectivity and out-of-range error parameters.

**Pros:** No mandatory third-party numerical or quantum SDK dependency; small-circuit simulation can run offline; explicit platform metadata; testable public API; engineering scope is clearly labelled.

**Cons / limitations:** State-vector execution is exponential and capped at 20 qubits by default. Dense density-matrix execution is O(4^n) and capped at five qubits by default. The state-vector noise model is a simple stochastic Pauli approximation; density-matrix channels are exact mathematical Kraus maps with user-supplied, not hardware-calibrated, parameters. Density-matrix dynamics, calibrated physical models, pulse simulation, platform-specific Hamiltonians, physical layout, EDA/PDK, DRC/LVS, fabrication, hardware adapters, laboratory measurement, yield qualification and production release are not implemented by this initial slice. `optimize()` is currently a no-op with an explicit status; export is metadata-only.

**Validation status:** Implementation and documentation are committed to the feature branch. Do not mark QNT-01–QNT-03 validated or complete until CI results are reviewed. No merge, release, version bump or tag is authorized by this entry.


**Platform parameter extension:** Validated platform-specific schemas are now included for superconducting/transmon, trapped-ion, neutral-atom, silicon-spin and photonic devices. The transmon schema exposes an approximate transition-frequency calculation from declared EJ/EC inputs. These schemas validate and preserve parameters; they do not replace platform-specific physics solvers or hardware calibration.


**Parametric layout extension:** Added qubit-site and coupler placement, chip-outline and minimum-spacing checks, JSON/SVG planning exports, and integration of layout findings into chip design verification. These are generic geometry checks, not a foundry PDK, DRC/LVS, mask editor or fabrication sign-off.


**Engineering workflow extension:** Added ordered fabrication process-traveler drafts, a virtual-lab facade, a host-supplied laboratory backend contract with validated measurement records, T1/T2 exponential characterization and calibration records, die-yield analysis with Wilson confidence bounds, and a production-evidence checklist. No fabrication equipment, physical instrument, foundry, certification body or factory system is controlled by these records.


**Studio UI extension:** Added a Quenting workbench route, navigation entry, platform list endpoint and validated simulation endpoint for state-vector/density-matrix runs. The UI displays gate diagrams, shot counts and state summaries. The page and JavaScript assets are included in the package audit; API tests exercise Bell-state simulation through both engines. The workbench is local simulation only and does not control quantum hardware.


**Reliability extension:** Added validated exposure/failure observation records and aggregate failure-rate/observed-MTBF analysis, including an explicit unavailable MTBF when no failures are observed. The output is descriptive evidence only and is not a reliability qualification or life-test result.


**Quantum dynamics extension:** Added a matrix-free Pauli-sum Hamiltonian, expectation-energy calculation and fourth-order Runge–Kutta state evolution, exposed through the chip facade and covered by analytic one-qubit checks. This is a generic mathematical dynamics engine; no platform-calibrated Hamiltonian or pulse-level device solver is claimed.


**Quantum-state analysis extension:** Added Bloch coordinates for pure and one-qubit density states, pure-state fidelity and selected-qubit reduced-state entanglement entropy, with Bell-state and analytic Bloch-vector tests. The entropy helper is scoped to one qubit reduced from a pure state, not general mixed-state entanglement.


**Circuit optimization extension:** Added non-mutating local rewrites for adjacent self-inverse gates, same-axis rotation merging, T/T and S/S simplification. Tests compare pre/post state fidelity and verify original-circuit preservation. This is not a topology-aware compiler or globally optimal optimizer.


**Studio layout extension:** Added a layout-planner UI and `POST /api/quenting/layout` endpoint, with API tests for qubit/coupler placement, geometry/design checks and SVG preview generation. These remain generic planning checks, not PDK-aware DRC or fabrication sign-off.


### Additional Quenting milestones

| Milestone | Delivered scope | Evidence / status |
| --- | --- | --- |
| QNT-04 | Density-matrix simulator, amplitude/phase damping and depolarizing Kraus channels, matrix-free Pauli Hamiltonian/RK4 dynamics, rectangular pulse simulation, Bloch/fidelity/entanglement metrics, conservative optimizer, connectivity-aware SWAP compiler, OpenQASM 2.0 export and bit-/phase-flip repetition-code helpers | Implemented and covered by focused tests; full CI passed on code revision b035bc3 (run 47554025922, Python 3.9–3.13) |
| QNT-05 | Five platform parameter schemas, parametric qubit/coupler layout, generic bounds/spacing checks, JSON/SVG planning exports, independent material catalog/BOM and ZIP engineering bundle | Implemented; not a PDK-aware physical solver or DRC/LVS |
| QNT-06 | Fabrication traveler drafts, virtual lab, host-supplied lab backend contract, validated measurement records, T1/T2 characterization fits and calibration records | Implemented; no physical equipment or instrument is controlled |
| QNT-07 | Die-yield analysis with Wilson interval, reliability/MTBF summaries and production-evidence checklist | Implemented; no qualification or certification is claimed |
| QNT-08 | Studio simulator/layout workbench, state-vector and density-matrix simulation API, SVG layout preview API | Implemented; full CI passed on code revision b035bc3 (run 47554025922, Python 3.9–3.13); human UI review pending |

**Expanded validation procedure:** Run the complete python -m unittest discover -s tests -v suite and the Python 3.9–3.13 CI matrix. Check state-vector Bell correlations and seeded shot sampling; OpenQASM 2.0 round-trip content; bit-/phase-flip repetition-code syndrome and correction; rectangular pi-pulse equivalence; T1/T2 synthetic exponential fitting; density-matrix Bell coherence/purity and amplitude-/phase-damping; Pauli Hamiltonian expectation/evolution; Bloch coordinates, fidelity and entanglement entropy; optimizer state-fidelity equivalence and original-circuit immutability; platform-schema validation; layout bounds/spacing and SVG export; fabrication traveler validation; virtual-lab and explicit hardware-backend failure boundary; yield confidence interval and reliability MTBF calculations; production evidence checks; Studio simulator and layout API tests; JavaScript syntax; wheel/sdist content; clean installation and import smoke tests.

**Current release boundary:** Quenting is an engineering software foundation and simulator workbench. It is not a calibrated quantum-device simulator, a foundry design kit, a mask/GDSII/OASIS generator, a hardware controller, a measured test laboratory, or a production certification system. Those integrations require platform-specific validated models, foundry PDKs, instrument adapters, measured calibration data and external qualification evidence.


**CI verification checkpoints:** GitHub Actions run 47554025922 passed all five Python versions (3.9–3.13) for the initial complete simulator/Studio baseline. Later checkpoints also passed, including runs 47555704302, 47555730177, 47555740153, 47555742868 and 47555860730, covering subsequent QEC, pulse, OpenQASM, characterization, BOM and bundle additions. The latest QPU/foundry adapter and chip-facade code revision ff158badc6fa8ea357e92de94f745daa48b25832 passed run 47556360182 on all five Python versions (3.9–3.13). All matrix jobs completed successfully, including package build/audit, compile checks, JavaScript syntax, unit/API tests, clean wheel/source installs and import smoke tests. The subsequent test-plan and register/roadmap updates are documentation-only.


**Connectivity compiler extension:** Added SWAP gate simulation and a shortest-path topology-aware router for non-adjacent two-qubit gates. The compiler inserts adjacent SWAP gates, preserves the original circuit and has regression coverage comparing original and compiled state fidelity. It is a local routing pass, not a globally optimized mapper or pulse compiler.


**Characterization extension:** Added single-exponential T1/T2 decay fitting from caller-supplied measurement samples and traceable calibration records (value, unit, uncertainty, method, source and timestamp). Synthetic exponential regression and invalid-fit cases are tested. The fitter assumes a zero-offset single exponential and does not acquire or calibrate physical hardware.


**Error-correction extension:** Added a three-qubit bit-flip repetition-code encoder, syndrome-probability analysis and explicit single-bit-flip state correction, with GHZ/logical-superposition regression tests. This is an idealized code helper; noisy syndrome extraction, measurement back-action, repeated rounds, phase-flip correction and fault-tolerance analysis remain future work.


**Phase-flip extension:** Added a Hadamard-conjugated three-qubit phase-flip repetition code, syndrome analysis and explicit correction, with a logical-state regression test. Both repetition-code helpers remain idealized; noisy syndrome circuits and full fault-tolerant QEC are deferred.


**Pulse simulation extension:** Added a sequential rectangular-pulse simulator using exact two-level rotating-frame unitaries with drive amplitude, duration, phase and detuning. A pi-pulse regression test checks equivalence to an X gate up to global phase. Simultaneous/shaped pulses, leakage, cross-resonance, crosstalk and hardware calibration remain out of scope.


**Circuit interchange extension:** Added OpenQASM 2.0 serialization for supported one- and two-qubit gates with optional all-qubit measurement statements, exposed through the chip facade and covered by export tests. This is circuit interchange, not physical layout or foundry output.


**Engineering bundle extension:** Added a ZIP export containing the engineering manifest, optional layout JSON/SVG, process traveler, calibration records and supplied OpenQASM circuits, with an explicit non-fabrication-ready scope notice. A bundle-content regression test verifies expected archive entries.


**Device-coherence noise extension:** Device T1/T2 values can now be converted to per-gate amplitude- and pure-dephasing probabilities and applied by the density-matrix backend. T2 is checked against 2*T1; synthetic tests verify the derived decay. The conversion assumes constant gate duration and Markovian exponential channels, not a platform-calibrated pulse solver.


**Materials/BOM extension:** Added a Quenting-owned material catalog and BOM with quantity validation, material-reference checks, JSON export and inclusion in chip manifests/engineering ZIP bundles. This is independent of TACTO and does not place procurement orders.


**External integration contracts:** Added explicit QPU and foundry backend protocols. HardwareRunner serializes OpenQASM, requires an injected backend and validates returned counts/job metadata. FoundryHandoff requires a ZIP engineering bundle and an injected backend. Fake-adapter tests verify both boundaries; no physical hardware or foundry service is invoked by default.


**Test-plan artifact:** Added docs/quenting-test-plan.md with the module-by-module procedure matrix, expected results, test coverage, validation findings, pros/cons and corrective actions. It distinguishes software CI evidence from physical hardware/foundry qualification.


## Quenting roadmap and session continuity

- Quenting foundation: merged via PR #164 (merge commit `f7b8ae47868f7c64a6207ff767fddca20b4d2c4d`).
- Product roadmap: `docs/quenting-roadmap.md`.
- Durable progress/handoff register: `docs/quenting-progress.md`.
- Current next phase: Q1 — Simulation correctness and backend contracts.
- The progress register must be updated after each meaningful session, including branch/PR, changed files, tests, findings, blockers and next actionable task.
