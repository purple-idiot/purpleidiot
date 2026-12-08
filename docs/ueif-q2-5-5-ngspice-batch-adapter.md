# UEIF Q2.5.5 — ngspice Batch Adapter

Status: Initial implementation in progress. Tests use a fake ngspice runner; a real simulator smoke test with representative circuit decks remains required.

## Scope

The adapter invokes a host-configured ngspice executable in batch mode and registers the raw simulation output and log as UEIF artifacts.

- simulation.run — execute one native SPICE netlist and collect a rawfile plus log.

The first version does not add a Python ngspice binding or install the simulator as a package dependency.

## Security boundary

The first adapter deliberately rejects:
- .control/.endc blocks, which contain ngspice interpreter commands and can invoke arbitrary simulator-side commands
- .include/.inc/.lib directives, which can load external files outside the selected artifact
- .exec/.shell/.source and direct source/shell command lines

Models must be defined inline in the netlist in this first version. A future controlled model-library mechanism can add explicit host-approved library roots and recursive dependency validation.

The executable, artifact resolver and output root are trusted host configuration. Requests cannot provide command-line arguments, executables, environment settings, scripts or output paths. The process uses a fixed argument vector, shell=False, batch mode, no user .spiceinit loading, a timeout, netlist size/line limits and bounded output artifacts.

This first adapter is synchronous and does not claim cancellation. It requires a native UTF-8 SPICE netlist with a final .end card. A successful provider result means ngspice completed and produced raw data/log artifacts; it is not engineering sign-off or independent validation of circuit correctness.

## Tests and limitations

Fake-runner tests cover fixed argv, raw/log artifact registration, integrity reads, rejected control blocks and includes, missing .end, symlink inputs and timeout handling.

No real ngspice binary is run in hosted CI. Validate supported device models, convergence behavior, rawfile formats and representative .op/.dc/.ac/.tran decks on the host's installed ngspice version before production use.

## References

- ngspice manual — batch mode and rawfile output: https://nmg.gitlab.io/ngspice-manual/analysesandoutputcontrol_batchmode.html
- ngspice manual — command-line options: https://ngspice.sourceforge.io/docs/ngspice-45-manual.pdf
- ngspice manual — batch start options: https://nmg.gitlab.io/ngspice-manual/startingngspice/startingoptions/batchmode.html
- ngspice manual — control mode and control blocks: https://nmg.gitlab.io/ngspice-manual/startingngspice/startingoptions/controlmode_interactivemodewithcontrolfileorcontrolsection.html
