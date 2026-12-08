# UEIF Q2.5.1 — AI-Native EDA Architecture

Status: Architecture baseline proposed for implementation. This milestone supersedes the earlier provider-only sequencing while retaining all four approved EDA engines.

## 1. Product direction

Purple Idiot is an AI-native engineering platform. Its own AI capabilities provide engineering intent interpretation, planning, structured design proposals, tool coordination, result analysis and iterative improvement. UEIF is the neutral execution, validation, job, artifact and evidence backbone. Specialist EDA engines perform deterministic engineering operations.

The AI is not a replacement for KiCad, KLayout, ngspice or OpenROAD. Those engines remain authoritative for the operations they actually execute. Likewise, a provider-reported pass is not physical measurement, foundry sign-off, certification or proof that the design meets requirements outside the provider's checks.

## 2. Existing foundation to reuse

The repository already contains substantial AI infrastructure that should be composed rather than duplicated:

- Provider-neutral AI service and model routing/reliability.
- Structured generation and schema validation.
- Native model tool-calling contracts and explicit tool registry.
- Bounded agents and multi-agent DAG orchestration.
- Explicit provider registration and capability declarations.
- UEIF neutral project/request/result/artifact contracts, adapter registry, jobs and provenance.

Q2.5 adds an engineering-specific typed interface and guarded orchestration on top of these foundations. It must not create a second general-purpose AI framework or bypass UEIF's adapter/job lifecycle.

## 3. Target architecture

```text
User / TACTO / Quenting engineering intent
                  |
                  v
       Purple Idiot AI engineering layer
  interpret -> clarify -> plan -> propose -> analyze
                  |
                  v
     Typed Engineering Workflow / Tool Gate
  schema validation | policy | approval | budgets
                  |
                  v
          UEIF neutral core
  project | request | registry | jobs | evidence
          /       |        |        \
         v        v        v         v
      KiCad    KLayout  ngspice   OpenROAD
       API       API     API/       API/
      /CLI      /API    library    flow API
          \       |        |        /
                  v
        Reports, artifacts and telemetry
                  |
                  v
       AI analysis and next-step proposal
                  |
          approval / bounded iteration
                  |
                  v
       Verified evidence and human review
```

## 4. Integration principle: API-first, capability-specific

Use a provider's documented native API when it is available and suitable. A local API, IPC interface, shared library, or controlled CLI may be used where that is the supported integration surface. The adapter hides transport differences behind UEIF; the AI never connects directly to arbitrary provider endpoints or constructs raw shell commands.

Initial provider direction:

| Engine | Preferred integration surface | Initial capability |
|---|---|---|
| KiCad | IPC API / supported Python interfaces; controlled CLI fallback for supported batch checks | Schematic and PCB inspection, ERC/DRC, supported exports |
| KLayout | Python API and layout database | GDSII/OASIS inspection, geometry queries and validated DRC |
| ngspice | Shared-library API where practical; controlled batch interface otherwise | Explicit SPICE netlist simulation and result capture |
| OpenROAD | Supported flow/Tcl interface with generated fixed-template scripts | Digital ASIC floorplan, placement, routing and reports |

The implementation must verify actual version-specific APIs before claiming a workflow is supported. No provider is assumed to expose a hosted HTTP API. Remote execution is an optional host deployment mode, not a prerequisite.

## 5. Typed AI-to-UEIF boundary

The model may propose a structured engineering action, but only registered tools are callable. Every action must resolve to:

- A known UEIF project and domain owner (TACTO or Quenting).
- A registered adapter and declared operation.
- Provider-native input artifacts with media types and content digests.
- A validated, bounded option object matching the operation schema.
- A declared output/evidence expectation.
- An execution policy covering resource limits and whether approval is required.

The model cannot supply executable paths, endpoint URLs, arbitrary scripts, shell fragments, environment variables, credentials, filesystem paths or raw process arguments. Those remain trusted host configuration. Unknown operations, unsupported formats, missing native inputs and invalid options fail closed before side effects.

The AI may request an operation, but UEIF performs deterministic validation and dispatch. The AI must not be able to bypass the adapter registry or call a provider directly.

## 6. Engineering workflow and authority

The target workflow is:

1. Interpret user intent and identify missing engineering constraints.
2. Produce a structured, domain-owned design proposal; do not silently invent physical constraints, components, PDKs, models or platform files.
3. Validate the proposal against domain and provider capability schemas.
4. Identify the required native artifacts and conversion/export steps.
5. Present a reviewable plan, including operations, expected outputs, resource cost and risks.
6. Obtain explicit approval for consequential actions such as design mutation, expensive simulation, remote execution or release/export.
7. Submit each approved operation through UEIF.
8. Collect normalized status, logs, reports and digest-verified artifacts.
9. Analyze provider findings and propose corrections as a new revision.
10. Re-run only the required checks and preserve full revision/provenance history.
11. Present unresolved violations and request human engineering review.

AI-generated corrections are proposals until accepted. Provider checks are evidence for the exact input revision/digests they examined; results must not be carried forward as proof for changed inputs.

## 7. Domain separation and native data

TACTO owns product/electronics requirements, BOM and hardware architecture. Quenting owns quantum/IC design models and logical netlists. Both may use the shared UEIF orchestration and evidence system, but neither imports the other's domain model.

Provider-native artifacts remain explicit:
- KiCad requires KiCad schematic/PCB artifacts. A TACTO Product JSON record is not a PCB layout.
- KLayout requires GDSII/OASIS and compatible technology/rule inputs.
- ngspice requires SPICE netlists and model files.
- OpenROAD requires compatible synthesized Verilog, LEF/DEF, Liberty, SDC and platform configuration.

Domain-owned exporters or reviewed importers must produce these artifacts. AI must not fabricate missing physical data or represent a logical design as a completed physical implementation.

## 8. API and execution security

- Provider adapters are explicitly instantiated by trusted host code; no auto-discovery, auto-install or import-by-string.
- Provider endpoints, executable paths, working directories and environment are trusted host configuration, not model/request fields.
- Remote endpoints, if enabled, use TLS, host allowlists, authenticated service identities and least-privilege credentials.
- Secrets stay in host secret stores/environment and are never sent to the model or persisted in requests, jobs, logs or provenance.
- CLI fallback uses fixed executable plus structured argv and `shell=False`; scripts are generated from validated typed inputs and fixed templates.
- Enforce per-operation time, memory, output, log and concurrency budgets; cancellation is confirmed by the execution host.
- Treat provider output and imported files as untrusted; validate schemas, sizes, paths and digests.
- Keep audit records for user intent, AI proposal, human approval, exact request/input digests, provider/tool versions, outputs and follow-up revisions.
- Default installation remains dependency-free and does not require EDA tools.

## 9. Milestone sequence

- **Q2.5.1 — AI-native architecture and trust boundaries:** this document; approved architecture baseline.
- **Q2.5.2 — typed AI-to-UEIF engineering interface:** schemas, guarded tool registration, policy/approval gates, deterministic dispatch and fake-tool tests.
- **Q2.5.3 — KiCad integration:** API-first adapter, with controlled CLI fallback only for operations not supported by the selected API; ERC/DRC and supported exports.
- **Q2.5.4 — KLayout integration:** Python/layout database adapter, GDSII/OASIS inspection and validated geometry/DRC workflows.
- **Q2.5.5 — ngspice integration:** shared-library-first adapter, explicit netlist/model simulation and bounded result capture.
- **Q2.5.6 — OpenROAD integration:** controlled flow interface, generated fixed-template scripts and digital physical-design reports.
- **Q2.5.7 — AI design/verify/correct orchestration:** bounded iterative workflow, revision binding, result analysis and human review.
- **Q2.5.8 — shared Studio and multi-provider acceptance:** configure all four providers, explicit selection, API diagnostics, audit/evidence, security and Python 3.9–3.13 CI.
- **Q2.6 — end-to-end engineering acceptance:** TACTO and Quenting scenarios with representative native artifacts and documented real-tool smoke tests.

## 10. Acceptance criteria

1. Existing AIService, structured generation, tool-calling and orchestration foundations are reused.
2. AI-to-UEIF actions are typed, schema-validated, allowlisted and dispatched only through registered adapters.
3. Human approval gates are enforced for consequential operations and design revisions.
4. All four providers can be configured together and selected explicitly; each exposes only verified capabilities.
5. Local API, IPC, shared-library and controlled CLI transports are encapsulated behind adapters; no unsupported hosted API is assumed.
6. Provider-native artifacts and required technology/model/platform inputs are explicit and digest-bound.
7. The model cannot choose endpoints, executables, scripts, credentials, filesystem paths or arbitrary arguments.
8. Jobs are bounded, observable, cancellable where the host can confirm cancellation, and auditable.
9. AI analysis never upgrades provider assertions into physical/foundry sign-off.
10. Fake providers cover success, violations, unavailable tools, timeouts, cancellation, malformed outputs, unsafe inputs and digest integrity.
11. Default install remains dependency-free; Python 3.9–3.13 CI passes.
12. Real-tool smoke tests are clearly distinguished from fake-provider tests and are run only where the corresponding engine/version is installed.

## 11. Non-goals

- Building a new foundation model as part of this milestone.
- Replacing specialist EDA engines with language-model guesses.
- Assuming every provider has a hosted REST API.
- Arbitrary model-directed shell, script, URL or filesystem execution.
- Automatic generation of missing PDKs, SPICE models, Liberty files or physical design constraints.
- Claiming design correctness, fabrication readiness or certification from AI opinion or a single provider pass.


---

# Q2.5 Provider integration matrix and execution plan

This section retains the approved four-provider scope and defines the adapter work governed by Q2.5.1.

## Provider matrix

| Provider | Domain fit | Initial workflows | Required native inputs |
|---|---|---|---|
| KiCad | TACTO electronics | Schematic/PCB inspection, ERC/DRC, supported exports | KiCad-native schematic and PCB files |
| KLayout | Quenting IC/photonic layout; general layout | GDSII/OASIS inspection, geometry queries and validated DRC | GDSII/OASIS plus compatible technology/rule inputs |
| ngspice | TACTO electronics | Batch circuit simulation and result capture | SPICE netlists and model files |
| OpenROAD | Quenting digital ASIC | Floorplan, placement, routing and reports | Synthesized Verilog, LEF/DEF, Liberty, SDC and compatible platform configuration |

These providers are complementary, not interchangeable. TACTO Product JSON is not a KiCad PCB design or SPICE netlist; a Quenting logical netlist is not a physical layout or a complete OpenROAD flow. Domain-owned exporters/importers must create or validate provider-native artifacts.

## Delivery tracking

- **Q2.5.1 — AI-native architecture and trust boundaries:** baseline defined in this document.
- **Q2.5.2 — typed AI-to-UEIF engineering interface:** planned.
- **Q2.5.3 — KiCad API-first integration:** planned.
- **Q2.5.4 — KLayout Python/API integration:** planned.
- **Q2.5.5 — ngspice shared-library/API integration:** planned.
- **Q2.5.6 — OpenROAD controlled flow integration:** planned.
- **Q2.5.7 — AI design/verify/correct orchestration:** planned.
- **Q2.5.8 — shared Studio multi-provider acceptance:** planned.
- **Q2.6 — TACTO and Quenting end-to-end engineering acceptance:** planned.

Every adapter milestone includes capability/version diagnostics, typed input validation, explicit trusted host configuration, bounded execution, normalized UEIF results, digest-bound evidence, fake-provider tests and documentation. Real-tool smoke tests are separately reported and never inferred from fake tests.
