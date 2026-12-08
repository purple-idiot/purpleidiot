# UEIF Q2.6.3 — Four-Provider Host Preflight

**Status:** Read-only version preflight utility implemented in branch `ueif/q2-6-3-provider-preflight`; CI verification pending.

## Purpose

The live-tool acceptance matrix must run on the actual host that owns the EDA executables, design inputs, PDKs, models and rule decks. GitHub's generic Python CI runner is not a substitute for that host.

`python -m idiot.eda.preflight` probes the executable and version for four providers using fixed commands:

| Provider | Executable | Version probe |
|---|---|---|
| KiCad | `kicad-cli` | `version` |
| KLayout | `klayout` | `-v` |
| ngspice | `ngspice` | `--version` |
| OpenROAD | `openroad` | `-version` |

The probe uses PATH resolution and argument arrays with a 10-second timeout. It does not invoke a shell, accept user-supplied executable paths, open design files, run a provider operation, or read credentials.

## Report semantics

Each provider is reported as:
- **available** — executable found and version command returned non-empty output with exit code zero;
- **blocked** — executable missing or version probe failed/timed out.

Every record also includes the fixed version command, required native inputs and `live_smoke: not_attempted`. The overall report is always `preflight_only`, and qualification remains `not_qualified`.

A tool being available is not a smoke-test pass. The report deliberately does not mark a provider as qualified.

## Required next evidence

| Provider | Native inputs/dependencies still required |
|---|---|
| KiCad | Actual KiCad schematic or board fixture; configured operation and provider-native report |
| KLayout | GDSII/OASIS fixture; compatible PDK and trusted DRC deck for DRC |
| ngspice | Reviewed SPICE netlist and referenced models |
| OpenROAD | Verilog and SDC; compatible platform manifest, LEF, Liberty and technology files |

For an actual run, record the exact tool version, operation/configuration, immutable input identities and SHA-256 digests, output digests, native logs/reports, exit status and limitations. Missing tools, fixtures or licensed dependencies are **Blocked**. Do not substitute mocks, fake runners or generated placeholders and call them live-tool evidence.

## Running on the target host

From the repository environment where the EDA tools are installed:

```bash
python -m idiot.eda.preflight
```

The JSON output can be retained with the acceptance evidence. It is a host preflight snapshot, not a substitute for the separate live smoke reports.

## CI scope

Unit tests inject fake PATH and version-command responses to verify the fixed probe matrix, timeout handling and blocked semantics. Standard CI validates the Python utility only. It does not claim that any EDA executable is installed on the user's workstation or that any design operation has run.
