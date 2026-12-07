"""Protocol and provenance manifests for reproducible characterization benchmarks.

This module records caller-supplied experiment settings, raw-data digests,
calibration references and execution environment details. It never discovers
hardware, runs experiments, fetches raw data or asserts physical validity.
"""
import hashlib
import json
from dataclasses import dataclass
from datetime import datetime

BENCHMARK_REPRODUCIBILITY_SCHEMA_VERSION = "1.0"


def _required(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("{} must be a non-empty string".format(field))
    return value


def _timestamp(value, field):
    _required(value, field)
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (AttributeError, TypeError, ValueError) as exc:
        raise ValueError("{} must be ISO 8601".format(field)) from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("{} must include a timezone".format(field))


def _canonical(value, field):
    try:
        return json.dumps(value, sort_keys=True, separators=(",", ":"),
                          ensure_ascii=False, allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise ValueError("{} must contain finite JSON-compatible values".format(field)) from exc


def _object(value, field):
    if not isinstance(value, dict):
        raise ValueError("{} must be an object".format(field))
    return json.loads(_canonical(value, field))


def _digest(value):
    return hashlib.sha256(_canonical(value, "manifest payload").encode("utf-8")).hexdigest()


class BenchmarkProtocol:
    """Immutable, explicit experiment and analysis configuration."""

    __slots__ = ("_payload",)

    def __init__(self, protocol_id, version, experiment_template,
                 experiment_template_version, parameters, repetitions,
                 shots, random_seed, measurement_units, analysis_method,
                 analysis_parameters, evidence_classification):
        for field, value in (
            ("protocol_id", protocol_id), ("version", version),
            ("experiment_template", experiment_template),
            ("experiment_template_version", experiment_template_version),
            ("analysis_method", analysis_method),
            ("evidence_classification", evidence_classification),
        ):
            _required(value, field)
        if isinstance(repetitions, bool) or not isinstance(repetitions, int) or repetitions < 1:
            raise ValueError("repetitions must be a positive integer")
        if shots is not None and (
            isinstance(shots, bool) or not isinstance(shots, int) or shots < 1
        ):
            raise ValueError("shots must be None or a positive integer")
        if random_seed is not None and (
            isinstance(random_seed, bool) or not isinstance(random_seed, int)
            or random_seed < 0
        ):
            raise ValueError("random_seed must be None or a non-negative integer")
        units = _object(measurement_units, "measurement_units")
        if not units or any(not isinstance(k, str) or not k.strip()
                            or not isinstance(v, str) or not v.strip()
                            for k, v in units.items()):
            raise ValueError("measurement_units must map non-empty names to non-empty units")
        self._payload = _canonical({
            "protocol_id": protocol_id,
            "version": version,
            "experiment_template": experiment_template,
            "experiment_template_version": experiment_template_version,
            "parameters": _object(parameters, "parameters"),
            "repetitions": repetitions,
            "shots": shots,
            "random_seed": random_seed,
            "measurement_units": units,
            "analysis_method": analysis_method,
            "analysis_parameters": _object(analysis_parameters, "analysis_parameters"),
            "evidence_classification": evidence_classification,
        }, "protocol")

    def as_dict(self):
        return json.loads(self._payload)

    @classmethod
    def from_dict(cls, value):
        required = {
            "protocol_id", "version", "experiment_template",
            "experiment_template_version", "parameters", "repetitions",
            "shots", "random_seed", "measurement_units", "analysis_method",
            "analysis_parameters", "evidence_classification",
        }
        if not isinstance(value, dict) or set(value) != required:
            raise ValueError("protocol fields do not match schema")
        return cls(**value)


@dataclass(frozen=True)
class RawDataReference:
    """Digest-backed reference to caller-held raw measurement bytes."""

    artifact_id: str
    content_sha256: str
    size_bytes: int
    media_type: str
    source_id: str
    acquired_at_utc: str
    evidence_classification: str

    def __post_init__(self):
        for field in ("artifact_id", "content_sha256", "media_type",
                      "source_id", "evidence_classification"):
            _required(getattr(self, field), field)
        if (len(self.content_sha256) != 64
                or any(char not in "0123456789abcdef" for char in self.content_sha256)):
            raise ValueError("content_sha256 must be a lowercase SHA-256 hex digest")
        if isinstance(self.size_bytes, bool) or not isinstance(self.size_bytes, int) or self.size_bytes < 0:
            raise ValueError("size_bytes must be a non-negative integer")
        _timestamp(self.acquired_at_utc, "acquired_at_utc")

    @classmethod
    def from_bytes(cls, artifact_id, data, media_type, source_id,
                   acquired_at_utc, evidence_classification):
        if not isinstance(data, bytes):
            raise TypeError("raw data must be bytes")
        return cls(
            artifact_id, hashlib.sha256(data).hexdigest(), len(data),
            media_type, source_id, acquired_at_utc, evidence_classification,
        )

    def verify(self, data):
        """Verify caller-supplied bytes against both recorded digest and length."""
        return (
            isinstance(data, bytes)
            and len(data) == self.size_bytes
            and hashlib.sha256(data).hexdigest() == self.content_sha256
        )

    def as_dict(self):
        return dict(self.__dict__)

    @classmethod
    def from_dict(cls, value):
        expected = {
            "artifact_id", "content_sha256", "size_bytes", "media_type",
            "source_id", "acquired_at_utc", "evidence_classification",
        }
        if not isinstance(value, dict) or set(value) != expected:
            raise ValueError("raw data reference fields do not match schema")
        return cls(**value)


class EnvironmentFingerprint:
    """Explicit runtime/toolchain facts; no environment probing is performed."""

    __slots__ = ("_payload",)

    def __init__(self, python_version, implementation, operating_system,
                 architecture, package_versions, backend_name, backend_version,
                 adapter_name, adapter_version):
        fields = {
            "python_version": python_version,
            "implementation": implementation,
            "operating_system": operating_system,
            "architecture": architecture,
            "backend_name": backend_name,
            "backend_version": backend_version,
            "adapter_name": adapter_name,
            "adapter_version": adapter_version,
        }
        for field, value in fields.items():
            _required(value, field)
        packages = _object(package_versions, "package_versions")
        if any(not isinstance(k, str) or not k.strip()
               or not isinstance(v, str) or not v.strip()
               for k, v in packages.items()):
            raise ValueError("package_versions must map package names to version strings")
        fields["package_versions"] = packages
        self._payload = _canonical(fields, "environment")

    def as_dict(self):
        return json.loads(self._payload)

    @classmethod
    def from_dict(cls, value):
        required = {
            "python_version", "implementation", "operating_system",
            "architecture", "package_versions", "backend_name",
            "backend_version", "adapter_name", "adapter_version",
        }
        if not isinstance(value, dict) or set(value) != required:
            raise ValueError("environment fields do not match schema")
        return cls(**value)


class ReproducibilityManifest:
    """Content-addressed snapshot connecting protocol, raw data and toolchain."""

    __slots__ = ("_payload", "_digest")

    def __init__(self, manifest_id, protocol, raw_data, environment,
                 created_at_utc, created_by, code_revision,
                 calibration_revision_ids, content_digest):
        _required(manifest_id, "manifest_id")
        _required(created_by, "created_by")
        _required(code_revision, "code_revision")
        _timestamp(created_at_utc, "created_at_utc")
        if not isinstance(protocol, BenchmarkProtocol):
            raise TypeError("protocol must be a BenchmarkProtocol")
        if not isinstance(environment, EnvironmentFingerprint):
            raise TypeError("environment must be an EnvironmentFingerprint")
        refs = tuple(raw_data)
        if not refs or any(not isinstance(item, RawDataReference) for item in refs):
            raise ValueError("raw_data must contain RawDataReference values")
        ids = [item.artifact_id for item in refs]
        if len(ids) != len(set(ids)):
            raise ValueError("raw data artifact IDs must be unique")
        calibrations = tuple(calibration_revision_ids)
        if any(not isinstance(item, str) or not item.strip() for item in calibrations):
            raise ValueError("calibration revision IDs must be non-empty strings")
        if len(calibrations) != len(set(calibrations)):
            raise ValueError("calibration revision IDs must be unique")
        payload = {
            "schema_version": BENCHMARK_REPRODUCIBILITY_SCHEMA_VERSION,
            "manifest_id": manifest_id,
            "protocol": protocol.as_dict(),
            "raw_data": [item.as_dict() for item in refs],
            "environment": environment.as_dict(),
            "created_at_utc": created_at_utc,
            "created_by": created_by,
            "code_revision": code_revision,
            "calibration_revision_ids": list(calibrations),
        }
        actual = _digest(payload)
        if content_digest != actual:
            raise ValueError("reproducibility manifest digest mismatch")
        self._payload = _canonical(payload, "manifest")
        self._digest = actual

    @property
    def content_digest(self):
        return self._digest

    @property
    def manifest_id(self):
        return json.loads(self._payload)["manifest_id"]

    def as_dict(self):
        result = json.loads(self._payload)
        result["content_digest"] = self._digest
        return result

    def to_json(self):
        return _canonical(self.as_dict(), "manifest")

    def verify(self):
        return _digest(json.loads(self._payload)) == self._digest

    @classmethod
    def create(cls, manifest_id, protocol, raw_data, environment,
               created_at_utc, created_by, code_revision,
               calibration_revision_ids=()):
        if not isinstance(protocol, BenchmarkProtocol):
            raise TypeError("protocol must be a BenchmarkProtocol")
        if not isinstance(environment, EnvironmentFingerprint):
            raise TypeError("environment must be an EnvironmentFingerprint")
        refs = tuple(raw_data)
        if not refs or any(not isinstance(item, RawDataReference) for item in refs):
            raise ValueError("raw_data must contain RawDataReference values")
        calibrations = tuple(calibration_revision_ids)
        payload = {
            "schema_version": BENCHMARK_REPRODUCIBILITY_SCHEMA_VERSION,
            "manifest_id": manifest_id,
            "protocol": protocol.as_dict(),
            "raw_data": [item.as_dict() for item in refs],
            "environment": environment.as_dict(),
            "created_at_utc": created_at_utc,
            "created_by": created_by,
            "code_revision": code_revision,
            "calibration_revision_ids": list(calibrations),
        }
        return cls(manifest_id, protocol, refs, environment, created_at_utc,
                   created_by, code_revision, calibrations, _digest(payload))

    @classmethod
    def from_dict(cls, value):
        expected = {
            "schema_version", "manifest_id", "protocol", "raw_data",
            "environment", "created_at_utc", "created_by", "code_revision",
            "calibration_revision_ids", "content_digest",
        }
        if not isinstance(value, dict) or set(value) != expected:
            raise ValueError("reproducibility manifest fields do not match schema")
        if value["schema_version"] != BENCHMARK_REPRODUCIBILITY_SCHEMA_VERSION:
            raise ValueError("unsupported reproducibility manifest schema version")
        if not isinstance(value["raw_data"], list) or not isinstance(value["calibration_revision_ids"], list):
            raise ValueError("raw_data and calibration_revision_ids must be arrays")
        return cls(
            value["manifest_id"], BenchmarkProtocol.from_dict(value["protocol"]),
            tuple(RawDataReference.from_dict(item) for item in value["raw_data"]),
            EnvironmentFingerprint.from_dict(value["environment"]),
            value["created_at_utc"], value["created_by"], value["code_revision"],
            tuple(value["calibration_revision_ids"]), value["content_digest"],
        )

    @classmethod
    def from_json(cls, value):
        def no_duplicates(pairs):
            result = {}
            for key, item in pairs:
                if key in result:
                    raise ValueError("duplicate JSON object key: {}".format(key))
                result[key] = item
            return result
        try:
            payload = json.loads(value, object_pairs_hook=no_duplicates,
                                 parse_constant=lambda item: (_ for _ in ()).throw(
                                     ValueError("non-finite JSON number: {}".format(item))))
        except (TypeError, json.JSONDecodeError) as exc:
            raise ValueError("invalid reproducibility manifest JSON") from exc
        return cls.from_dict(payload)


@dataclass(frozen=True)
class BenchmarkComparabilityReport:
    """Explicit reasons why two benchmark manifests are or are not comparable."""

    protocol_issues: tuple
    environment_issues: tuple
    evidence_issues: tuple

    @property
    def compatible(self):
        return not (self.protocol_issues or self.environment_issues or self.evidence_issues)

    def as_dict(self):
        return {
            "compatible": self.compatible,
            "protocol_issues": list(self.protocol_issues),
            "environment_issues": list(self.environment_issues),
            "evidence_issues": list(self.evidence_issues),
        }


def compare_benchmark_manifests(baseline, candidate):
    """Check fair-comparison preconditions without comparing performance values.

    Protocol settings, runtime/toolchain and calibration revision references
    must match. Code revision and raw artifact identifiers may differ because
    those are commonly the subject and output of a benchmark comparison.
    Evidence classifications must match exactly.
    """
    if not isinstance(baseline, ReproducibilityManifest) or not isinstance(
        candidate, ReproducibilityManifest
    ):
        raise TypeError("baseline and candidate must be ReproducibilityManifest values")
    protocol_issues = []
    left_protocol = baseline.as_dict()["protocol"]
    right_protocol = candidate.as_dict()["protocol"]
    for key in sorted(left_protocol):
        if left_protocol[key] != right_protocol[key]:
            protocol_issues.append("{}_mismatch".format(key))

    environment_issues = []
    left_env = baseline.as_dict()["environment"]
    right_env = candidate.as_dict()["environment"]
    for key in sorted(left_env):
        if left_env[key] != right_env[key]:
            environment_issues.append("{}_mismatch".format(key))
    left_cal = baseline.as_dict()["calibration_revision_ids"]
    right_cal = candidate.as_dict()["calibration_revision_ids"]
    if left_cal != right_cal:
        environment_issues.append("calibration_revision_ids_mismatch")

    evidence_issues = []
    left_classes = sorted(item["evidence_classification"]
                          for item in baseline.as_dict()["raw_data"])
    right_classes = sorted(item["evidence_classification"]
                           for item in candidate.as_dict()["raw_data"])
    if left_classes != right_classes:
        evidence_issues.append("evidence_classification_mismatch")
    return BenchmarkComparabilityReport(
        tuple(protocol_issues), tuple(environment_issues), tuple(evidence_issues)
    )
