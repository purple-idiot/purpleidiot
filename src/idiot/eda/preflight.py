"""Read-only executable/version preflight for the four UEIF EDA providers.

This module only locates provider executables and asks each for its version.
It does not open design files, invoke a design operation, load a PDK, or qualify
an EDA result. Run it on the actual host that will execute the providers.
"""
from datetime import datetime, timezone
import json
import shutil
import subprocess


PREFLIGHT_SCHEMA_VERSION = "1.0"
_VERSION_PROBES = (
    {
        "provider": "kicad",
        "executable": "kicad-cli",
        "arguments": ("version",),
        "required_inputs": ("native KiCad schematic or board fixture",),
    },
    {
        "provider": "klayout",
        "executable": "klayout",
        "arguments": ("-v",),
        "required_inputs": (
            "native GDSII/OASIS layout fixture",
            "trusted PDK and compatible DRC deck for DRC",
        ),
    },
    {
        "provider": "ngspice",
        "executable": "ngspice",
        "arguments": ("--version",),
        "required_inputs": ("reviewed SPICE netlist and referenced models",),
    },
    {
        "provider": "openroad",
        "executable": "openroad",
        "arguments": ("-version",),
        "required_inputs": (
            "Verilog and SDC inputs",
            "compatible platform manifest, LEF, Liberty and technology files",
        ),
    },
)


def _probe(spec, which, run):
    executable = spec["executable"]
    command = [executable] + list(spec["arguments"])
    try:
        resolved = which(executable)
    except Exception:
        resolved = None
    if not resolved:
        return {
            "provider": spec["provider"],
            "status": "blocked",
            "blocker": "executable_not_found_on_path",
            "version": "",
            "version_probe": command,
            "live_smoke": "not_attempted",
            "required_inputs": list(spec["required_inputs"]),
        }

    try:
        completed = run(
            [resolved] + list(spec["arguments"]),
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return {
            "provider": spec["provider"],
            "status": "blocked",
            "blocker": "version_probe_timed_out",
            "version": "",
            "version_probe": command,
            "live_smoke": "not_attempted",
            "required_inputs": list(spec["required_inputs"]),
        }
    except OSError:
        return {
            "provider": spec["provider"],
            "status": "blocked",
            "blocker": "version_probe_execution_failed",
            "version": "",
            "version_probe": command,
            "live_smoke": "not_attempted",
            "required_inputs": list(spec["required_inputs"]),
        }

    output = " ".join(
        (completed.stdout or "").split() + (completed.stderr or "").split()
    )[:512]
    if completed.returncode != 0 or not output:
        return {
            "provider": spec["provider"],
            "status": "blocked",
            "blocker": "version_probe_returned_no_version",
            "version": output,
            "version_probe": command,
            "live_smoke": "not_attempted",
            "required_inputs": list(spec["required_inputs"]),
        }
    return {
        "provider": spec["provider"],
        "status": "available",
        "blocker": "",
        "version": output,
        "version_probe": command,
        "live_smoke": "not_attempted",
        "required_inputs": list(spec["required_inputs"]),
    }


def build_provider_preflight_report(which=None, run=None):
    """Return a deterministic-shape report using the actual host PATH by default."""
    which = shutil.which if which is None else which
    run = subprocess.run if run is None else run
    providers = [_probe(spec, which, run) for spec in _VERSION_PROBES]
    return {
        "schema_version": PREFLIGHT_SCHEMA_VERSION,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "mode": "version_preflight_only",
        "overall_status": "preflight_only",
        "qualification": "not_qualified",
        "design_operations_attempted": False,
        "providers": providers,
        "limitations": [
            "Executable presence and version output do not prove a provider can process a design.",
            "No native design inputs, PDKs, models, technology files or rule decks were opened.",
            "No DRC, LVS, simulation, layout export, placement, routing or timing operation was attempted.",
            "Missing tools and inputs must remain Blocked; fake runners and CI tests are not live-tool smoke evidence.",
        ],
    }


def main():
    print(json.dumps(build_provider_preflight_report(), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
