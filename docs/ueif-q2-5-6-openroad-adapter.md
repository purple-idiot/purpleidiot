# UEIF Q2.5.6 — OpenROAD Controlled Flow Adapter

Status: Merged in PR #318 as commit `f02051c1328608676c51f77ffbe01befb5bb9a99`; all 10 CI jobs passed. Real OpenROAD/platform smoke acceptance remains pending. This milestone follows Q2.5.5 and delivers the fourth approved EDA provider.

## Scope

Add an explicitly configured OpenROAD adapter behind the existing UEIF adapter contract. The first release is limited to digital ASIC physical-design flows using a host-approved platform and fixed generated Tcl flow. It must not accept arbitrary request-supplied Tcl, scripts, executable paths, shell fragments, environment variables, platform roots or raw command arguments.

Initial intended capabilities:

- `physical_design.run` — run a bounded, host-configured digital physical-design flow.
- `physical_design.inspect` — report validated input/platform availability and tool version without launching a design flow, if the installed OpenROAD interface supports a safe version probe.

The run operation requires native synthesized Verilog, SDC constraints, and host-configured platform collateral (Liberty, LEF and technology/platform configuration). DEF may be accepted only through a separately validated, explicitly declared resume mode. No universal platform or PDK is bundled.

## Integration boundary

- The OpenROAD executable, platform root, platform manifest, artifact resolver, output root and environment are trusted host configuration.
- The adapter generates Tcl only from fixed templates and validated host-resolved paths.
- Request options are a small allowlisted schema; they cannot contain Tcl, paths, executable names, environment values or arbitrary flags.
- Invocation uses a fixed argv list with `shell=False`, isolated working directory, timeout and bounded output.
- Inputs are regular files; symlinks and paths escaping their approved roots are rejected. The adapter stages digest-checked copies in a unique per-run workspace before invoking OpenROAD.
- Outputs are checked for symlinks/workspace escape, bounded by file count and aggregate bytes, and registered as SHA-256-bound UEIF artifacts. DEF, routed Verilog and timing report output are captured separately.
- Tool-reported completion and reports are provider evidence for the exact input revision, not sign-off, foundry approval or proof of fabrication readiness.
- The adapter remains optional; no OpenROAD executable or platform is installed by the core package.

## Platform requirements

A host platform manifest must identify the exact OpenROAD-compatible platform release and enumerate the approved Liberty, LEF and technology collateral using paths confined beneath the configured platform root. Missing or ambiguous files fail closed. The adapter must not infer a PDK from a design name or silently substitute platform files.

The initial implementation must document the exact OpenROAD version and Tcl command surface exercised by tests. Version-dependent flow features must be capability-gated rather than assumed.

## Validation and testing

Fake-runner tests must cover fixed argv and generated Tcl, valid input/platform resolution, option allowlisting, symlink/path traversal rejection, missing platform collateral, timeout, non-zero execution, missing expected reports, output limits, artifact integrity and untrusted output handling.

Hosted CI tests use fake runners only. A real OpenROAD binary plus a compatible, redistributable sample platform/design must be used for a separately reported smoke test before production readiness is claimed.

## Non-goals

- Analog/mixed-signal simulation (ngspice owns that provider workflow).
- Schematic/PCB authoring (KiCad owns that provider workflow).
- GDSII/OASIS inspection and geometry/DRC (KLayout owns that provider workflow).
- PDK creation, technology qualification, foundry sign-off or fabrication authorization.
- Arbitrary Tcl or AI-generated executable scripts.
- Automatically downloading, installing or selecting an OpenROAD platform.

## Acceptance gate

1. Explicit host configuration and truthful capability declaration.
2. Typed, native input validation and digest-bound requests.
3. Fixed-template Tcl generation; no request-supplied executable content.
4. Bounded process execution and output capture.
5. Path, symlink, file-count and aggregate-size protections.
6. Normalized UEIF result and verifiable report/artifact registration.
7. Focused fake-runner security and lifecycle tests.
8. Python 3.9–3.13 CI passes.
9. Real-tool smoke-test status is reported separately from fake-provider CI.
