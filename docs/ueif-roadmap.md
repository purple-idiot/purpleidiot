# UEIF Master Roadmap and Milestone Register

**Revision:** 1.0  
**Baseline date:** 2026-12-09  
**Repository:** `purple-idiot/purpleidiot`  
**Status policy:** historical work is marked complete only where merged repository evidence exists; future work remains planned until implementation, tests, review and acceptance are recorded.

## Mission and boundaries

The Unified EDA Integration Framework (UEIF) is a shared, domain-neutral integration and orchestration layer. It connects engineering applications to specialist EDA tools and organizes requests, jobs, artifacts, provenance, validation and evidence.

UEIF is shared infrastructure, not a replacement for product engineering models. TACTO independently owns product/electronics requirements, BOM and product lifecycle records. Quenting independently owns quantum/IC design models and its own engineering workflows. Each enters UEIF through its own bridge. Neither product depends on the other.

UEIF does not itself become a CAD editor, circuit simulator, quantum physical solver, PDK, foundry, fabrication system or certification authority. Specialist tools remain authoritative only for the operations they actually perform.

## Status definitions

- **Complete:** implementation and stated software acceptance evidence are merged and verified.
- **Merged — external validation pending:** code and CI are merged, but a real engine/platform acceptance test remains outstanding.
- **In progress:** implementation is actively underway on a tracked branch or PR.
- **Planned:** defined scope, not yet implemented.
- **Blocked:** a named dependency prevents work; the dependency must be recorded.

A passing fake-runner test is not a real EDA-tool smoke test. A merged adapter is not proof of physical correctness.

## Phase overview

| Phase | Name | Current status |
|---|---|---|
| Q1 | UEIF Core Foundation | Complete |
| Q2 | Shared EDA Workbench and Provider Integration | In progress — Q2.6 cross-domain acceptance |
| Q3 | Engineering Intent, Traceability and Revision Control | Complete — Q3.1–Q3.9 merged; Q2.6.5 live acceptance remains separately tracked |
| Q4 | Verification and Multi-Tool Workflows | Complete — Q4.1–Q4.8 merged and verified; live-tool/native-artifact acceptance remains separately tracked under Q2.6 |
| Q5 | Execution Operations, Security and Reliability | Complete — Q5.1–Q5.8 merged and software acceptance verified |
| Q6 | Adapter Ecosystem and Developer Extensibility | In progress — Q6.3 Compatibility and Deprecation Policy |

---

## Q1 — UEIF Core Foundation

**Objective:** establish stable neutral contracts and a safe integration core.

| Milestone | Deliverable | Acceptance evidence | Status |
|---|---|---|---|
| Q1.1 | TACTO/Quenting repository audit and dependency-boundary review | Domain ownership and dependency constraints documented | Complete — PR #295 |
| Q1.2 | Common project envelope, adapter, job, artifact-trust, provenance, security and compatibility contracts | Reviewed contract and boundary specification | Complete — PR #296 |
| Q1.3 | Opt-in `idiot.eda` package and versioned project/design/payload/artifact/capability/request/result contracts | Canonical digests, validation tests, Python 3.9–3.13 CI | Complete — PR #297 |
| Q1.4 | In-process adapter protocol and explicit registry | Deterministic capability matching and conformance tests | Complete — PR #298 |
| Q1.5 | Job orchestration and lifecycle | Bounded submission, state transitions, cancellation and normalized failures | Complete — PR #299 |
| Q1.6 | Provenance and artifact verification | Digest checks and host-provided persistence boundary | Complete — PR #300 |
| Q1.7 | Independent TACTO and Quenting domain bridges | Canonical serialization and cross-domain isolation regression tests | Complete — PR #301 |

**Q1 exit gate:** all seven milestones merged; Python compatibility CI green; core remains opt-in and dependency-light; neither product imports the other's domain model.

## Q2 — Shared EDA Workbench and Provider Integration

**Objective:** expose UEIF through the existing Purple Idiot Studio and integrate the first specialist engines without weakening domain separation or execution safety.

| Milestone | Deliverable | Acceptance evidence | Status |
|---|---|---|---|
| Q2.1 | Shared Workbench architecture | Studio host, layer boundaries, navigation, user flows, workspace and security constraints documented | Complete — architecture document |
| Q2.2 | Shared workspace and project onboarding | TACTO Product and Quenting logical-netlist onboarding; shared project list/detail | Complete — PR #304 |
| Q2.3 | Explicit adapter configuration | Host-configured instances, capability display, explicit selection and request validation | Complete — PR #306 |
| Q2.4 | Job operations and evidence viewer | Durable submit/list/detail/cancel, status refresh, result summaries and provenance | Complete — PR #308; CI 10/10 |
| Q2.5.1 | AI-native EDA architecture | Reuse AIService, structured generation, tool calling and orchestration; define trust boundaries | Complete — PR #314 |
| Q2.5.2 | Typed AI-to-UEIF engineering interface | Guarded tools, schema validation, policy/approval gates and deterministic dispatch | Complete — PR #313 |
| Q2.5.3 | KiCad adapter | IPC-first board inspection and exports; fixed CLI ERC/DRC fallback | Merged — PR #315; live KiCad 11 smoke pending |
| Q2.5.4 | KLayout adapter | GDSII/OASIS inspection, conversion and host-configured DRC | Merged — PR #316; live KLayout/PDK DRC pending |
| Q2.5.5 | ngspice adapter | Bounded SPICE simulation and digest-bound raw/log evidence | Merged — PR #317; live ngspice smoke pending |
| Q2.5.6 | OpenROAD adapter | Host-approved platform manifest, fixed Tcl flow, bounded physical-design run and digest-bound DEF/Verilog/timing evidence | Merged — PR #318, commit `f02051c1328608676c51f77ffbe01befb5bb9a99`; CI 10/10; live OpenROAD/platform smoke pending |
| Q2.5.7 | AI design/verify/correct orchestration | Bounded iterative loop, revision-bound inputs/results, findings analysis, correction proposals, approval and stop conditions | Complete — PR #321; 10/10 CI jobs passed |
| Q2.5.8 | Multi-provider Studio closeout | Durable approval-gated engineering loops, Studio APIs/UI, multi-provider diagnostics, audit/evidence, security and Python 3.9–3.13 CI | Complete — PR #322, merge `28558c5`; post-merge CI 10/10 passed. Cross-domain/live-tool acceptance continues in Q2.6 |
| Q2.6 | Cross-domain end-to-end acceptance | Representative TACTO and Quenting native-artifact scenarios; live-tool smoke reports and limitations | In progress — Q2.6.4 regression suite complete; acceptance report now consolidates remaining native-tool blockers |
| Q2.7 | Lazy provider lifecycle and on-demand installation | Lightweight core; declarative provider catalog; explicit host-authorized discovery/install through shared CLI/API/SDK service | Complete — Q2.7.1–Q2.7.5 complete; PRs #330–#334 merged |

### Q2.5.7 detailed acceptance contract

The AI loop must implement the following deterministic sequence:

1. Resolve the selected domain-owned project and immutable design revision.
2. Read explicit requirements, constraints, assumptions and available native artifacts; ask for missing critical inputs rather than inventing them.
3. Generate a structured proposed design/action plan with target provider operations and expected evidence.
4. Validate schemas, provider capabilities, artifact types/digests, resource budgets and policy.
5. Present consequential changes and execution plans for human approval.
6. Dispatch only approved actions through registered UEIF adapters and bounded job orchestration.
7. Bind every result to exact project revision, input digests, adapter identity/version and execution configuration.
8. Normalize findings without discarding provider-native reports or units.
9. Propose corrections as a new design revision; never silently overwrite an approved revision.
10. Re-run only the necessary checks, subject to iteration/time/cost limits and stop conditions.
11. Stop on convergence, budget exhaustion, unavailable capability, repeated failure, unsafe input or required human decision.
12. Produce a review package showing passed checks, violations, unresolved items, evidence freshness and explicit limitations.

**Q2.5.7 non-goals:** autonomous release/fabrication approval; unbounded self-modification; model-directed shell/Tcl; invented PDK/model/constraint data; treating a provider pass as physical sign-off.

### Q2.5.8 detailed acceptance contract

1. Persist engineering-loop snapshots and complete typed request envelopes in a workspace-scoped durable store; verify stored record digests on read.
2. Append an immutable audit event for every accepted loop creation/update, retaining state, timestamp, version and snapshot digest.
3. Enforce transactional updates, owner/workspace isolation, optimistic concurrency and immutable prior iteration identity, approval actor, job/result/assessment digests.
4. Rehydrate approval-gated action proposals from the durable loop record after Studio restart; never trust a client-supplied approval identity without a host-injected authorizer.
5. Expose Studio APIs for provider policy discovery, loop creation/list/detail, approval/rejection, execution, refresh, assessment, correction proposals, review packages and audit events.
6. Keep provider adapters and operation policies explicitly configured by trusted host code. A client may select only an already configured adapter and operation; it cannot install, discover or configure executables, credentials, scripts or arbitrary paths.
7. Preserve revision lineage across immutable Studio project snapshots: corrections may reference a new project snapshot ID but must retain the same domain and domain-owned design identity.
8. Preserve the existing provider job/provenance store as the source of result evidence; never fabricate results after restart or infer physical sign-off from a provider pass.
9. Provide Studio diagnostics and an operator-facing workflow for configured providers, pending approvals, running jobs, findings and evidence. TACTO and Quenting remain independent domain entry points.
10. Validate restart recovery, concurrent updates, unauthorized approval, cross-workspace isolation, tamper detection, multi-provider selection and Python 3.9–3.13 CI.

**Q2.5.8 non-goals:** automatic provider discovery/install; browser-supplied credentials or approval authority; model-directed executable configuration; replacing provider-native reports; autonomous fabrication/release approval.

### Q2.6 detailed acceptance contract

Q2.6 validates the already-merged UEIF workbench through independent product entry points and records real-tool evidence separately from deterministic software tests. It does not introduce a shared TACTO/Quenting domain model or assume that every provider is applicable to every design.

| Sub-milestone | Scope | Acceptance evidence | Status |
|---|---|---|---|
| Q2.6.1 | Trusted native-artifact handoff and TACTO scenario | Host-only byte ingestion, content-addressed storage, digest verification, safe adapter resolver, explicit artifact selection; revision-bound TACTO source bridge and provenance registry; then exercise actual TACTO native artifact path | Merged — external validation pending — PR #373, merge `2462ae7`; exact-head CI 10/10. Host must still connect authoritative TACTO bytes and run a compatible real provider operation |
| Q2.6.2 | Quenting geometry-export handoff | Verify Quenting GDSII/OASIS export report, project design identity and trusted output bytes; attach digest-bound native artifact to UEIF | Merged — external validation pending — PR #374, merge `8cfc400`; exact-head CI 10/10. Built-in GDSII writer supports current circular-qubit/straight-coupler geometry; OASIS and real PDK/KLayout validation remain pending |
| Q2.6.3 | Four-provider live-tool smoke matrix | Host-side executable/version preflight followed by actual KiCad, KLayout/PDK, ngspice and OpenROAD/platform smoke runs with native inputs and digest-bound evidence | In progress — read-only preflight utility implemented; actual host/tool runs pending |
| Q2.6.4 | Cross-domain isolation and lifecycle regression | TACTO and Quenting can run independently; reject wrong-domain manifests/artifacts; verify approvals, restart, correction lineage, evidence freshness, tamper detection and failure handling | Complete — PR #328 merged `0db56d4`; Python 3.9–3.13 and MPS optional CI 10/10 passed |
| Q2.6.5 | Acceptance report and exit review | Per-scenario and per-provider pass/fail/blocked matrix, reproducible evidence references, unresolved risks and explicit non-claims; human review of exit gate | In progress — baseline matrix and evidence gaps documented; target-host evidence and human exit review pending |

**Q2.6 guardrails:** use real native artifacts and declared inputs; do not invent constraints, PDKs, models, technology files or tool results. Provider availability is not assumed. A fake runner may test contracts but cannot satisfy live-tool smoke acceptance. Provider-reported success, DRC cleanliness or timing reports are not fabrication approval, foundry sign-off or product certification. Preserve each product's independent requirements and design identity; do not create cross-imports between TACTO and Quenting.


### Q2.7 detailed acceptance contract

| Sub-milestone | Scope | Acceptance evidence | Status |
|---|---|---|---|
| Q2.7.1 | Lazy provider lifecycle architecture and contracts | Provider manifest, installation-plan, host authorization, discovery and evidence contracts; dependency-light core | Complete — PR #330, merge `d743ca8ea15875734c106997696493dc0377fda7`; architecture, lifecycle states, manifest design, host authorization and CLI/API/SDK boundaries documented |
| Q2.7.2 | Provider catalog and compatibility metadata | Declarative allowlisted provider manifests, version/platform constraints, source integrity and license metadata | Complete — PR #331, merge `8d623c892a74a141f3536e221fe0c0dc2075833a`; four built-in provider manifests, Linux platform/operation metadata, source-policy identifiers and strict validation tests. Extended version/license metadata remains a future catalog enhancement, not an open Q2.7.2 blocker |
| Q2.7.3 | On-demand installation backends | Explicitly invoked, pinned and verified installers; existing installations reused; no silent downloads or model-directed commands | Complete — PR #332, merge `0c7a876` |
| Q2.7.4 | CLI, host API and SDK entry points | Common lifecycle service; CLI install/doctor; authenticated host API and SDK trigger with approval policy | Complete — PR #333, merge `728c577`; CI 10/10 |
| Q2.7.5 | Lifecycle evidence, recovery and acceptance | Installation provenance, logs/digests, failure/rollback behavior, policy tests and dependency-light CI | Complete — PR #334, merge `21f93e13d09cb6d87d3989cdfe2388db6889d3e9`; append-only audit records, secret redaction, pre-install audit gate and partial/cancelled recovery states; all 10/10 CI jobs passed |

**Q2.7 architecture contract**

UEIF core remains dependency-light and contains no bundled EDA executables or mandatory provider SDKs. Provider integrations are registered as declarative, versioned manifests and resolved by a trusted host lifecycle service. Existing compatible installations are discovered and reused. Installation is a separate, explicit operator-authorized action; an unavailable provider produces a structured blocked result and an installation offer, never an implicit download.

The same lifecycle service is exposed through three entry points: a CLI for operators, an authenticated host-side API for Studio or other trusted applications, and an SDK for product integrations. These are interfaces to one host-controlled service, not three independent installer implementations. Browser clients, AI models, job payloads and design files cannot choose executable paths, package sources, versions, commands, credentials or privilege levels.

Installer backends use fixed, reviewed provider-specific operations and argument arrays without a shell. Manifests constrain supported operating systems/architectures, versions, package source identities, checksums/signatures where available, license requirements and required post-install probes. Installation must be bounded, auditable, cancellable where supported, and report partial/failure states honestly. User-managed or proprietary installations remain supported without attempting to redistribute them.

**Q2.7 non-goals:** bundling EDA tools in the core wheel; installing providers during ordinary import, project opening or job submission; arbitrary package URLs or commands; model-directed installation; bypassing license acceptance, administrator policy or operating-system permissions; claiming provider qualification from installation success.

**Q2 exit gate:** all four adapters are explicitly configurable; AI actions are typed and approval-gated; job and evidence lineage is revision-bound; Studio workflows work independently from both TACTO and Quenting; provider-specific live-tool acceptance is reported separately from CI.

## Q3 — Engineering Intent, Traceability and Revision Control

**Objective:** make requirements, design changes, artifacts and review decisions traceable without imposing one universal engineering schema.

| Milestone | Deliverable | Acceptance criteria | Status |
|---|---|---|---|
| Q3.1 | Domain-owned requirement intake | Stable IDs, units, constraints, source and owner; typed domain payloads | Complete — PR #337, merge `9105fcd`; 10/10 CI jobs passed; host persistence/batch integration remains a host-runtime responsibility and was not claimed as part of the neutral intake contract |
| Q3.2 | Requirement-to-design trace links | Links to domain objects and immutable revisions; explicit coverage states | Complete — PR #338, merge `5a2147a7ec1dda2ea7be8ad06300b3b953bd3c5c`; CI 10/10 passed |
| Q3.3 | Native artifact intake/export registry | Media type, digest, source tool/version and reviewed conversion boundary | Complete — PR #339, merge `9f6d1d317a10ec15b3b3054bd9d851738d0e1370`; 10/10 CI jobs passed on the merged head before merge |
| Q3.4 | Constraints and assumptions register | Immutable, revision-bound constraints and assumptions with source/owner provenance, optional requirement digest binding and domain isolation | Complete — PR #340, merge `f7c77449b8629f02642d61cca7a260a7ef88f245`; 10/10 CI jobs passed on the exact PR head; host persistence/domain acceptance remain integration work |
| Q3.5 | Revision and change-impact graph | Immutable revision identities and declared dependency edges; breadth-first transitive impact candidates with exact paths, cycle handling and project/domain isolation | Complete — PR #341, merge `8f3ce9a578710146770abecc6c41d1939c0b3527`; 10/10 CI jobs passed on the exact PR head; durable persistence and domain impact confirmation remain integration work |
| Q3.6 | Review and approval workflow | Human decision identity, scope, timestamps, expiry/revocation and audit history | Complete — PR #342, merge `90ae5a641ee972b440c435982d5e8ece0813fb80`; 10/10 CI checks passed on exact PR head |
| Q3.7 | Verification mapping | Each requirement maps to checks or a justified exception; execution states remain evidence-bound | Complete — PR #343, merge `8f13010b141ee8e00ae379c59716fa15daef8491`; 10/10 CI checks passed on exact PR head `04a73febe695c0c068e62b057353242412938619` |
| Q3.8 | Engineering readiness report | Reproducible traceability gaps, constraints, change impact and evidence freshness | Complete — PR #344, merge `df726b09542a1954bc76fd1f3b8da2a5754e0f9a`; 10/10 CI checks passed on exact PR head `05b92ea6c9f561d5f7d8a4ba991e4eca2bcf189a` |
| Q3.9 | Evidence invalidation and revalidation propagation | Exact revision changes identify potentially affected evidence; append-only, digest-bound stale/revalidated dispositions | Complete — PR #345, merge `beaf9eab20173ce116c65a247872ee6f6df954d1`; 10/10 CI checks passed on exact PR head `48af112ab9343c564cd1ab2a2c29ff4df52d42a7` |

**Q3 exit gate:** every accepted design revision traces to requirements, assumptions, native artifacts, review decisions and a verification plan; changed inputs invalidate stale evidence.

### Q3.6 implementation record

PR #342 was squash-merged as `90ae5a641ee972b440c435982d5e8ece0813fb80`. All 10 CI checks passed on exact PR head `54ce558ab4a1fc1cf24f69e34f2b5258a03b76b8`. The immutable review decision/event records bind human-declared decisions to exact revisions; host authentication, authorization and durable persistence remain host responsibilities.

### Q3.7 implementation record

PR #343 was squash-merged as `8f13010b141ee8e00ae379c59716fa15daef8491`. All 10 CI checks passed on exact PR head `04a73febe695c0c068e62b057353242412938619`. Verification mappings bind exact requirement payload digests to exact revisions; host-reported execution states require digest-bound evidence and do not imply that UEIF executed tools.

### Q3.8 implementation record

PR #344 was squash-merged as `df726b09542a1954bc76fd1f3b8da2a5754e0f9a`; all 10 CI checks passed on exact PR head `05b92ea6c9f561d5f7d8a4ba991e4eca2bcf189a`. The report aggregates explicit host-supplied snapshots for one exact revision, records source digests and findings, and distinguishes evidence completeness from domain acceptance. Freshness requires an explicit host threshold; omitted snapshot sections are blockers. See [Q3.8 design and acceptance contract](ueif-q3-8-engineering-readiness-report.md).

### Q3.9 implementation record

PR #345 was squash-merged as `beaf9eab20173ce116c65a247872ee6f6df954d1`; all 10 CI checks passed on exact PR head `48af112ab9343c564cd1ab2a2c29ff4df52d42a7`.

Q3.9 binds evidence records to exact immutable revisions and uses declared change-impact paths to identify directly or transitively affected evidence candidates. Each candidate retains the evidence digest and exact graph-edge IDs/digests. The append-only disposition ledger supports `confirmed_stale`, `not_affected` and digest-bound `revalidated` transitions; confirmed stale evidence may be revalidated only with a new evidence digest. Candidates are not automatic technical conclusions. TACTO/Quenting own impact interpretation and revalidation requirements; hosts own authentication, authorization, evidence custody and durable persistence. See [Q3.9 design and acceptance contract](ueif-q3-9-evidence-invalidation.md).

## Q4 — Verification and Multi-Tool Workflows

**Objective:** coordinate repeatable workflows across tools and preserve evidence sufficient for engineering review.

| Milestone | Deliverable | Acceptance criteria | Status |
|---|---|---|---|
| Q4.1 | Verification plan and test profiles | Explicit provider/version/input requirements and deterministic profile identity | Complete — PR #348 merged; software contract only, no live-tool qualification claimed |
| Q4.2 | Multi-tool workflow DAGs | Dependency validation, bounded concurrency, deterministic ordering and failure propagation | Complete — PR #350 merged as 46cecec; exact-head CI 10/10 passed |
| Q4.3 | Normalized findings and measurements | Preserve provider-native details, units, severity and source references | Complete — PR #351 merged as d8cba3c; exact-head CI 10/10 passed |
| Q4.4 | Regression comparison | Compare named baselines and immutable design revisions | Complete — PR #352 merged as c6ae87c; exact-head CI 10/10 passed (Python 3.9–3.13 and MPS optional extras) |
| Q4.5 | Failure triage workspace | Link findings to constraints, changes, jobs and artifacts | Complete — PR #353 merged as 0be0f5f; exact-head CI 10/10 passed (Python 3.9–3.13 and MPS optional extras) |
| Q4.6 | Evidence bundle format | Manifest, digests, tool versions, logs, reports and provenance | Complete — PR #354 merged as 28a0050; exact-head CI 10/10 passed (Python 3.9–3.13 and MPS optional extras); software contract only, no live-tool qualification |
| Q4.7 | Verification review gates | Human sign-off, exception rationale and audit history | Complete — PR #355 merged as b511eea; exact-head CI 10/10 passed (Python 3.9–3.13 and MPS optional extras); software review-gate contract only, no live-tool qualification or autonomous engineering sign-off |
| Q4.8 | Cross-domain acceptance regression | Reproducible TACTO and Quenting representative projects | Complete — PR #356 merged as c873562; exact-head CI 10/10 passed (Python 3.9–3.13 and MPS optional extras); synthetic software-contract acceptance only; Q2.6 live-tool/native-artifact validation remains open |

**Q4 exit gate — met:** both independent TACTO and Quenting representative scenarios traverse the shared revision-bound verification, workflow, normalized-result, regression, triage, evidence-bundle and human-review contracts; cross-domain comparisons are rejected. Exact-head CI is green. This is software-contract acceptance only; Q2.6 native-artifact and real-tool qualification remains separate.

## Q5 — Execution Operations, Security and Reliability

**Objective:** make local execution dependable and define safe optional remote execution without making it a core dependency.

| Milestone | Deliverable | Acceptance criteria | Status |
|---|---|---|---|
| Q5.1 | Host execution profiles | Explicit local runner configuration and lifecycle | Complete — PR #357, merge `96d66cd`; exact-head CI 10/10 |
| Q5.2 | Optional remote runner contract | Authenticated host allowlists and trusted deployment configuration | Complete — PR #358, merge `b3ede70`; exact-head CI 10/10 |
| Q5.3 | Secret-provider boundary | Opaque references, host authorization, purpose allowlists and short-lived leases | Complete — PR #359, merge `fcc7472`; exact-head CI 10/10 |
| Q5.4 | Resource quotas | Time, memory, disk, output, concurrency and cancellation limits | Complete — PR #360, merge `28f8ccf`; exact-head CI 10/10 |
| Q5.5 | Telemetry and diagnostics | Structured logs, metrics and adapter health | Complete — PR #361, merge `9f084bd`; exact-head CI 10/10 |
| Q5.6 | Failure recovery | Idempotency, bounded retries and interrupted-job reconciliation | Complete — PR #362, merge `4b7152c`; exact-head CI 10/10 |
| Q5.7 | Backup and retention | Workspace restore tests and evidence retention policy | Complete — PR #363, merge `1c7fcf4`; exact-head CI 10/10 |
| Q5.8 | Security and operational acceptance | Threat review, dependency review and operational regression | Complete — PR #364, merge `d3ff678`; final exact-head CI run 48272837666 passed 10/10 (Python 3.9–3.13 and MPS extras) |

**Q5 exit gate:** execution is bounded, observable and recoverable; remote execution is opt-in and cannot be configured by model-generated content.

## Q6 — Adapter Ecosystem and Developer Extensibility

**Objective:** allow trusted developers to add integrations without weakening compatibility, safety or domain ownership.

**Phase status:** Complete — Q6.1–Q6.7 complete; the Q6 exit gate is satisfied.

| Milestone | Deliverable | Acceptance criteria | Status |
|---|---|---|---|
| Q6.1 | Adapter authoring SDK | Reference template and typed developer interfaces | Complete — PR #366, merge `2bca0b8`; exact-head CI 10/10 |
| Q6.2 | Adapter conformance/security suite | Reusable success, failure, timeout, malformed output and adversarial tests | Complete — PR #367, merge `4b9c6c2`; exact-head CI 10/10 |
| Q6.3 | Compatibility and deprecation policy | Stable API versioning, host/adapter compatibility negotiation and deprecation lifecycle | Complete — PR #368, merge `5ad8551`; exact-head CI run 48275519343 passed 10/10 (Python 3.9–3.13 and MPS extras) |
| Q6.4 | Explicit adapter distribution | Administrator-controlled package installation and update workflow | Complete — PR #369, merge `424c020`; exact-head CI run 48276862083 passed 10/10 (Python 3.9–3.13 and MPS extras) |
| Q6.5 | Language interoperability | Optional C/C++, Rust, JavaScript and Dart boundaries justified by concrete integrations | Complete — PR #370, merge `2a0ffee`; exact-head CI run 48277708240 passed 10/10 (Python 3.9–3.13 and MPS extras) |
| Q6.6 | Developer documentation | Samples, tutorials and integration cookbook | Complete — PR #371, merge `cfaa238`; exact-head CI run 48278244555 passed 10/10 (Python 3.9–3.13 and MPS extras) |
| Q6.7 | Ecosystem release gate | Compatibility matrix and release acceptance | Complete — PR #372, merge `f8c6844`; exact-head CI run 48278918046 passed 10/10 (Python 3.9–3.13 and MPS extras) |

**Q6 exit gate:** third-party adapters can be authored, tested, versioned and installed through an explicit trusted workflow.

### Q6.7 implementation record

Q6.7 was completed by PR #372, merged as `f8c684465ba636ea66f7031814a25dd83f4688af`. Exact PR head `6fb0ab8ecc40d36bcec09d18575dd39708c70246` passed all 10 jobs in CI run [48278918046](https://github.com/purple-idiot/purpleidiot/actions/runs/48278918046), covering build-and-test and MPS optional extras on Python 3.9–3.13.

The release gate assembles Q6.2 conformance, Q6.3 API compatibility, Q6.4 pinned distribution plan, Q6.5 wire handshake, security/license review references and Python/MPS CI matrix evidence. It rejects mismatched identities, incompatible API ranges, failed conformance, mismatched or implicit distribution plans, malformed plan IDs and missing/failed matrix entries. The evaluator is deterministic and offline; it records trusted CI/review references but does not externally verify them. A passing report is release-evidence acceptance only, not adapter activation, live EDA execution, engineering sign-off or physical qualification. See [Q6.7 ecosystem release gate](ueif-q6-7-ecosystem-release-gate.md).

**Q6 exit gate satisfied:** third-party adapters can be authored, tested, versioned and installed through an explicit trusted workflow, with a documented language-neutral interoperability contract and evidence-based release gate.

### Q6.6 implementation record

Q6.6 was completed by PR #371, merged as `cfaa238807dee3a1292d2641c3c9d986b63da0e2`. Exact PR head `916685690e753020649c8718b92dced34ebbcbf0` passed all 10 jobs in CI run [48278244555](https://github.com/purple-idiot/purpleidiot/actions/runs/48278244555), covering build-and-test and MPS optional extras on Python 3.9–3.13.

The milestone adds the end-to-end adapter developer guide, an integration cookbook, a synthetic Node.js implementation of the Q6.5 JSON Lines protocol and tests exercising the Python reference adapter through conformance and explicit registration. The JavaScript sample uses Node built-ins only and does not execute an EDA tool. No foreign runtime, process launcher or auto-registration is added to UEIF core. See [Q6.6 developer guide](ueif-q6-6-developer-guide.md) and [adapter integration cookbook](ueif-adapter-integration-cookbook.md).

### Q6.5 implementation record

Q6.5 was completed by PR #370, merged as `2a0ffee4b793deb98fc2521f177946e071684e9c`. Exact PR head `77ec37c18c7bd13779b665a41a3b93e41964aa74` passed all 10 jobs in CI run [48277708240](https://github.com/purple-idiot/purpleidiot/actions/runs/48277708240), covering build-and-test and MPS optional extras on Python 3.9–3.13.

The implementation defines the versioned `ueif.adapter.v1` UTF-8 JSON Lines envelope for request, response and error messages; a fixed initialize/submit/status/cancel/shutdown method allowlist; strict bounded parsing with duplicate-key, unknown-field, invalid UTF-8 and non-finite-number rejection; and a typed handshake bound to existing `ToolCapabilities` and Q6.3 API compatibility negotiation. The shared contract can be implemented by C/C++, Rust, JavaScript or Dart without adding those runtimes to UEIF core. The module does not launch processes, open sockets, load libraries, import adapters or register adapter code. Transport, process supervision, authentication and resource enforcement remain host responsibilities. See [Q6.5 design and acceptance contract](ueif-q6-5-language-interoperability.md).

### Q6.4 implementation record

Q6.4 was completed by PR #369, merged as `424c020c19756f9482f85ae11b7043794a9ca40b`. Exact PR head `d7488de68aadf7985509ebc1cf912946b182f80a` passed all 10 jobs in CI run [48276862083](https://github.com/purple-idiot/purpleidiot/actions/runs/48276862083), covering build-and-test and MPS optional extras on Python 3.9–3.13.

The implementation adds trusted host-supplied adapter distribution manifests, UEIF API compatibility checks, local wheel SHA-256 and embedded metadata verification, bounded one-use installation/update plans, host administrator/authorization callbacks, pre/post audit events and a fixed offline wheel installer. Wheel validation rejects unsafe archive paths and interpreter startup hooks. It does not download packages, resolve dependencies, import adapters, scan entry points, instantiate or register adapter code. Successful installation is reported only as `installed_unverified`. Third-party Python packages remain trusted executable code; this is not a sandbox. See [Q6.4 design and acceptance contract](ueif-q6-4-explicit-adapter-distribution.md).

### Q6.3 implementation record

Q6.3 was completed by PR #368, merged as `5ad85519497032fe4ab42c9b826df72c2fbb3330`. Exact PR head `f24d96cca06b3db351ac8f09dd72b33a3e76e9bc` passed all 10 jobs in CI run [48275519343](https://github.com/purple-idiot/purpleidiot/actions/runs/48275519343), covering build-and-test and MPS optional extras on Python 3.9–3.13.

The implementation establishes UEIF API baseline `1.0.0`, a strict stable MAJOR.MINOR.PATCH value/parser, inclusive same-major host/adapter compatibility negotiation, and immutable deprecation notices with active/deprecated/removal_due lifecycle evaluation. The compatibility evaluator is metadata-only: it does not discover, import, instantiate, execute or install adapters. Deprecation evaluation reports policy state but does not warn, delete symbols or force removal. Existing `ToolCapabilities` serialization/digest shape remains unchanged; trusted hosts supply compatibility ranges pending any separately reviewed schema evolution. No new runtime dependencies or TACTO/Quenting domain coupling are introduced. See [Q6.3 design and acceptance contract](ueif-q6-3-compatibility-deprecation-policy.md).

## Permanent architecture and safety rules

1. No automatic plugin discovery, import-by-string, auto-install or model-directed executable selection.
2. No arbitrary shell, Tcl, scripts, URLs, environment variables, credentials or filesystem paths supplied by the model.
3. No TACTO-to-Quenting or Quenting-to-TACTO domain imports.
4. No universal PCB/quantum/IC schema that erases domain semantics.
5. No mandatory third-party EDA dependency in the core package.
6. Provider success is evidence for the exact submitted inputs, not physical sign-off, certification, foundry approval or production qualification.
7. Fake-runner CI and real-tool smoke acceptance must always be labeled separately.
8. Every milestone closes only with implementation, focused tests, documentation, CI, review and its stated acceptance evidence.

## Tracker and change control

The interactive tracker is published separately at:

- GitHub Pages: https://purple-idiot.github.io/purpleidiot/ueif-tracker/
- Source: `site/ueif-tracker/index.html`

Update this roadmap and tracker together when a milestone is added, split, renamed, started, merged or accepted. Preserve historical numbering and PR/commit/CI evidence. Do not mark a milestone complete merely because a PR merged if its acceptance criteria remain unmet.
### Q2.5.7 implementation record

Merged as PR #321, commit `fb6c1b270037b68b81809fdf51b07aee01b05e18`. The bounded coordinator, approval-gated dispatch, revision-bound assessments, correction proposals and digest-bound review-package generation are merged. CI passed 10/10 jobs; focused tests are in `tests/test_eda_engineering_loop.py`.

### Q2.5.8 implementation record

Active branch: `ueif/q2-5-8-studio-closeout`; draft PR #322. Work includes SQLite-backed durable loop snapshots, append-only audit events, exact action-policy digest binding, restart-safe proposal rehydration and Studio APIs/operator UI for policy diagnostics, approval, execution, assessment, correction and evidence review. CI and full acceptance remain in progress.


### Q3.1 implementation record

Q3.1 was completed by PR #337, merge `9105fcd0dc707a97d1698f768170c043fa362cdc`; all 10 CI jobs passed. The intake contract preserves TACTO and Quenting requirement ownership, uses immutable digest-bound native payloads, and keeps UEIF responsible for neutral identity/provenance only. Host persistence and batch orchestration remain host-runtime responsibilities, not claimed as part of the neutral contract. See [Q3.1 design and acceptance contract](ueif-q3-1-requirement-intake.md).


### Q3.2 implementation record

Q3.2 started on branch `ueif/q3-2-requirement-design-traceability`. The neutral contract binds an exact requirement-envelope digest to a domain-owned design-object revision, rejects cross-domain links and requires rationale for non-covered states. See [Q3.2 design and acceptance contract](ueif-q3-2-requirement-design-traceability.md).


### Q4.1 implementation record

Q4.1 was completed by PR #348, merged as `506ce4c71207a786d6e19c20e72b9b94bf8921b6`. The implementation adds immutable named input requirements, provider/adapter/operation allowlist validation, explicit adapter and tool version pins, content-derived deterministic profile IDs, named artifact binding validation, and revision/domain-bound verification plans. The focused test module is `tests/test_eda_verification_plans.py`. Exact PR head `ce6f9467241f5ba3d5d5a741c818e3c84288d710` passed all 10 CI jobs in run [48224911570](https://github.com/purple-idiot/purpleidiot/actions/runs/48224911570), including build-and-test on Python 3.9–3.13 and MPS optional-extra tests on Python 3.9–3.13. This is software contract acceptance only: no tools were executed, providers installed, artifact bytes inspected or live-tool qualification claimed.


### Q4.7 implementation record

Q4.7 was completed by PR #355, squash-merged as `b511eeac757b5545bbba4079bd6eddb09a3e02ee`. Exact PR head `c2ea67e10dec3181be8673152f33972daad95b97` passed all 10 CI jobs in run [48234271272](https://github.com/purple-idiot/purpleidiot/actions/runs/48234271272), including build-and-test on Python 3.9–3.13 and MPS optional-extra tests on Python 3.9–3.13.

The implementation composes the existing Q3.6 review ledger with Q4.6 evidence bundles. Review gates bind the exact revision, bundle ID and bundle digest; every configured human reviewer must approve. Exception requests require rationale and separate explicit reviewer approval; they never automatically waive a verification. Gate reports include decision and event digests, reviewer status and exception history. Hosts remain responsible for authentication, authorization and durable append-only storage. This is software workflow acceptance only, not live-tool qualification, foundry approval or autonomous engineering sign-off. See [Q4.7 design and acceptance contract](ueif-q4-7-verification-review-gates.md).


### Q4.8 implementation record

Q4.8 was completed by PR #356, squash-merged as `c8735628d839da06ed3e90734561776f44c7fc85`. Exact PR head `67c62ea6e51f37bc5feb9cdf5a21db6b5df214cb` passed all 10 CI jobs in run [48235335972](https://github.com/purple-idiot/purpleidiot/actions/runs/48235335972), including build-and-test on Python 3.9–3.13 and MPS optional-extra tests on Python 3.9–3.13.

The new `tests/test_eda_cross_domain_acceptance.py` exercises TACTO product-definition and Quenting logical-netlist bridges independently. Each scenario preserves its own project/design/revision identity and traverses Q4.1 input/plan validation, Q4.2 workflow scheduling, Q4.3 normalized results, Q4.4 baseline comparison, Q4.5 triage, Q4.6 byte-verified evidence bundling and Q4.7 human review. The regression also confirms that a TACTO baseline cannot be compared with a Quenting candidate.

All artifacts and provider outcomes in this suite are synthetic host fixtures. No provider adapter or executable is dispatched, no native file is parsed by an EDA tool, and no live-tool/PDK/geometry-writer qualification is claimed. Q2.6 remains open for trusted native-artifact handoff and real host/tool smoke evidence. See [Q4.8 design and acceptance contract](ueif-q4-8-cross-domain-acceptance-regression.md).


### Q5.1 implementation record

Q5.1 was completed by PR #357, squash-merged as `96d66cd7e682aace294a733d58273f7ed31e00d2`. Exact PR head `dd9bf98a0b5241b14bc839c5f77a7cc7ec7fe4be` passed all 10 CI jobs in run [48236564017](https://github.com/purple-idiot/purpleidiot/actions/runs/48236564017), including build-and-test on Python 3.9–3.13 and MPS optional-extra tests on Python 3.9–3.13. The implementation adds immutable host-configured local execution profiles, named executable references and an explicit configured/enabled/disabled lifecycle. This is configuration-only: no process execution, executable probing, durable persistence, remote runner or resource enforcement is claimed. See [Q5.1 design and acceptance contract](ueif-q5-1-host-execution-profiles.md).


### Q5.2 implementation record

Q5.2 was completed by PR #358, squash-merged as `b3ede70316a402c4f4908bd9e292c1f8ea88c0ca`. Exact PR head `0dca060cc1828dcee7c381192959b01187a08729` passed all 10 CI jobs in run [48237759862](https://github.com/purple-idiot/purpleidiot/actions/runs/48237759862), including build-and-test on Python 3.9–3.13 and MPS optional-extra tests on Python 3.9–3.13. The contract adds disabled-by-default remote deployments, exact HTTPS origins and runner-ID allowlists, issuer/audience/scope policy and host-authenticated identity authorization. It performs no token verification, network access, DNS resolution, dispatch or artifact transfer. See [Q5.2 design and acceptance contract](ueif-q5-2-remote-runner-contract.md).


### Q5.3 implementation record

Q5.3 was completed by PR #359, squash-merged as `fcc747247684900008afc7841d8cc653992e31ba`. Exact PR head `262b7cd6f9257c2da00fd04c505e9055c59263db` passed all 10 CI jobs in run [48239612940](https://github.com/purple-idiot/purpleidiot/actions/runs/48239612940), including build-and-test on Python 3.9–3.13 and MPS optional-extra tests on Python 3.9–3.13.

The implementation adds immutable opaque secret references, an explicit host-configured provider boundary, mandatory host authorization and purpose allowlists before resolution, sanitized provider/authorization errors, and short-lived closeable secret leases. Focused tests cover public exports, immutability, authorization, invalid values, error sanitization, lease closure and serialization rejection. No vault SDK or live provider is integrated; existing Studio, request, adapter, logging and artifact pipelines are not wired end-to-end to this boundary. Python cannot guarantee secure erasure or prevent copies made by caller/runtime code. This is a software boundary contract, not certification of host memory protection or vault behavior.


### Q5.4 implementation record

Q5.4 was completed by PR #360, squash-merged as `28f8ccfa8d11626237db603b69f1395663a63045`. Exact PR head `9febce9dea9f6f2d6d0330bc372ffd0d40f957d4` passed all 10 CI jobs in run [48241443499](https://github.com/purple-idiot/purpleidiot/actions/runs/48241443499), including build-and-test on Python 3.9–3.13 and MPS optional-extra tests on Python 3.9–3.13.

The implementation adds immutable, versioned host-configured quota policies with canonical SHA-256 digests, typed host-measured usage snapshots and deterministic evaluation for wall time, memory, disk, output, projected concurrency and cancellation grace. Concurrency excess denies admission without directing termination of existing jobs; exceeded execution and cancellation limits request host-side termination. Focused tests cover strict validation, exact-limit behavior, each resource dimension, cancellation grace and deterministic decisions. This is policy/evaluation only: no process measurement, OS/container enforcement, scheduler integration, remote worker enforcement, durable accounting or live termination is claimed.


### Q5.5 implementation record

Q5.5 was completed by PR #361, squash-merged as `9f084bddcf5ace6ec433012f7e9928de3b2bf536`. Exact PR head `80f64eaced065a18ab8ad5dd03a04929c8664881` passed all 10 CI jobs in run [48246117271](https://github.com/purple-idiot/purpleidiot/actions/runs/48246117271), including build-and-test on Python 3.9–3.13 and MPS optional-extra tests on Python 3.9–3.13.

The implementation adds dependency-light structured event records with host-supplied timestamps and redacted canonical JSON attributes; typed counter, gauge and histogram descriptors/observations with bounded allowlisted labels; immutable host-reported adapter health snapshots; freshness-aware diagnostics reports; and a bounded in-memory telemetry sink. Public contracts are exported from `idiot.eda`. Fifteen focused tests cover redaction, immutability, strict validation, finite metric values, high-cardinality label rejection, bounded storage, and fresh/stale/future health. No automatic adapter probing, process execution, exporter, network transmission, filesystem persistence, background thread or mandatory telemetry SDK is introduced. Hosts remain responsible for secure telemetry export, durable storage, retention and operational response.


### Q5.6 implementation record

Q5.6 was completed by PR #362, squash-merged as `4b7152cf1c7f0bf604b46ae1c65c0bf371f8fe8e`. Exact PR head `19c172bb1381e5bf09143778126952edc011fbca` passed all 10 CI jobs in run [48251162977](https://github.com/purple-idiot/purpleidiot/actions/runs/48251162977), including build-and-test on Python 3.9–3.13 and MPS optional-extra tests on Python 3.9–3.13.

The implementation adds an immutable idempotency ledger contract binding key digests to request digests, adapter identities and original UEIF job IDs; a thread-safe bounded in-memory reference store that refuses new claims at capacity rather than evicting existing claims; deterministic retry decisions with explicit normalized-error allowlists, finite attempt ceilings and capped exponential backoff; and interrupted-job reconciliation from fresh host-supplied provider observations. Reconciliation validates both job identities, rejects stale/future/regressive observations, preserves cancellation and unknown states, sanitizes provider failure text and requires a result digest before accepting success. Focused tests cover concurrency, key/adapter conflicts, capacity, state transitions, retry ceilings/backoff and recovery safety. The existing `EDAService.submit` and Studio dispatch paths are not automatically wired to the idempotency ledger; hosts must validate first, atomically persist claims with job records and dispatch only on the first `execute` decision. The memory store is not durable, and provider-side exactly-once execution still requires provider support. No automatic retries, provider polling, resubmission, timers, background workers, network or filesystem persistence are introduced.


### Q5.7 implementation record

Q5.7 was completed by PR #363, merged as `1c7fcf41e1bfad1f77c15cbf719e3490e081e3b0`. Exact PR head `bdb1f1d0620482d754cdc95162573e3740b815ef` passed all 10 CI jobs in run [48271660057](https://github.com/purple-idiot/purpleidiot/actions/runs/48271660057), including build-and-test on Python 3.9–3.13 and MPS optional-extra tests on Python 3.9–3.13.

The implementation adds immutable workspace backup manifests with per-artifact SHA-256 and byte-size identity, fail-closed verification of host-supplied artifact bytes, and deterministic evidence-retention evaluation with per-workspace keep-last rules, protected roles and explicit legal holds. Retention results mark artifacts as retained or eligible for host review; UEIF never restores files, accesses storage, or deletes data. See [Q5.7 design and acceptance contract](ueif-q5-7-backup-retention.md).

### Q5.8 implementation record

Q5.8 is in progress on `ueif/q5-8-security-operational-acceptance`. The threat review maps the Q5.1–Q5.7 trust boundaries, assets, abuse cases, controls and residual host responsibilities. The dependency review records the empty base dependency set, named optional extras, host-managed EDA tools, current CI permission posture and remaining supply-chain/SBOM hardening. Cross-milestone regression tests exercise path-traversal rejection, disabled remote-runner denial, secret authorization ordering, quota decisions, telemetry redaction, idempotent recovery and tampered-backup rejection. Exact-head CI and review remain pending. See [Q5.8 security and operational acceptance](ueif-q5-8-security-operational-acceptance.md).
