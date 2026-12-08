# Product Roadmap

## Foundation delivered in 0.2

- Core runtime and lifecycle management
- Module contracts, registration, entry-point discovery, and dependency ordering
- Shared provider registry, event bus, and runtime configuration
- Provider-neutral AI text-generation service
- OpenAI-compatible hosted and local model adapter
- Bounded agent orchestration with explicit tool registration
- Creative projects, characters, locations, scenes, and AI-assisted scene drafting
- Automated builds and compatibility tests across Python 3.9–3.13
- Semantic and hybrid memory retrieval, explicit review-gated writes, isolation, and recovery

## Completed AI milestones

- M22 Agent Memory Integration: complete (retrieval, explicit review-gated writes, isolation, recovery, and API documentation)
- M23 Structured Generation and Model-Native Tool Calling: complete (structured generation, native tool calling, Agent integration, reliability, documentation, and Python 3.9–3.13 CI)
- M24 Model Routing and Provider Reliability:
  - M24.1 routing and reliability design contract: complete
  - M24.2 route, capability, and retry-policy contracts: complete
  - M24.3 capability-aware AIService routing integration: complete
  - M24.4 typed provider failure classification: complete
  - M24.5 bounded retry and explicit fallback execution: complete
  - M24.6 circuit-breaker and host-consumable telemetry hooks: complete
  - M24.7 reliability, regression, documentation, and Python 3.9–3.13 CI review: complete
- M25 Multi-Agent Orchestration:
  - M25.1 multi-agent orchestration design contract: complete
  - M25.2 immutable orchestration contracts and DAG validation: complete
  - M25.3 deterministic sequential scheduler and dependency ordering: complete
  - M25.4 bounded dependency handoff, partial results, and fail-fast semantics: complete
  - M25.5 reliability, API documentation, and Python 3.9–3.13 CI review: complete
- M26 Anthropic Native Provider:
  - M26.1 adapter design contract and compatibility boundaries: complete
  - M26.2 text-generation adapter: complete
  - M26.3 structured-generation adapter: complete
  - M26.4 native tool-calling adapter: complete
  - M26.5 reliability, documentation, and Python 3.9–3.13 CI review: complete

## AI capabilities planned

- Additional native provider adapters
- Additional image, audio, and video generation provider adapters and integrations

## Planned AI milestone

- M35 Provider-Neutral Image Generation:
  - M35.1 image-generation request/response and provider capability contract: complete
  - M35.2 provider-neutral image request/response contracts, explicit image-provider registry, bounded service, and fake-provider tests: complete
  - M35.3 generated-image decoding/validation, byte and dimension limits, Creative storage, and character asset association: complete
  - M35.4 Character Studio preview, variation, and approval workflow: complete
  - M35.5 fake-provider regression tests, documentation, and Python 3.9–3.13 CI review: complete
  - M35.6 real image-provider adapter integration and operational acceptance:
    - M35.6.1 repository inventory, adapter boundary, security requirements, and acceptance plan: complete
    - M35.6.2 self-hosted ComfyUI adapter design and local API integration: selected; implementation in progress
    - M35.6.3 two-tier end-user hardware-aware model profiles and reference-conditioning acceptance: pending representative hardware benchmarks
    - M35.6.4 Character Studio end-to-end and Python 3.9–3.13 CI closeout: pending M35.6.3

## Product engineering module — TACTO (opt-in development)

TACTO is an opt-in product-engineering module in the Purple Idiot source tree and is merged into `main` via [PR #157](https://github.com/purple-idiot/purpleidiot/pull/157). It is intentionally not part of the default built-in registration set; hosts opt in by registering and configuring the module.

- Phase 1 — module lifecycle, public export, and opt-in registration: complete
- Phase 2 — product identity, requirements, specifications, revision history, and local JSON workspace: complete
- Phase 3 — product subsystems and hardware/software architecture components: complete
- Phase 4 — structured BOM, supplier-source metadata, alternates, and BOM revision history: complete
- Phase 5 — verification cases, procedures, acceptance criteria, and plan revisions: complete
- Phase 6 — operator-reported verification runs and external evidence references: complete
- Phase 7 — Concept/Feasibility/EVT/DVT/PVT/MP lifecycle gates and review decisions: complete
- Phase 8 — DFM/DFA findings, manufacturing operations, work instructions, tooling, pilot lots, and production-readiness reviews: complete
- Phase 9 — NCR/CAPA quality records, cross-domain engineering change-impact analysis, reviewed change requests, and controlled change orders: complete
- TACTO UI.1 — local Studio workspace shell, product selection/creation, requirements, quality and change-control workflows: complete
- TACTO UI.2 — product-definition revisions and specifications; architecture/BOM authoring; verification-plan/run/evidence-reference authoring; lifecycle gate definition/review; DFM/DFA assessments; manufacturing operations, work instructions, tooling, pilot lots, and production-readiness review forms: complete and merged in [PR #159](https://github.com/purple-idiot/purpleidiot/pull/159).

**TACTO baseline closeout (2026-12-05):** Phases 1–9 and Studio UI.1–UI.3.5 are implemented and merged into `main`. The initial local product-engineering workflow is complete for requirements, architecture, BOM, verification records, lifecycle reviews, manufacturing planning, quality/change control, CRM/sourcing, inventory, quotes, purchase orders and goods receipts. Post-merge CI passed across Python 3.9–3.13 in run #47536612643. Existing-record edit/delete beyond product details and PO actions, bulk workspace import/export, contact maintenance, multi-user authorization, and external PLM/ERP/MES integrations are follow-on enhancements, not claimed as delivered.

TACTO is provider-neutral and offline-first. It records engineering metadata, references, revisions, and human decisions; it does not replace CAD/EDA, simulation, physical testing, supplier/ERP/MES systems, factory execution, or product certification. See the [TACTO developer guide](user-guide.md#tacto-product-engineering-module), [architecture](architecture.md#tacto), [public API](api.md#tacto-product-engineering-module), and [master review register](master-repository-review-register.md).

## FRS foundation

- Provider-neutral FRS foundation delivered in 0.2:
  - RTSP camera configuration and validation contracts: complete
  - Normalized face-detection and face-match records: complete
  - Pluggable backend lifecycle and built-in module registration: complete
  - Concrete camera capture/RTSP decoding, face inference, tracking, enrollment, biometric storage, retention, and access-control policy: not included; require separately designed and reviewed implementations

## Completed Creative milestones

- M27 Creative Screenplay Structure and Formatting:
  - M27.1 screenplay structure and formatting design contract: complete
  - M27.2 typed screenplay element model, backward-compatible scene integration, and versioned serialization: complete
  - M27.3 Fountain formatting for typed screenplay elements: complete
  - M27.4 validation, documentation, regression, and Python 3.9–3.13 CI review: complete
- M28 Character Relationships and Continuity:
  - M28.1 relationship graph and continuity timeline design contract: complete
  - M28.2 immutable relationship model and project integration: complete
  - M28.3 scene-anchored continuity facts and explicit story order: complete
  - M28.4 deterministic continuity validation and API documentation: complete
  - M28.5 reliability, regression, and Python 3.9–3.13 CI review: complete
- M29 Scene Breakdown, Shot Design, and Storyboards:
  - M29.1 scene breakdown, shot design, and storyboard design contract: complete
  - M29.2 immutable beat, shot, and storyboard models with version-5 serialization: complete
  - M29.3 project/service validation and shot-to-beat integrity: complete
  - M29.4 API documentation, architecture updates, and regression review: complete
  - M29.5 reliability and Python 3.9–3.13 CI closeout: complete

## Completed Creative milestone

- M30 Media Asset Management:
  - M30.1 asset identity, metadata, association, storage, and lifecycle design contract: complete
  - M30.2 project-scoped asset metadata, associations, and schema-v6 serialization: complete
  - M30.3 storage adapter contract and confined local filesystem backend: complete
  - M30.4 asset import, retrieval, replacement, and deletion lifecycle: complete
  - M30.5 validation, API documentation, full regression review, and Python 3.9–3.13 CI closeout: complete

## Completed Creative milestone

- M31 Creative Editing Timeline:
  - M31.1 editing timeline design contract: complete
  - M31.2 sequence, track, clip models, and schema-v7 serialization: complete
  - M31.3 deterministic non-destructive editing operations: complete
  - M31.4 timeline validation and asset-reference regression: complete
  - M31.5 API documentation, full regression review, and Python 3.9–3.13 CI closeout: complete

## Completed Creative milestone

- M32 Rendering and Export Workflows:
  - M32.1 render pipeline and backend design contract: complete
  - M32.2 render request/profile/job contracts: complete
  - M32.3 render coordination and job lifecycle: complete
  - M32.4 optional isolated local FFmpeg render backend: complete
  - M32.5 API documentation, integration regression, and Python 3.9–3.13 CI closeout: complete

The M32 baseline remains dependency-light: FFmpeg is an optional host-installed executable, not a required Python dependency. M33 extends the renderer with optional synchronized audiovisual export while retaining the video-only profile.

## Completed Creative milestone

- M33 Audio Production:
  - M33.1 audio production design contract, compatibility boundaries, model/serialization strategy, mix semantics, and renderer capability strategy: complete
  - M33.2 validated non-destructive audio clip/track controls and backward-compatible schema-v8 project serialization: complete
  - M33.3 deterministic audio mix planning, timeline validation, and regression coverage: complete
  - M33.4 optional FFmpeg audiovisual rendering, cancellation/failure handling, and output asset registration: complete
  - M33.5 API documentation, end-to-end integration tests, and Python 3.9–3.13 CI closeout: complete

## Completed Creative milestone

- M34 Production Integrations:
  - M34.1 integration architecture, adapter capabilities, interchange fidelity, package safety, and import conflict policy: complete
  - M34.2 OTIO interchange adapter for Creative sequence import/export, optional dependency boundary, and loss reporting: complete
  - M34.3 portable media package, sidecar manifest, checksum verification, and confined asset handoff: complete
  - M34.4 DaVinci Resolve application adapter:
    - M34.4.1 target selection and Resolve-specific integration design contract: complete
    - M34.4.2 optional adapter, package handoff, and OTIO import proposal: complete
    - M34.4.3 safety, capability, package-boundary, symlink, and no-side-effect regression review: complete
    - M34.4.4 direct-scripting evaluation and documented deferral; manual OTIO handoff retained as the supported baseline: complete
  - M34.5 integration documentation, end-to-end tests, Python 3.9–3.13 CI, and roadmap closeout: complete

## Creative capabilities planned

- Further production integrations beyond the first supported interchange/application adapters

## Ecosystem capabilities planned

- Secure module distribution and dependency resolution
- Module compatibility and version policies
- JavaScript, Dart, C/C++, and Rust integration paths
- Developer tooling and project scaffolding


## Unified EDA Integration Framework (UEIF)

UEIF is an opt-in, domain-neutral EDA integration layer inside the Purple Idiot framework. TACTO and Quenting retain ownership of their respective design models and remain independently usable. UEIF does not bundle a CAD engine, simulator, DRC/LVS engine, PDK, or hardware provider.

- Q1.1 — TACTO/Quenting repository audit and dependency-boundary review: complete; merged in [PR #295](https://github.com/purple-idiot/purpleidiot/pull/295).
- Q1.2 — common project envelope, adapter, job, artifact-trust, provenance, security and compatibility contracts: complete; merged in [PR #296](https://github.com/purple-idiot/purpleidiot/pull/296).
- Q1.3 — opt-in `idiot.eda` package with versioned project/design/payload/artifact/capability/request/result contracts, canonical digests and validation tests: complete; merged in [PR #297](https://github.com/purple-idiot/purpleidiot/pull/297). Python 3.9–3.13 build/test and MPS optional-extra matrix passed (10/10 jobs).
- Q1.4 — explicit in-process adapter protocol, registry, deterministic capability matching and conformance tests: complete; merged in [PR #298](https://github.com/purple-idiot/purpleidiot/pull/298). Python 3.9–3.13 build/test and MPS optional-extra matrix passed (10/10 jobs).
- Q1.5 — bounded job orchestration, lifecycle transitions, cancellation and normalized failures: complete; merged in [PR #299](https://github.com/purple-idiot/purpleidiot/pull/299). Python 3.9–3.13 build/test and MPS optional-extra matrix passed (10/10 jobs).
- Q1.6 — provenance capture, artifact verification and host-provided persistence boundary: complete; merged in [PR #300](https://github.com/purple-idiot/purpleidiot/pull/300). Python 3.9–3.13 build/test and MPS optional-extra matrix passed (10/10 jobs).
- Q1.7 — independent TACTO and Quenting domain bridges, canonical payload serialization and Q7 compatibility regression coverage: complete; merged in [PR #301](https://github.com/purple-idiot/purpleidiot/pull/301). Python 3.9–3.13 build/test and MPS optional-extra matrix passed (10/10 jobs).

Hard boundaries: no automatic plugin discovery or import-by-string; no domain cross-imports; no universal PCB/quantum component schema; no mandatory third-party dependencies; provider success remains a provider assertion, not physical sign-off or certification.

## UEIF Q2 — Shared EDA Workbench

Q2 turns the merged UEIF integration foundation into a shared Studio experience. The existing FastAPI-based Purple Idiot Studio is the host; TACTO and Quenting retain their independent engineering models and domain-owned workflows.

- Q2.1 — shared EDA Workbench architecture, dependency boundaries, user flows, Studio API target, workspace/persistence constraints and security model: architecture defined in [docs/ueif-q2-1-workbench-architecture.md](ueif-q2-1-workbench-architecture.md); implementation follows in Q2.2.
- Q2.2 — local workbench workspace, TACTO Product onboarding, Quenting logical-netlist import, and shared project list/detail experience: complete; merged in [PR #304](https://github.com/purple-idiot/purpleidiot/pull/304). Python 3.9–3.13 build/test and MPS optional-extra matrix passed (10/10 jobs).
- Q2.3 — explicit host-configured adapter instances, capability presentation, user selection and request validation without provider execution: complete; merged in [PR #306](https://github.com/purple-idiot/purpleidiot/pull/306). Python 3.9–3.13 build/test and MPS optional-extra CI passed (10/10 jobs).
- Q2.4 — durable job submission/list/detail/cancellation, status refresh, result summaries and artifact provenance viewer: complete (PR #308; CI 10/10). Scope and acceptance criteria: [Q2.4 job operations and evidence](ueif-q2-4-job-operations-evidence.md).
- Q2.5.1 — AI-native EDA architecture, reuse of existing AIService/structured generation/tool-calling/orchestration, provider API strategy and trust boundaries: complete; merged in PR #314 (CI 10/10).
- Q2.5.2 — typed AI-to-UEIF engineering interface, guarded tool registration, schema validation, policy/approval gates and deterministic dispatch: complete; merged in PR #313 (CI 10/10).
- Q2.5.3 — KiCad IPC-first adapter for board inspection, Gerber/netlist export and fixed CLI ERC/DRC fallback: merged in PR #315 (CI 10/10); real KiCad 11 smoke tests remain before production use. See [Q2.5.3 KiCad adapter](ueif-q2-5-3-kicad-ipc-adapter.md).
- Q2.5.4 — KLayout batch adapter for GDSII/OASIS inspection, conversion and host-configured DRC: merged in PR #316 (CI 10/10); real KLayout/PDK DRC acceptance remains before production use. See [Q2.5.4 KLayout adapter](ueif-q2-5-4-klayout-batch-adapter.md).
- Q2.5.5 — ngspice batch adapter for bounded SPICE simulation and digest-bound raw/log evidence: complete; merged in [PR #317](https://github.com/purple-idiot/purpleidiot/pull/317) (CI 10/10). Real ngspice smoke tests with representative decks remain before production use. See [Q2.5.5 ngspice adapter](ueif-q2-5-5-ngspice-batch-adapter.md).
- Q2.5.6 — OpenROAD controlled digital physical-design flow integration: implementation in progress on `ueif/q2-5-6-openroad-adapter`; design boundary defined in [Q2.5.6 OpenROAD adapter](ueif-q2-5-6-openroad-adapter.md).
- Q2.5.6 — OpenROAD controlled flow integration for digital ASIC physical design: planned.
- Q2.5.7 — bounded AI design/verify/correct orchestration with revision-bound evidence and human review: planned.
- Q2.5.8 — shared Studio multi-provider configuration, diagnostics, audit/evidence, security and Python 3.9–3.13 CI closeout: planned.
- Q2.6 — TACTO and Quenting end-to-end engineering acceptance using representative native artifacts: planned.

Q2 boundaries: extend the existing Studio host rather than creating a second server; no universal PCB/quantum design schema; no automatic tool discovery/installation; no arbitrary shell execution; no credentials in project/job/provenance payloads; no claim of fabrication sign-off from provider success.

## M35.6 local image-runtime integration

- M35.6.2a cross-vendor hardware inventory (NVIDIA, AMD, Intel, Apple) and explicit host-verified backend profile assessment: implementation, focused tests, and Python 3.9–3.13 CI complete.
- M35.6.2b validated lightweight/quality ComfyUI workflow profiles and accelerator coverage: pending representative PC benchmarks; no model is automatically selected without validated profile evidence.
- M35.6.2c loopback ComfyUI provider adapter and hardware-profile registration helper: implementation, 20 deterministic transport/workflow tests, and Python 3.9–3.13 CI complete; live ComfyUI/model/reference-conditioning acceptance remains pending.
- M35.6.3 Linux container resource limits: cgroup v1/v2 memory and CPU discovery, path confinement, focused tests, and Python 3.9–3.13 CI complete. Nonstandard mount layouts, disk quotas, and real inference acceptance remain outside the verified scope.


## TACTO UI.3 — CRM, sourcing, inventory and procurement

**Status:** UI.3.1–UI.3.4 merged in [PR #160](https://github.com/purple-idiot/purpleidiot/pull/160). UI.3.5 merged in [PR #161](https://github.com/purple-idiot/purpleidiot/pull/161) as commit `27852c7b783a878a00dc056336197ac4604830a1`. Post-merge main CI run [#47536612643](https://github.com/purple-idiot/purpleidiot/actions/runs/47536612643) passed all five Python versions (3.9–3.13), packaging, clean-install and Studio asset checks.

- UI.3.1 Developer-owned CRM contact directory for suppliers, manufacturers, distributors, customers and service providers: complete.
- UI.3.2 Reusable CRM-to-BOM supplier relationships with manual sourcing metadata: complete.
- UI.3.3 Append-only stock movement ledger and balance projections: complete.
- UI.3.4 Stock-position reports for on-hand, reserved, available, incoming and one-build BOM shortage: complete.
- UI.3.5 Supplier quote records and currency-separated comparison, single-supplier/single-currency purchase orders, draft/issue/partial receipt/received/cancelled lifecycle, and goods-receipt posting to inventory: implemented and CI-verified on PR #161; merge pending review approval.
- Procurement prices, validity dates and lead times are manual snapshots. Comparisons rank only within the same currency; no exchange rate or tax/freight landed-cost calculation is inferred.
- Inventory and procurement remain local-workspace/single-user records. No live supplier, accounting, ERP, warehouse, or payment integration is connected.
- Deferred: authenticated multi-user permissions, invoices/accounting, stock valuation, multi-level MRP, bulk import/export, and external ERP/PLM/MES integration.


## Quantum engineering module — Quenting

Quenting is an independent opt-in module, developed on `feature/quenting-quantum-engineering-mainline`.

- QNT-01 — public Python namespace, Project/Chip facade, circuit/gate model, state-vector simulator, seeded shot sampling and stochastic Pauli/readout noise: implemented; full CI passed on Python 3.9–3.13 (run 47554025922).
- QNT-02 — three-qubit bit-flip/phase-flip repetition-code helpers, density-matrix simulator with Kraus channels, matrix-free Pauli Hamiltonian dynamics, Bloch/fidelity/entanglement metrics and conservative circuit optimization, connectivity-aware SWAP routing, OpenQASM 2.0 export and generic sequential rectangular-pulse simulation: implemented.
- QNT-03 — validated parameter schemas for five hardware families, parametric qubit/coupler layout, generic bounds/spacing checks, JSON/SVG planning exports, ZIP engineering bundles and independent material/BOM registers: implemented.
- QNT-04 — fabrication traveler drafts, virtual lab, explicit hardware-lab, QPU and foundry backend contracts, measurement records, T1/T2 characterization/calibration and T1/T2-derived density noise, yield/reliability analysis and production-evidence checklist: implemented.
- QNT-05 — Studio simulator and layout-planner UI with local API endpoints: implemented; full CI and human UI review pending.
- QNT-06 — calibrated platform Hamiltonians, simultaneous/shaped pulses and full electromagnetic/optical/ion-trap physical models: planned; a generic sequential rectangular-pulse engine is implemented.
- QNT-07 — technology-specific EDA, PDK integration, GDSII/OASIS generation, DRC/LVS and foundry handoff: planned.
- QNT-08 — vendor instrument adapters, physical calibration, measured characterization, reliability qualification and production certification: planned.

The state-vector and dense density-matrix engines are small-system simulators. Platform parameter schemas are validated inputs, not calibrated physical solvers. Layout and fabrication records are planning artifacts only. No actual hardware measurement, fabrication, yield qualification or production certification is claimed.


**Validation checkpoint:** The latest complete code revision ff158badc6fa8ea357e92de94f745daa48b25832 passed GitHub Actions run 47556360182 across Python 3.9, 3.10, 3.11, 3.12 and 3.13. This includes QEC, pulse simulation, OpenQASM, characterization, BOM/bundle, QPU/foundry adapter contracts, design review and Studio endpoints. Subsequent branch updates are documentation-only.


## Quenting — quantum engineering roadmap

Quenting's phased product roadmap and session handoff register are maintained in [Quenting Product Roadmap](quenting-roadmap.md) and [Quenting Development Progress Register](quenting-progress.md). The merged foundation is the baseline; Q1 simulation correctness and backend contracts is the next implementation phase. See the roadmap for phase exit criteria and the progress register for the exact continuation point.
