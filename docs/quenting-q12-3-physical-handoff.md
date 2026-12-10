# Q12.3 — Layout and Physical Verification Handoff

## Purpose

Q12.3 connects the approved Q12.1 reference baseline and exact Q12.2 compiled workflow to a deterministic, provider-neutral layout handoff. It reuses Quenting's logical-to-layout binding and generic geometry checks; it does not create a foundry-ready mask database.

## API

build_reference_physical_handoff(baseline, workflow, bindings) returns a ReferencePhysicalHandoffResult.

The caller supplies a passing ReferenceDesignBaseline, a ReferenceDesignWorkflowResult whose design ID, revision and baseline digest exactly match, and an explicit NetlistLayoutBinding for every logical netlist component. No placement is inferred.

## Handoff contents

- Exact design/revision, Q12.1 baseline, Q12.2 workflow and logical-netlist digests.
- Explicit logical-component-to-layout-object mapping report.
- Existing generic layout bounds/spacing validation.
- Canonical JSON layout description and SVG preview, each with SHA-256 digest and media type.
- Ordered stage/evidence records and a machine-readable tool/dependency checklist.
- A deterministic overall handoff digest.

The JSON/SVG artifacts produced by Q12.3 are technology-neutral planning outputs. They are not GDSII/OASIS and do not encode a foundry process. A separate Q7.6 GDSII writer exists for the older limited qubit/coupler geometry model, but it is not invoked or included in this Q12.3 handoff result.

## Stage semantics

1. Baseline validation — passed when the Q12.1 software contract passes.
2. Compiled workflow link — passed when exact design/revision/baseline identity and compiled IR digests are present.
3. Logical-to-layout binding — passed only when every logical component has one explicit, unique geometry binding.
4. Generic layout geometry — bounds and circular-footprint spacing checks only.
5. PDK layer mapping — blocked while the PDK is unselected.
6. Design-rule evaluation — blocked while no PDK-bound rule deck is selected; rule metadata validation does not execute geometry DRC.
7. Native export — not executed by the Q12.3 handoff workflow. A separate built-in GDSII writer now exists for the limited Q7.6 qubit/coupler geometry subset; Q13 will integrate and expand it. OASIS remains unsupported by that writer.
8. Physical DRC and 9. physical LVS — blocked because no external engine is selected or run.
10. Foundry sign-off — blocked because no foundry/sign-off authority is selected.

## Acceptance

- Public API import works without optional dependencies.
- Reject mismatched baseline/workflow identity or digest, invalid workflow digests and incomplete/duplicate logical-to-layout bindings.
- Generic geometry check and placement report must pass before a handoff is returned.
- JSON/SVG outputs and the full handoff digest are deterministic and independently digest-bound.
- All unavailable PDK, rule-deck, GDSII/OASIS, DRC, LVS and foundry steps remain visibly blocked.
- Focused tests and the full Python 3.9–3.13 core/MPS CI matrix pass.

## Non-claims

A successful handoff means only that Quenting created a reproducible technology-neutral layout package from explicit software inputs. It does not prove physical design-rule compliance, electrical connectivity, mask correctness, GDSII/OASIS generation, DRC/LVS execution, foundry acceptance, fabrication readiness or production qualification.
