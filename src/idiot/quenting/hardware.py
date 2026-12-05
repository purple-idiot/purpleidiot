"""Explicit backend contracts for quantum hardware and foundry handoff."""
import zipfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Protocol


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
    """Adapter contract for an explicitly configured QPU or cloud provider."""
    def run(self, qasm: str, shots: int, options: dict) -> HardwareExecutionResult:
        ...


class HardwareRunner:
    def __init__(self, backend=None):
        self.backend = backend

    def run(self, circuit, shots=1024, options=None):
        from .circuit import Circuit
        if not isinstance(circuit, Circuit):
            raise TypeError("circuit must be a Circuit")
        if isinstance(shots, bool) or not isinstance(shots, int) or shots < 1:
            raise ValueError("shots must be a positive integer")
        if self.backend is None:
            raise RuntimeError("no quantum hardware backend is configured; no hardware job was submitted")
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
