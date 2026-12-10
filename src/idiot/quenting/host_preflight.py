"""Local host readiness preflight for Quenting's optional EDA/QPU integrations.

This command only inspects the current Python environment and executable PATH.
It does not contact cloud services, read credential contents, install packages,
or submit jobs.
"""
import argparse
import importlib.metadata
import json
import shutil
import subprocess
import sys


_PACKAGE_NAMES = {
    "qpdk": "qpdk",
    "gdsfactory": "gdsfactory",
    "braket_sdk": "amazon-braket-sdk",
    "qiskit": "qiskit",
    "klayout_python": "klayout",
}
_EXECUTABLES = {
    "klayout": ("klayout", ["-v"]),
    "ngspice": ("ngspice", ["--version"]),
    "openroad": ("openroad", ["-version"]),
    "kicad_cli": ("kicad-cli", ["version"]),
    "gmsh": ("gmsh", ["--version"]),
}


def _package_version(distribution):
    try:
        return importlib.metadata.version(distribution)
    except importlib.metadata.PackageNotFoundError:
        return None


def _probe_executable(name, executable, arguments):
    path = shutil.which(executable)
    if path is None:
        return {"available": False, "path": None, "version": None, "error": None}
    try:
        result = subprocess.run(
            [path] + list(arguments), capture_output=True, text=True,
            timeout=10, check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {
            "available": True, "path": path, "version": None,
            "error": str(exc),
        }
    output = (result.stdout or result.stderr or "").strip()
    return {
        "available": result.returncode == 0,
        "path": path,
        "version": output.splitlines()[0] if output else None,
        "error": None if result.returncode == 0 else "version probe exited {}".format(result.returncode),
    }


def run_host_preflight():
    """Return local toolchain readiness without contacting external services."""
    python_version = "{}.{}.{}".format(*sys.version_info[:3])
    packages = {
        key: {"distribution": distribution, "version": _package_version(distribution)}
        for key, distribution in _PACKAGE_NAMES.items()
    }
    executables = {
        key: _probe_executable(key, executable, arguments)
        for key, (executable, arguments) in _EXECUTABLES.items()
    }
    python_major_minor = sys.version_info[:2]
    base_python_compatible = (3, 9) <= python_major_minor < (3, 14)
    qpdk_python_compatible = (3, 12) <= python_major_minor < (3, 14)
    return {
        "schema_version": "1.0",
        "python": {
            "version": python_version,
            "base_package_compatible": base_python_compatible,
            "qpdk_extra_compatible": qpdk_python_compatible,
        },
        "packages": packages,
        "executables": executables,
        "readiness": {
            "base_python": base_python_compatible,
            "qpdk_optional_stack": qpdk_python_compatible
            and packages["qpdk"]["version"] is not None
            and packages["gdsfactory"]["version"] is not None,
            "klayout_cli": executables["klayout"]["available"],
            "aws_braket_sdk": packages["braket_sdk"]["version"] is not None,
            "qiskit": packages["qiskit"]["version"] is not None,
        },
        "scope": "local_read_only_preflight_no_credentials_or_cloud_access_checked",
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description="Check local Quenting EDA/QPU toolchain readiness.")
    parser.add_argument("--json", action="store_true", help="emit machine-readable JSON (default)")
    parser.parse_args(argv)
    print(json.dumps(run_host_preflight(), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


__all__ = ["run_host_preflight", "main"]
