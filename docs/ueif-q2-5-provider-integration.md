# UEIF Q2.5 — Multi-Provider EDA Integration Plan

Status: Multi-provider scope approved. Four initial integrations are in scope: KiCad, KLayout, ngspice and OpenROAD.

## 1. Objective

Integrate four complementary external EDA tools behind the existing neutral `idiot.eda.EDAAdapter` protocol. Keep the core dependency-free and preserve independent TACTO and Quenting design ownership.

This is a multi-provider program, not a one-provider choice. Each integration is an independent, optional adapter. Hosts may enable any subset; the workbench presents configured capabilities and users explicitly select the adapter for each job.

The architecture remains open to additional tools after these four.

## 2. Verified baseline

The merged baseline already provides:

- Versioned neutral project, request, result, artifact and capability contracts.
- Explicit in-process adapter registration; no package discovery or import-by-string.
- Capability matching and explicit adapter selection.
- Durable Studio jobs, refresh/cancellation requests, result summaries and provenance.
- Input payload digest verification and bounded public evidence.
- TACTO and Quenting project bridges without cross-domain imports.

The remaining work is to add real tool adapters, safe host configuration and availability diagnostics, domain-owned input/export bridges where required, and provider-specific conformance tests.

## 3. Multi-provider integration matrix

| Provider | Initial workflows | Main domain fit | Required input boundary |
|---|---|---|---|
| KiCad CLI | Schematic ERC, PCB DRC, manufacturing/export reports | TACTO electronics | KiCad-native schematic/PCB artifacts; a TACTO Product JSON record is not itself a PCB design |
| KLayout | GDSII/OASIS inspection, geometry checks and scripted DRC workflows | Quenting IC/photonic layout; also general layout | GDSII/OASIS layout plus explicitly selected, compatible technology/rule inputs |
| ngspice | Batch circuit simulation and reproducible simulation outputs | TACTO electronics | SPICE netlist/model files; a product record or quantum logical netlist is not a SPICE circuit |
| OpenROAD | Digital ASIC floorplanning, placement, routing and reports | Quenting digital ASIC flows | Synthesized Verilog, LEF/DEF, Liberty, SDC and a compatible platform/technology configuration |

These tools are complementary, not interchangeable. They do not all consume the same payload, and none is a universal PCB/IC/quantum EDA backend. The UEIF envelope stays neutral while domain-owned export/translation steps create provider-native inputs. A bridge must never invent missing physical design data from a logical netlist or product description.

## 4. Integration architecture

```text
TACTO-owned engineering data                 Quenting-owned design data
          |                                             |
          +---- domain-owned exporters / validated input artifacts ----+
                                                                        |
Studio host configuration (trusted code)                               |
          |                                                             |
          v                                                             v
UEIF AdapterRegistry <---- explicit adapter selection by the user
   |           |            |             |
   v           v            v             v
 KiCad       KLayout      ngspice       OpenROAD
 adapter     adapter      adapter       adapter
   |           |            |             |
   +------ provider-native tool processes / local APIs ----------------+
                              |
                              v
                 UEIF jobs, results and provenance
```

Rules:

1. Provider-specific imports and executable integrations live only inside their adapter modules.
2. The default Purple Idiot install does not require an EDA executable or vendor SDK.
3. Each adapter instance is constructed by trusted host code and explicitly registered; no automatic discovery, import-by-string, auto-install or hidden default.
4. Hosts may configure all four adapters at once. The user selects the adapter for each job; there is no implicit provider fallback.
5. Native executable paths and environment configuration are trusted host settings, never request fields or browser-controlled values.
6. If a provider uses a CLI, the adapter invokes it with a fixed executable and structured argument list using a process API with `shell=False`. It must not accept arbitrary command strings, shell fragments or user-selected executable paths.
7. Generated scripts (for example KLayout DRC scripts or OpenROAD Tcl) are created from validated typed inputs and fixed templates. No arbitrary user-supplied script is executed.
8. Provider credentials remain in the host's environment/secret manager. They are never accepted in UI request options or persisted in jobs, manifests or provenance.
9. Jobs have bounded runtime, output size, log size and cancellation behavior. Process termination is controlled by the adapter and host.
10. Provider output is an assertion. Artifact bytes are verified only when the adapter can supply them; a reported pass is not fabrication/foundry sign-off.
11. TACTO and Quenting bridges remain independent; no domain-specific model is imported by UEIF core.

## 5. Provider adapter responsibilities

Every provider adapter must:

- Declare stable adapter/tool identity, version, operations and supported media formats.
- Report availability/version diagnostics without running a design job.
- Validate operation, required native inputs, options and tool prerequisites before side effects.
- Bind the submitted job to the immutable UEIF request digest and input artifact digests.
- Submit/poll/cancel through the existing UEIF lifecycle, with cancellation represented as a request until confirmed.
- Normalize provider exit codes, states and errors into bounded UEIF results.
- Capture bounded logs and structured reports as artifacts.
- Avoid exposing raw environment variables, credentials, private paths or provider-internal IDs in public evidence.
- Verify output bytes and digests when available; mark unavailable outputs explicitly rather than implying verification.
- Be testable with deterministic fake executables/provider fixtures without requiring the real tool.

## 6. Delivery sequence

The four adapters will be implemented independently, with shared conformance tests and Studio wiring:

- **Q2.5.1 — integration boundary and initial provider matrix:** complete in [PR #310](https://github.com/purple-idiot/purpleidiot/pull/310).
- **Q2.5.2 — KiCad adapter:** planned. Start with explicit availability/version check, ERC/DRC and export workflows over KiCad-native artifacts.
- **Q2.5.3 — KLayout adapter:** planned. Add GDSII/OASIS inspection and validated scripted layout checks; do not infer a PDK/rule deck.
- **Q2.5.4 — ngspice adapter:** planned. Add batch simulation for explicit SPICE netlist/model inputs with bounded logs/results.
- **Q2.5.5 — OpenROAD adapter:** planned. Add digital physical-design flows with explicit platform files and validated generated flow scripts.
- **Q2.5.6 — shared Studio integration and multi-provider acceptance:** planned. Configure any subset of all four, present capabilities/availability, verify explicit selection, lifecycle, cancellation, output evidence, security and Python 3.9–3.13 CI.

Each provider milestone includes adapter implementation, optional dependency/executable boundary, fake-provider conformance tests, docs and CI. The shared Studio integration follows after the provider adapters establish stable capabilities.

## 7. Acceptance criteria

1. Default install and unrelated Studio/domain imports work without provider tools installed.
2. Each adapter registers only when trusted host code explicitly enables it.
3. All four adapters can be configured simultaneously; none is silently selected.
4. Each adapter declares only workflows and formats it actually supports.
5. Unsupported operations or missing native inputs fail before execution.
6. Provider execution uses fixed structured process arguments or documented local APIs; no shell interpolation or arbitrary scripts.
7. Provider jobs are bounded and can be polled/cancelled through UEIF.
8. Request and input digests are preserved through results and provenance.
9. Credentials, environment values, raw provider IDs and unsafe paths are not exposed in public API responses or evidence.
10. Provider artifacts are digest-checked when bytes are available; otherwise explicitly unavailable/unverified.
11. Fake-provider tests cover success, violations/failure, unavailable tool, timeout, cancellation, malformed output and artifact integrity without requiring the real tool.
12. Python 3.9–3.13 build/test and optional-extra CI pass.
13. Documentation clearly states tool prerequisites and what provider-reported success does not certify.

## 8. Out of scope

- Automatically discovering/installing tools or plugins.
- Arbitrary shell execution or user-supplied executable paths/scripts.
- Storing provider secrets in Studio settings, jobs, manifests or evidence.
- Claiming physical/foundry sign-off or certification.
- Replacing domain-owned TACTO/Quenting design models.
- Treating product descriptions or logical quantum netlists as complete physical layouts, circuit netlists, PDKs or platform files.
- Assuming one provider's formats, rules or capabilities apply to another provider.
