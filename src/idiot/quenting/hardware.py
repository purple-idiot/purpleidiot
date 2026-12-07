"""Provider-neutral quantum hardware and foundry adapter contracts.

The contracts describe software boundaries only; they do not connect to a
provider or claim that a physical backend has been qualified.
"""
import zipfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Protocol


HARDWARE_CAPABILITIES_SCHEMA_VERSION = "1.0"


@dataclass(frozen=True)
class HardwareBackendCapabilities:
    """Explicit, provider-neutral capabilities declared by a hardware adapter."""

    backend_id: str
    provider: str
    display_name: str
    program_formats: tuple = ("openqasm",)
    supported_platforms: tuple = ()
    max_shots: int = None
    schema_version: str = HARDWARE_CAPABILITIES_SCHEMA_VERSION

    def __post_init__(self):
        if self.schema_version != HARDWARE_CAPABILITIES_SCHEMA_VERSION:
            raise ValueError("unsupported hardware capabilities schema version")
        for name in ("backend_id", "provider", "display_name"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError("{} must be a non-empty string".format(name))
        for name in ("program_formats", "supported_platforms"):
            values = getattr(self, name)
            if not isinstance(values, tuple):
                raise TypeError("{} must be a tuple".format(name))
            if any(not isinstance(item, str) or not item.strip() for item in values):
                raise ValueError("{} must contain non-empty strings".format(name))
            if len(set(values)) != len(values):
                raise ValueError("{} must not contain duplicates".format(name))
        if not self.program_formats:
            raise ValueError("program_formats must declare at least one format")
        if isinstance(self.max_shots, bool) or (
            self.max_shots is not None and
            (not isinstance(self.max_shots, int) or self.max_shots < 1)
        ):
            raise ValueError("max_shots must be a positive integer or None")

    def as_dict(self):
        return {
            "schema_version": self.schema_version,
            "backend_id": self.backend_id,
            "provider": self.provider,
            "display_name": self.display_name,
            "program_formats": list(self.program_formats),
            "supported_platforms": list(self.supported_platforms),
            "max_shots": self.max_shots,
        }


@dataclass(frozen=True)
class HardwareExecutionResult:
    job_id: str
    backend_name: str
    shots: int
    counts: dict
    timestamp_utc: str
    calibration_id: str = ""

    def __post_init__(self):
        for name in ("job_id", "backend_name", "timestamp_utc"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError("{} must be a non-empty string".format(name))
        if isinstance(self.shots, bool) or not isinstance(self.shots, int) or self.shots < 1:
            raise ValueError("shots must be a positive integer")
        if not isinstance(self.counts, dict) or not self.counts:
            raise ValueError("counts must be a non-empty mapping")
        if any(not isinstance(key, str) or not key or
               isinstance(value, bool) or not isinstance(value, int) or value < 0
               for key, value in self.counts.items()):
            raise ValueError("counts must map bitstrings to non-negative integer counts")
        if sum(self.counts.values()) != self.shots:
            raise ValueError("measurement counts must sum to shots")
        try:
            timestamp = datetime.fromisoformat(self.timestamp_utc.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError("timestamp_utc must be ISO 8601") from exc
        if timestamp.tzinfo is None:
            raise ValueError("timestamp_utc must include a timezone")


class QuantumHardwareBackend(Protocol):
    """Adapter contract for an explicitly configured QPU or cloud provider.

    Implementations expose declared capabilities and a synchronous run method.
    Provider SDKs, credentials, transport and job lifecycle remain adapter-owned.
    """
    def get_capabilities(self) -> HardwareBackendCapabilities:
        ...

    def run(self, qasm: str, shots: int, options: dict) -> HardwareExecutionResult:
        ...


class HardwareRunner:
    def __init__(self, backend=None):
        self.backend = backend

    def get_capabilities(self):
        """Return declared capabilities, or None for a legacy adapter."""
        if self.backend is None:
            return None
        getter = getattr(self.backend, "get_capabilities", None)
        if getter is None:
            return None
        if not callable(getter):
            raise TypeError("backend get_capabilities must be callable")
        capabilities = getter()
        if not isinstance(capabilities, HardwareBackendCapabilities):
            raise TypeError("backend capabilities must be HardwareBackendCapabilities")
        return capabilities

    def run(self, circuit, shots=1024, options=None, target_platform=None):
        from .circuit import Circuit
        if not isinstance(circuit, Circuit):
            raise TypeError("circuit must be a Circuit")
        if isinstance(shots, bool) or not isinstance(shots, int) or shots < 1:
            raise ValueError("shots must be a positive integer")
        if target_platform is not None and (
            not isinstance(target_platform, str) or not target_platform.strip()
        ):
            raise ValueError("target_platform must be a non-empty string when supplied")
        if self.backend is None:
            raise RuntimeError("no quantum hardware backend is configured; no hardware job was submitted")
        capabilities = self.get_capabilities()
        if capabilities is not None:
            if "openqasm" not in capabilities.program_formats:
                raise ValueError("hardware backend does not declare openqasm support")
            if capabilities.supported_platforms:
                if target_platform is None:
                    raise ValueError(
                        "target_platform is required when the backend declares supported_platforms"
                    )
                if target_platform not in capabilities.supported_platforms:
                    raise ValueError(
                        "target_platform is not supported by the configured hardware backend"
                    )
            if capabilities.max_shots is not None and shots > capabilities.max_shots:
                raise ValueError("requested shots exceed the backend's declared max_shots")
        result = self.backend.run(circuit.to_qasm(), shots, dict(options or {}))
        if not isinstance(result, HardwareExecutionResult):
            raise TypeError("hardware backend must return HardwareExecutionResult")
        if result.shots != shots:
            raise ValueError("hardware backend returned a different shot count than requested")
        if any(len(bitstring) != circuit.qubits or set(bitstring) - {"0", "1"}
               for bitstring in result.counts):
            raise ValueError("hardware result bitstrings do not match circuit width or binary format")
        return result


@dataclass(frozen=True)
class FoundrySubmission:
    submission_id: str
    foundry: str
    status: str
    timestamp_utc: str
    package_name: str

    def __post_init__(self):
        for name in ("submission_id", "foundry", "status", "timestamp_utc", "package_name"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError("{} must be a non-empty string".format(name))
        try:
            timestamp = datetime.fromisoformat(self.timestamp_utc.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError("timestamp_utc must be ISO 8601") from exc
        if timestamp.tzinfo is None:
            raise ValueError("timestamp_utc must include a timezone")


class FoundryBackend(Protocol):
    """Adapter contract for a foundry portal or approved handoff service."""
    def submit(self, bundle_path: str, foundry: str, options: dict) -> FoundrySubmission:
        ...


class FoundryHandoff:
    def __init__(self, backend=None):
        self.backend = backend

    def submit(self, bundle_path, foundry, options=None):
        path = Path(bundle_path)
        if not path.is_file() or not zipfile.is_zipfile(path):
            raise ValueError("bundle_path must reference an existing Quenting ZIP engineering bundle")
        with zipfile.ZipFile(path, "r") as archive:
            if "design/engineering-manifest.json" not in archive.namelist():
                raise ValueError("ZIP does not contain a Quenting engineering manifest")
        if not isinstance(foundry, str) or not foundry.strip():
            raise ValueError("foundry must be a non-empty string")
        if self.backend is None:
            raise RuntimeError("no foundry backend is configured; no package was submitted")
        result = self.backend.submit(str(path), foundry, dict(options or {}))
        if not isinstance(result, FoundrySubmission):
            raise TypeError("foundry backend must return FoundrySubmission")
        return result
