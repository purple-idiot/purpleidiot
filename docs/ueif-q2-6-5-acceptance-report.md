# UEIF Q2.6.5 — Cross-Domain Acceptance Report (Baseline)

**Report date:** 2026-12-08  
**Overall Q2.6 status:** IN PROGRESS — SOFTWARE REGRESSION PASS; LIVE-TOOL ACCEPTANCE BLOCKED  
**Review status:** Human exit review pending

## Executive outcome

The shared UEIF workbench now has a trusted content-addressed native-artifact handoff, independent TACTO and Quenting bridge boundaries, a four-provider executable/version preflight utility, and regression coverage for project isolation, restart and correction lifecycle. The merged software changes passed their GitHub CI matrices.

That is not yet end-to-end EDA qualification. The current repository evidence does not include a target-host preflight output, actual TACTO-owned native CAD bytes, a real Quenting GDSII/OASIS writer output, or reproducible live-tool runs for KiCad, KLayout, ngspice and OpenROAD. These items remain Blocked/Not Run, not Pass.

## Acceptance matrix

| Milestone | Software/contract evidence | Live/native evidence | Current disposition |
|---|---|---|---|
| Q2.6.1 — trusted artifact handoff and TACTO boundary | Host-only artifact ingestion, SHA-256 content addressing, safe resolver and project artifact selection. TACTO product-to-UEIF boundary exercised with synthetic fixture bytes. PR #324 and #325 merged. PR #373 adds the revision-bound host-native-byte bridge and provenance registration; exact-head CI passed 10/10. | No authoritative TACTO CAD/native file source connected to the new host bridge; no real compatible adapter run evidenced. | **Software PASS; live path BLOCKED** |
| Q2.6.2 — Quenting geometry export handoff | Typed request/report, design identity and digest checks; trusted reader boundary tested with fake writer and synthetic bytes. PR #326 merged. | No real product-owned Quenting layout output, no OASIS writer, and no compatible target PDK/KLayout smoke evidence. The built-in GDSII writer is software-tested only. | **Bridge contract PASS; live path BLOCKED** |
| Q2.6.3 — four-provider preflight | Fixed, bounded, read-only version probes for KiCad, KLayout, ngspice and OpenROAD. Utility tests and CI pass; PR #327 merged. | No target-host preflight JSON supplied. Installed versions and dependencies are unknown. No design operation was attempted. | **Utility PASS; host preflight NOT RUN** |
| Q2.6.4 — isolation and lifecycle regression | Separate TACTO/Quenting projects; project-scoped artifact IDs; wrong-domain manifest rejection; artifact tamper rejection before adapter invocation; existing approval, restart, correction lineage, evidence and append-only audit tests. PR #328 merged; CI 10/10. | Tests use fake adapters and synthetic bytes; no physical/native provider qualification. | **Software regression PASS; live qualification remains BLOCKED** |
| Q2.6.5 — report and exit review | This baseline report records known evidence and gaps. | Human review and evidence closure not yet performed. | **IN PROGRESS** |

## Merged implementation evidence

| PR | Scope | Merge commit |
|---|---|---|
| [#324](https://github.com/purple-idiot/purpleidiot/pull/324) | Trusted native artifact handoff | `dbd66855fdd04780167f4e3180b3ba9909ce58df` |
| [#325](https://github.com/purple-idiot/purpleidiot/pull/325) | TACTO bridge boundary regression | `1a45f27cb90e2dca072a15d0f68a7945745eb513` |
| [#326](https://github.com/purple-idiot/purpleidiot/pull/326) | Quenting geometry export bridge | `f2b6f15ac2039b868fd3a04e67164a6b467be0ca` |
| [#327](https://github.com/purple-idiot/purpleidiot/pull/327) | Four-provider host preflight utility | `a171e4497d3a58f4ce26ca60c6d39e6d6c46bc0b` |
| [#328](https://github.com/purple-idiot/purpleidiot/pull/328) | Cross-domain isolation/lifecycle regression | `0db56d472efd601efe11d45d7b39a34f0307d832` |

The Q2.6.4 pre-merge workflow passed all 10 jobs across Python 3.9–3.13 and the MPS optional-extra matrix. The post-merge workflow also completed successfully. CI validates repository software behavior only; it does not validate local EDA executables or design files.

## Provider status

| Provider | Preflight command | Host result | Live smoke status |
|---|---|---|---|
| KiCad | `kicad-cli version` | Not supplied | Not run |
| KLayout | `klayout -v` | Not supplied | Not run; compatible PDK and DRC deck also required |
| ngspice | `ngspice --version` | Not supplied | Not run; reviewed netlist and referenced models required |
| OpenROAD | `openroad -version` | Not supplied | Not run; Verilog, SDC and compatible platform/technology files required |

Run the read-only preflight on the actual EDA host:

```bash
python -m idiot.eda.preflight
```

Retain its JSON output with the environment details. A tool marked available by the preflight is only installed and responsive to a version probe; it is not qualified.

## Evidence still required to close Q2.6

1. **TACTO:** identify the authoritative TACTO-owned native CAD artifact store and provide a host integration that supplies exact immutable bytes to UEIF. Record source revision, media type, SHA-256 and byte count. Then run an applicable configured provider operation and retain native output/report/log digests.
2. **Quenting:** configure a real GDSII/OASIS writer and trusted output reader. Record writer/tool version, validation report, design revision, PDK identity, artifact digest and output bytes. Run compatible KLayout checks with the actual PDK/rule deck where available.
3. **Providers:** capture the target-host preflight and execute only applicable operations with real, reviewed inputs. For each run record executable/tool versions, adapter version, exact operation/configuration, input digests, output/report/log digests, exit state and limitations.
4. **Evidence review:** independently verify that the captured output bytes match the reported digests, that each report refers to the exact submitted design revision, and that no blocked dependency is presented as a pass.
5. **Human exit review:** accept or reject each scenario/provider row and approve the final Q2.6 exit decision.

## Non-claims

This report does not claim that any provider is installed on the target workstation; that TACTO native CAD files or Quenting mask-layout files have been produced; that DRC/LVS, simulation, placement, routing or timing has passed; or that any design is foundry-approved, fabrication-ready, certified or safe to manufacture. A software CI pass, adapter contract pass or provider-reported success cannot replace independent engineering review and required foundry sign-off.

## Exit decision

**Q2.6 is not closed.** Software infrastructure and regression milestones are complete through Q2.6.4. The remaining critical path is target-host environment evidence, actual product-owned native artifacts, applicable real-provider smoke runs and human acceptance review. Until those are supplied and reviewed, live-tool acceptance remains Blocked/Not Run.


## 2026-12-09 implementation update

Q2.6.1 host bridge PR #373 was merged as `2462ae7e0e23251aab58b658721005fe15298888`; exact-head CI run `48280711763` passed all 10 jobs. The helper now verifies the exact TACTO product revision and UEIF project identity, attaches host-supplied bytes, and registers source tool/format provenance. This closes the missing software bridge only. It does not connect TACTO's authoritative CAD store or provide a real native artifact/live-tool run. Q2.6.1 remains externally blocked until those inputs and run evidence are supplied.


Q2.6.2 implementation update: PR #374 merged as `8cfc400d262f9cb524f4d0d740dd24adf0b47db2`; exact-head CI run `48281010343` passed all 10 jobs. The built-in writer emits GDSII for the current Quenting parametric geometry subset and uses the exact declared PDK layer map. This does not provide OASIS, a production PDK, numerical DRC/LVS, or real KLayout qualification. Q2.6.2 remains externally pending until actual product design, trusted PDK and target-tool evidence are reviewed.


## Whole-project build and test baseline (2026-12-09)

The post-merge main-branch workflow for Quenting GDSII writer merge `8cfc400d262f9cb524f4d0d740dd24adf0b47db2` completed successfully: run `48281267557`, 10/10 jobs passed. The five `build-and-test` jobs for Python 3.9–3.13 each built and audited the wheel and source distribution, installed the wheel, compiled the package, checked Studio JavaScript syntax, ran unit tests, smoke-tested public imports, and validated clean wheel/source-distribution installations and packaged optional extras. The five MPS optional-extra jobs also passed. The workflow retained the audited distribution artifact `purple-idiot-distributions` (artifact `16272680578`). This establishes the current repository's software build/test baseline; it does not satisfy Q2.6 live EDA provider acceptance.
