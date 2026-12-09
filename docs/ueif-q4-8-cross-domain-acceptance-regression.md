# UEIF Q4.8 — Cross-Domain Acceptance Regression

## Purpose

Q4.8 verifies that the independently owned TACTO and Quenting project models can each enter the shared UEIF contracts and complete the Q4 verification/evidence/review lifecycle without cross-importing domain models or losing project, design or revision identity.

The regression is deliberately split into two independent representative scenarios:

- **TACTO:** a product-definition record with a revisioned native-board artifact reference, bridged through `idiot.tacto.ueif`.
- **Quenting:** a validated logical netlist with revisioned native-netlist artifact references, bridged through `idiot.quenting.ueif`.

The test suite is `tests/test_eda_cross_domain_acceptance.py`.

## Acceptance path exercised in each domain

1. Build the project manifest through the product-owned bridge and derive the exact UEIF revision identity from the manifest.
2. Preserve a stable domain-owned project/design identity across a baseline and a distinct candidate revision.
3. Validate the baseline and candidate named artifact references against the same pinned provider, adapter, operation and tool-version contract in a Q4.1 verification plan. This checks the declared UEIF media-type binding only; it does not assert that a real provider can parse or execute the synthetic fixture.
4. Build a revision-bound Q4.2 workflow DAG and drive its host-facing scheduler with a synthetic host-reported result. No provider executable is launched.
5. Normalize baseline and candidate findings/measurements as Q4.3 result sets bound to their exact execution and revision.
6. Compare the two revisions with Q4.4; the fixture asserts a changed finding and a same-unit measurement delta.
7. Create a Q4.5 triage case tied to the baseline finding, execution, result set and revision so the original issue remains traceable alongside the candidate comparison.
8. Verify the candidate report bytes and build a Q4.6 evidence bundle binding the plan, workflow, result set, revision, artifact and provider/adapter/tool identity.
9. Create a Q4.7 review gate for that exact bundle and record a human-review fixture through the existing Q3.6 ledger. The test asserts that the declared approval resolves for the exact revision and bundle digest.

## Cross-domain isolation assertions

The regression confirms:

- TACTO records remain in `tacto.product`; Quenting records remain in `quenting.quantum`.
- Each domain retains its own project/design identity and baseline-to-candidate revision lineage.
- Each domain completes the shared contract path independently.
- A TACTO baseline cannot be compared with a Quenting candidate result set.
- The test does not import TACTO models into Quenting or Quenting models into TACTO.

## CI and interpretation

The exact PR-head CI matrix must pass on Python 3.9–3.13 and the MPS optional-extra tests on Python 3.9–3.13. The new regression is software-contract acceptance using synthetic artifact bytes and host-reported result fixtures. The scheduler is advanced with a synthetic host result; no adapter dispatch, provider process, input conversion or native-file parsing is performed.

**This is not live-tool acceptance.** It does not invoke KiCad, KLayout, ngspice or OpenROAD; does not qualify a Quenting geometry writer or PDK; and does not prove electrical, physical, quantum-device or fabrication correctness. Q2.6 remains the separate record for native-artifact handoff and real host/tool smoke evidence. Those blockers are not closed by Q4.8.

Human approval in the fixture verifies composition with the Q3.6/Q4.7 review contracts; it is not a real project release decision, foundry approval or certification.

## Exit result

Q4.8 is complete when both domain scenarios pass the full shared-contract path, cross-domain comparison is rejected, exact-head CI is green, and the roadmap/tracker record the evidence and limitations.
