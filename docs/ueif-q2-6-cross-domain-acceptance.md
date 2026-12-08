# UEIF Q2.6 — Cross-Domain End-to-End Acceptance

**Status:** In progress — acceptance plan established 2026-12-08  
**Depends on:** Q2.5.1–Q2.5.8 merged UEIF workbench and provider integrations  
**Repository:** `purple-idiot/purpleidiot`

## Objective

Prove that the shared UEIF workbench can support representative TACTO and Quenting engineering scenarios without coupling their domain models, while distinguishing automated contract tests from actual specialist-tool execution. Produce reproducible evidence and an honest pass/fail/blocked report.

Q2.6 is an acceptance phase, not a new universal product model. TACTO remains authoritative for its product requirements and product revisions. Quenting remains authoritative for its own logical/physical design objects and revisions. UEIF transports typed requests, configured provider operations, jobs, artifacts, provenance and review evidence.

## Work packages

### Q2.6.1 — TACTO end-to-end scenario

1. Select a representative TACTO-owned product and immutable revision with explicit requirements. The current TACTO UEIF bridge snapshots Product JSON only; first establish a trusted host-owned native EDA artifact handoff and resolver, or mark the provider scenario Blocked.
2. Build the TACTO project manifest/request through the existing TACTO bridge; verify the source product is unchanged.
3. Establish a host-owned native EDA artifact handoff and resolver; the current TACTO product-definition JSON is not a substitute for a KiCad board/schematic, SPICE netlist, layout or physical-design input. Select only an adapter operation compatible with the supplied native artifact and trusted host configuration.
4. Execute through UEIF job orchestration and Studio approval policy where required.
5. Verify result/artifact digests, provider identity/version, source revision lineage, audit events and review package.
6. Record missing inputs and unsupported operations as blocked/unavailable; do not fabricate design constraints or provider outputs.

### Q2.6.2 — Quenting end-to-end scenario

1. Select a representative Quenting-owned immutable design revision. The current Quenting bridge exports a validated logical netlist only; identify or establish a trusted physical/native artifact handoff for any provider requiring SPICE, GDS/OASIS, Verilog or SDC, or mark that provider scenario Blocked.
2. Build the Quenting project manifest/request through the existing Quenting bridge.
3. Exercise only compatible configured operations. Logical netlist validation must remain explicitly scoped to logical connectivity; it is not physical verification.
4. Verify result/artifact digests, provider identity/version, revision lineage, audit events and review package.
5. Confirm the Quenting scenario does not import TACTO models or rely on TACTO state.

### Q2.6.3 — Four-provider live-tool smoke matrix

Run each provider only where its native input and configured environment are genuinely available:

| Provider | Required environment evidence | Minimum smoke evidence |
|---|---|---|
| KiCad | Actual KiCad 11 installation/version and native board/schematic fixture | IPC inspection and/or fixed CLI ERC/DRC report, exit/result semantics, output digest |
| KLayout | Actual KLayout version, compatible layout fixture, trusted DRC deck and compatible PDK where required | Layout inspection/conversion and configured DRC report with deck identity/digest |
| ngspice | Actual ngspice version and reviewed SPICE netlist/model inputs | Batch simulation raw/log outputs, exit status and output digests |
| OpenROAD | Actual OpenROAD version, approved platform manifest and all referenced technology/library files | Bounded physical-design run, DEF/Verilog/timing outputs, logs and input/platform digests |

For every run, retain tool version, host environment, exact approved operation/configuration, input artifact identities/digests, output artifact identities/digests, provider-native logs/reports, exit/result semantics, timestamps and known limitations. Redact credentials and sensitive environment values.

If a tool, PDK, model, technology file, trusted deck or licensed dependency is unavailable, mark that provider case **Blocked** and state the missing dependency. A fake runner, stub, mock, CI pass or synthetic artifact is not live-tool acceptance.

### Q2.6.4 — Cross-domain isolation and lifecycle regression

- Run TACTO and Quenting scenarios independently through their own bridges.
- Reject wrong-domain manifests, requests and artifact types at the relevant boundary.
- Verify workspace ownership, host-only provider configuration, approval identity, action-policy digest and authorization behavior.
- Exercise restart/recovery, concurrent updates, correction to a new immutable revision, audit append-only behavior and stale/tampered evidence detection.
- Verify provider failure, timeout, missing output and unavailable capability are visible and cannot be represented as successful acceptance.
- Ensure review packages retain unresolved findings and do not imply physical sign-off.

### Q2.6.5 — Acceptance report and exit review

Publish a matrix with one row per product scenario and provider smoke case. Each row must be **Pass**, **Fail** or **Blocked**, with linked reproducible evidence and limitations. Include test/CI evidence separately from real-tool evidence. Require human review of the exit report; no automated provider result can authorize fabrication or release.

## Global guardrails

- Do not invent requirements, electrical constraints, design rules, PDKs, SPICE models, timing constraints, technology files or tool outputs.
- Do not run arbitrary model-generated shell, Tcl or scripts. All provider dispatch remains through explicitly registered adapters and host-owned configuration.
- Do not pass credentials or unrestricted filesystem paths through client-controlled requests.
- Preserve immutable source revisions and artifact digests; corrections create new revisions.
- Never interpret provider success, clean DRC, or a timing report as foundry approval, physical correctness, fabrication readiness or certification.
- TACTO and Quenting remain independent products; no cross-domain imports or shared domain model.

## Current baseline

- Q2.5.8 merged as PR #322, merge commit `28558c55ba0b9d7e7b7db713ba7468caa1cec5df`.
- Post-merge validation workflow `48049025823`: 10/10 jobs passed (Python 3.9–3.13 build/test and MPS optional-extra jobs).
- Tracker deployment workflow `48049025930`: completed successfully.
- Existing provider adapter tests use fake runners for deterministic contract coverage. These do not satisfy the live-tool smoke matrix above.
- Existing TACTO and Quenting UEIF bridge tests verify their own domain manifest/request construction. TACTO currently snapshots Product JSON only; Quenting currently exports a validated logical netlist only. Neither fact alone supplies every native input required by the four specialist providers. Full end-to-end acceptance remains to be executed and evidenced.

## Exit criteria

Q2.6 closes only when both product scenarios have reproducible end-to-end evidence; all four provider cases have an explicit pass/fail/blocked disposition; lifecycle/security/isolation regressions pass; all evidence and limitations are linked; and a human-reviewed acceptance report is merged. A blocked live provider is not silently counted as passed.
