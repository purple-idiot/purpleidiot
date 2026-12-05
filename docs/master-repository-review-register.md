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
- Developer documentation, including `docs/user-guide.md`, must be reconciled whenever this register is updated. The register governs implementation status, finding status, and settlement evidence; user-facing documentation must describe the verified developer-facing behaviour and clearly label incomplete or deferred capabilities.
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

## 23. Developer documentation synchronization control

**Controlled document:** `docs/user-guide.md`  
**Authority:** This master register, together with verified implementation, public API contracts, tests, and the current roadmap.

### Mandatory update rule

Whenever this register is changed, the Developer User Guide must be reviewed in the same documentation-maintenance task and updated when the register change affects developer-facing behaviour, availability, maturity, setup, limitations, security responsibilities, or examples.

The synchronization review must:

1. Compare new and changed register entries with the current user guide.
2. Check any affected claims against the implementation and public API; a register entry alone is not proof that a capability shipped.
3. Add newly verified developer-facing capabilities and the required setup instructions.
4. Correct or qualify statements affected by regressions, deferred work, changed interfaces, or newly discovered limitations.
5. Preserve explicit distinctions between implemented foundations, optional integrations, host-supplied backends, planned work, and release authorization.
6. Keep installation commands, package extras, import paths, Python support, and code examples aligned with repository metadata and tested public APIs.
7. Verify the updated guide and its README link after committing.

A register-only administrative change that has no user-facing documentation impact still requires the synchronization review; in that case, record that the guide was checked and no content change was necessary. Do not mechanically copy internal audit findings into the user guide.

### Current synchronization baseline

- The Developer User Guide is available at `docs/user-guide.md`.
- The README links to the guide.
- The guide must not be treated as completing the remaining M35.5 documentation and final acceptance gate by itself.
- The current release-readiness assessment remains conditional. No version bump, tag, public release, or PyPI publication is authorized by this documentation work.
- The M35.4 Character Studio preview/variation/approval workflow remains planned; no concrete image-generation provider is bundled.
- FRS remains a provider-neutral integration boundary and is not a complete live recognition engine.

**Operating rule:** Update register → review documentation impact → reconcile the Developer User Guide → verify both documents and links. This is a continuing maintenance requirement, not a one-time task.


---

## 24. Phase 1 — Core runtime characterization and release-blocking findings

**Audit branch:** `test/phase1-core-runtime-characterization`  
**Pull request:** [PR #156 — Phase 1 core runtime characterization](https://github.com/purple-idiot/purpleidiot/pull/156)  
**Review baseline:** `69c619129e6880218202ae5e996d09f8504fee7a`  
**Latest characterization commit at record update:** `ea8e48ffcd4873ecd494504e91b303bf253c99af`  
**Latest characterization CI:** [run #47451982822](https://github.com/purple-idiot/purpleidiot/actions/runs/47451982822) — successful across Python 3.9–3.13; 701 tests passed per version (3,505 matrix executions).  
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
- CI run: [run #47451982822](https://github.com/purple-idiot/purpleidiot/actions/runs/47451982822) — all five Python 3.9–3.13 jobs passed.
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

**Final validation:** [CI run #47451982822](https://github.com/purple-idiot/purpleidiot/actions/runs/47451982822) — five of five Python jobs successful; 701 tests per version (3,505 matrix executions). Python 3.9 log confirms `Ran 701 tests` and `OK`.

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
