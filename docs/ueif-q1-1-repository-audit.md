# UEIF Q1.1 — TACTO and Quenting Repository Audit

Status: Repository audit complete; no runtime code changed.
Baseline: `purple-idiot/purpleidiot` `main` at `d874a2491de69855bf68742dcd76631f14d5f705`.
Purpose: establish the existing boundaries and reusable capabilities before designing the Unified EDA Integration Framework (UEIF).

## 1. Repository and packaging baseline

- TACTO and Quenting are both opt-in domain modules inside the Purple Idiot Python framework repository; they are not separate repositories in the current GitHub organization inventory.
- Package source lives under `src/idiot/tacto` and `src/idiot/quenting`.
- The package targets Python 3.9+ and declares no mandatory runtime dependencies. Optional extras are used for selected integrations.
- The audit therefore recommends an independently versioned, opt-in EDA package inside the existing monorepo as the first delivery boundary. A repository split can be considered later if distribution, ownership or release cadence requires it; it is not a prerequisite for architectural independence.

## 2. TACTO baseline

TACTO already models and manages:

- Product identity, requirements, specifications and revisions.
- Product subsystems and hardware/software architecture components.
- Component interfaces, requirement links and attributes.
- Structured BOM items, suppliers, alternates and reference designators.
- Verification cases, operator-reported verification runs and external evidence references.
- Lifecycle gates, DFM/DFA assessments, manufacturing operations, work instructions, tooling and pilot lots.
- Production-readiness reviews, NCR/CAPA, engineering change requests/orders, procurement and supply-chain records.
- A local Studio workflow and filesystem-backed product workspaces.

Relevant implementation: `src/idiot/tacto/models.py`, `service.py`, `workspace.py`, `procurement.py`, and `supply_chain.py`.

### TACTO gap for EDA

The audited TACTO domain does not currently provide a schematic/netlist model, PCB layout model, CAD authoring engine, simulator adapter, DRC/LVS adapter or fabrication-format exporter. It stores product architecture, BOM and verification metadata, which are useful upstream inputs and downstream evidence references for an EDA integration.

TACTO must remain usable without UEIF and must not acquire a hard dependency on Quenting.

## 3. Quenting baseline

Quenting already contains a substantial quantum-specific EDA and physical-design contract surface:

| Existing capability | Current boundary |
|---|---|
| Q7.1 logical netlist | Versioned logical connectivity, strict validation and deterministic digest; no electrical or physical inference |
| Q7.2 placement binding | Explicit logical-component to existing qubit/coupler geometry mapping; generic bounds and spacing only |
| Q7.3 PDK import | Caller-supplied PDK identity, units, layer map and provenance; no source authentication |
| Q7.4 design-rule metadata | Rule-deck metadata/provenance, not a general-purpose rule execution engine |
| Q7.5 DRC/LVS adapters | Provider-neutral request/result contracts and evidence references; no bundled DRC/LVS engine or automatic provider discovery |
| Q7.6 geometry/export | Current parametric qubit/coupler geometry validation and explicit GDSII/OASIS adapter boundary; no writer, polygon engine or foundry sign-off |
| Q7.7 multiphysics | Adapter contracts for electromagnetic, optical, thermal and packaging analyses; no bundled solvers |
| Q7.8 release gate | Evidence-completeness and identity-binding gate; does not run the underlying tools |

Relevant implementation includes `netlist.py`, `netlist_placement.py`, `pdk.py`, `design_rules.py`, `eda.py`, `geometry_export.py`, `multiphysics.py`, `physical_design_release.py`, and the existing `layout.py`.

### Quenting gap for shared EDA

The current contracts are valuable and must be preserved, but they are domain-shaped: they depend on Quenting concepts such as `QuantumChipLayout`, qubit/coupler geometry, and quantum physical-design evidence. They are not yet a neutral integration layer for TACTO's PCB/electronics workflows.

Quenting must remain usable without TACTO and without UEIF. No Q13 work is implied or authorized by this audit.

## 4. Shared opportunities

The following concerns are common enough to justify a reusable integration layer:

- Tool identity, version and capability declarations.
- Explicit adapter registration and selection.
- Typed execution requests and results.
- Job lifecycle, cancellation and failure reporting.
- Input/output artifact references and checksums.
- Provenance, reproducibility metadata and evidence capture.
- Format/tool capability negotiation.
- Stable validation errors and adapter conformance tests.
- Optional dependency isolation and safe execution boundaries.

The domain-specific models must remain owned by their respective platforms. UEIF should not force PCB and quantum designs into one universal electrical/geometry schema.

## 5. Proposed dependency direction

```text
TACTO domain models ──> TACTO EDA adapter ──┐
                                            │
                                            v
                                      UEIF core
                                            ^
                                            │
Quenting domain models -> Quenting adapter ─┘

UEIF core -> explicitly selected external tools/adapters
```

Rules:

1. TACTO and Quenting do not depend on one another.
2. UEIF has no imports from either domain package.
3. Each platform owns its requirement model, domain design model and translation into UEIF requests.
4. UEIF owns generic adapter contracts, tool capability discovery/registration, execution orchestration, job state, artifact references, provenance and conformance validation.
5. External tools remain optional, explicitly configured and replaceable.
6. A provider-reported result is not independently verified physical truth, certification or foundry sign-off.
7. Preserve existing Quenting public APIs and behavior during any extraction; use compatibility facades/adapters rather than a breaking move.

## 6. Recommended package boundary

Initial implementation target: `src/idiot/eda/` as an opt-in, domain-neutral package within the Purple Idiot monorepo.

Proposed internal areas (names are provisional until Q1.2 architecture review):

- `contracts.py`: common tool, capability, request, result and artifact contracts.
- `registry.py`: explicit adapter registration and capability lookup.
- `jobs.py`: bounded execution lifecycle and cancellation/error semantics.
- `provenance.py`: reproducibility metadata and content-addressed evidence references.
- `validation.py`: shared contract and conformance checks.
- Platform adapters remain in `idiot.tacto` and `idiot.quenting`; no cross-imports between them.

Do not create a universal schematic, PCB, quantum-layout or PDK data model in the core. Those are domain-specific exchange formats or adapter payloads.

## 7. Audit findings and documentation debt

- `docs/roadmap.md` and `docs/user-guide.md` describe TACTO as merged and its baseline complete.
- The TACTO section in `docs/architecture.md` still describes an unmerged feature branch and an earlier implementation state. It is stale and should be reconciled in a documentation-only follow-up.
- Existing Quenting Q7 documentation establishes explicit boundaries around provider assertions, geometry scope, PDK provenance and the absence of bundled physical tools. UEIF must preserve these limitations rather than imply that an adapter contract is a CAD engine.
- Existing Quenting Q7 code and tests are candidate compatibility fixtures for UEIF's generic adapter contract, not code to move wholesale into the shared core.

## 8. Q1.1 exit assessment

**Pass:** both domain baselines and their boundaries are identified; shared concerns and dependency direction are documented; no code or public API was changed.

**Open for Q1.2:** settle the generic contract surface, adapter lifecycle, job semantics, artifact trust model, plugin loading policy and compatibility strategy. No real external tool adapter should be selected until the contract and tool availability are verified.

## 9. Source files inspected

- `pyproject.toml`, `docs/roadmap.md`, `docs/user-guide.md`, `docs/architecture.md`
- `src/idiot/tacto/models.py`, `src/idiot/tacto/service.py`
- `src/idiot/quenting/netlist.py`, `netlist_placement.py`, `pdk.py`, `design_rules.py`, `eda.py`, `layout.py`, `geometry_export.py`, `multiphysics.py`, `physical_design_release.py`
- Quenting Q7.1–Q7.8 design notes and associated test modules.
