# UEIF Q2.5.4 — KLayout Batch Adapter

Status: Initial implementation in progress. Tests use a fake KLayout runner; real KLayout binary and technology-deck smoke tests remain required.

## Scope

The KLayout integration runs the host-configured KLayout executable in non-interactive batch mode. It does not import or bundle KLayout's standalone Python module.

Implemented operations:

- layout.inspect — read-only GDSII/OASIS inventory through a generated, fixed Python script executed by KLayout.
- layout.convert — convert between GDSII and OASIS using KLayout's database API.
- layout.drc — run one host-configured DRC deck against a native layout and collect its report database.

The DRC operation is advertised only when the host configures a trusted deck path. The deck is not supplied by the request. It must use the documented host variables input and report, exposed to the DRC script as $input and $report.

## Dependency and licensing boundary

The standalone PyPI klayout Python package is GPL-3.0-or-later. To avoid adding that package as a dependency or linking it into Purple Idiot, this adapter invokes the separately installed KLayout executable and uses its own embedded scripting runtime. The core package remains dependency-free for KLayout.

This is an integration boundary, not a legal opinion about distribution or licensing obligations. Review KLayout's license and the deployment model before distributing KLayout itself or combining it with proprietary products.

## Trust and execution

- Executable, DRC deck, artifact resolver and output root are trusted host configuration.
- No request-supplied scripts, executable paths, shell fragments or arbitrary flags.
- Commands use a fixed argv list and shell=False.
- Only one native GDSII/OASIS input artifact is accepted.
- Input symlinks are rejected.
- Generated inspection/conversion scripts contain only JSON-escaped host-resolved paths and fixed code.
- DRC runs only a host-configured deck, with fixed input/report variables.
- Output files are kept under the configured workspace, checked for symlinks and workspace escape, size-bounded and SHA-256 registered.
- The initial adapter is synchronous and does not claim cancellation.
- A DRC report with findings is a completed analysis, not a manufacturing sign-off.

## Validation

Fake-runner tests cover inspection, conversion, fixed batch arguments, host-configured DRC, non-zero DRC exit codes with reports, unsupported DRC without a deck, native input validation, symlink rejection and timeout handling.

Real KLayout binary tests, representative GDSII/OASIS samples, and foundry/PDK-specific DRC deck acceptance remain outstanding.

## References

- KLayout Python module overview: https://www.klayout.org/klayout-pypi/
- KLayout standalone DRC engine and batch mode: https://www.klayout.org/downloads/master/doc-qt5/manual/drc_basic.html
- KLayout command-line arguments: https://www.klayout.de/command_args.html
- KLayout standalone Python package metadata and license: https://pypi.org/project/klayout/
