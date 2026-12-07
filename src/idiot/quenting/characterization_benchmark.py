"""Reproducible characterization benchmark protocols and evidence manifests.

All environment, source and measurement values are caller-supplied. The
comparison contract keeps evidence classifications separate and does not
claim performance or physical-device qualification.
"""
import hashlib
import json
import math
import statistics
from dataclasses import dataclass
from datetime import datetime

from .lab import MeasurementRecord
from .reference_manifest import REFERENCE_EVIDENCE_CLASSIFICATIONS

CHARACTERIZATION_BENCHMARK_SCHEMA_VERSION = "1.0"
_ENVIRONMENT_FIELDS = (
    "python_version", "quenting_version", "platform",
    "adapter_id", "adapter_version", "device_id",
)


def _text(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("{} must be a non-empty string".format(name))
    return value


def _canonical(value):
    try:
        return json.dumps(value, sort_keys=True, separators=(",", ":"),
                          ensure_ascii=False, allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise ValueError("benchmark evidence must contain finite JSON values") from exc


def _digest(value):
    return hashlib.sha256(_canonical(value).encode("utf-8")).hexdigest()


class _FrozenDict(dict):
    def __init__(self, value):
        dict.__init__(self, ((key, _freeze(item)) for key, item in value.items()))

    def _immutable(self, *args, **kwargs):
        raise TypeError("benchmark protocol and run metadata are immutable")

    __setitem__ = __delitem__ = clear = pop = popitem = setdefault = update = _immutable


class _FrozenList(list):
    def __init__(self, value):
        list.__init__(self, (_freeze(item) for item in value))

    def _immutable(self, *args, **kwargs):
        raise TypeError("benchmark protocol and run metadata are immutable")

    __setitem__ = __delitem__ = append = clear = extend = insert = pop = remove = reverse = sort = _immutable


def _freeze(value):
    if isinstance(value, dict):
        return _FrozenDict(value)
    if isinstance(value, list):
        return _FrozenList(value)
    return value


def _snapshot(value, name):
    if not isinstance(value, dict):
        raise TypeError("{} must be a dictionary".format(name))
    try:
        return json.loads(_canonical(value))
    except ValueError as exc:
        raise ValueError("{} must be finite JSON-compatible data".format(name)) from exc


@dataclass(frozen=True)
class CharacterizationBenchmarkProtocol:
    """Fixed experiment definition used to establish fair run comparability."""
    protocol_id: str
    template_id: str
    measurement: str
    unit: str
    sweep_values: tuple
    context: dict
    repetitions: int
    random_seed: object = None

    def __post_init__(self):
        for name in ("protocol_id", "template_id", "measurement", "unit"):
            _text(getattr(self, name), name)
        if not isinstance(self.sweep_values, tuple) or not self.sweep_values:
            raise ValueError("sweep_values must be a non-empty tuple")
        _canonical(list(self.sweep_values))
        if isinstance(self.repetitions, bool) or not isinstance(self.repetitions, int) or self.repetitions < 1:
            raise ValueError("repetitions must be a positive integer")
        if self.random_seed is not None and (isinstance(self.random_seed, bool) or not isinstance(self.random_seed, int)):
            raise ValueError("random_seed must be an integer or None")
        object.__setattr__(self, "context", _freeze(_snapshot(self.context, "context")))
        object.__setattr__(self, "sweep_values", tuple(_freeze(item) for item in self.sweep_values))

    def as_dict(self):
        return {
            "schema_version": CHARACTERIZATION_BENCHMARK_SCHEMA_VERSION,
            "protocol_id": self.protocol_id, "template_id": self.template_id,
            "measurement": self.measurement, "unit": self.unit,
            "sweep_values": list(self.sweep_values), "context": self.context,
            "repetitions": self.repetitions, "random_seed": self.random_seed,
        }

    @property
    def content_digest(self):
        return _digest(self.as_dict())

    @classmethod
    def from_dict(cls, payload):
        expected = {"schema_version", "protocol_id", "template_id", "measurement",
                    "unit", "sweep_values", "context", "repetitions", "random_seed"}
        if not isinstance(payload, dict) or set(payload) != expected:
            raise ValueError("benchmark protocol fields do not match schema")
        if payload["schema_version"] != CHARACTERIZATION_BENCHMARK_SCHEMA_VERSION:
            raise ValueError("unsupported benchmark protocol schema version")
        if not isinstance(payload["sweep_values"], list):
            raise ValueError("sweep_values must be an array")
        return cls(payload["protocol_id"], payload["template_id"],
                   payload["measurement"], payload["unit"],
                   tuple(payload["sweep_values"]), payload["context"],
                   payload["repetitions"], payload["random_seed"])


@dataclass(frozen=True)
class CharacterizationBenchmarkRun:
    """Raw measurements plus source classification and captured environment."""
    run_id: str
    protocol_digest: str
    evidence_classification: str
    data_source: str
    measurements: tuple
    environment: dict
    calibration_revision_id: object = None

    def __post_init__(self):
        _text(self.run_id, "run_id")
        if not isinstance(self.protocol_digest, str) or len(self.protocol_digest) != 64:
            raise ValueError("protocol_digest must be a SHA-256 digest")
        try:
            int(self.protocol_digest, 16)
        except ValueError as exc:
            raise ValueError("protocol_digest must be a SHA-256 digest") from exc
        if self.evidence_classification not in REFERENCE_EVIDENCE_CLASSIFICATIONS:
            raise ValueError("unsupported evidence classification")
        _text(self.data_source, "data_source")
        if not isinstance(self.measurements, tuple) or not self.measurements:
            raise ValueError("measurements must be a non-empty tuple")
        if any(not isinstance(item, MeasurementRecord) for item in self.measurements):
            raise TypeError("measurements must contain MeasurementRecord values")
        environment = _snapshot(self.environment, "environment")
        missing = set(_ENVIRONMENT_FIELDS) - set(environment)
        if missing:
            raise ValueError("environment is missing fields: {}".format(sorted(missing)))
        for name in _ENVIRONMENT_FIELDS:
            _text(environment[name], "environment.{}".format(name))
        object.__setattr__(self, "environment", _freeze(environment))
        for item in self.measurements:
            try:
                timestamp = datetime.fromisoformat(item.timestamp_utc.replace("Z", "+00:00"))
            except (AttributeError, TypeError, ValueError) as exc:
                raise ValueError("measurement timestamps must be ISO 8601") from exc
            if timestamp.tzinfo is None or timestamp.utcoffset() is None:
                raise ValueError("measurement timestamps must include a timezone")
        if self.calibration_revision_id is not None:
            _text(self.calibration_revision_id, "calibration_revision_id")

    @property
    def raw_data_digest(self):
        return _digest([_measurement_dict(item) for item in self.measurements])

    def as_dict(self):
        return {
            "run_id": self.run_id, "protocol_digest": self.protocol_digest,
            "evidence_classification": self.evidence_classification,
            "data_source": self.data_source,
            "measurements": [_measurement_dict(item) for item in self.measurements],
            "raw_data_digest": self.raw_data_digest,
            "environment": self.environment,
            "calibration_revision_id": self.calibration_revision_id,
        }

    @classmethod
    def from_dict(cls, payload):
        expected = {"run_id", "protocol_digest", "evidence_classification",
                    "data_source", "measurements", "raw_data_digest",
                    "environment", "calibration_revision_id"}
        if not isinstance(payload, dict) or set(payload) != expected:
            raise ValueError("benchmark run fields do not match schema")
        if not isinstance(payload["measurements"], list):
            raise ValueError("measurements must be an array")
        run = cls(payload["run_id"], payload["protocol_digest"],
                  payload["evidence_classification"], payload["data_source"],
                  tuple(_measurement_from_dict(item) for item in payload["measurements"]),
                  payload["environment"], payload["calibration_revision_id"])
        if run.raw_data_digest != payload["raw_data_digest"]:
            raise ValueError("raw measurement digest mismatch")
        return run


def _measurement_dict(item):
    return {
        "identifier": item.identifier, "experiment_id": item.experiment_id,
        "value": item.value, "unit": item.unit, "instrument_id": item.instrument_id,
        "operator": item.operator, "timestamp_utc": item.timestamp_utc,
        "uncertainty": item.uncertainty,
    }


def _measurement_from_dict(payload):
    expected = {"identifier", "experiment_id", "value", "unit", "instrument_id",
                "operator", "timestamp_utc", "uncertainty"}
    if not isinstance(payload, dict) or set(payload) != expected:
        raise ValueError("measurement fields do not match schema")
    return MeasurementRecord(**payload)


@dataclass(frozen=True)
class CharacterizationBenchmarkComparison:
    baseline_run_id: str
    candidate_run_id: str
    protocol_digest: str
    evidence_classification: str
    unit: str
    sample_count_baseline: int
    sample_count_candidate: int
    baseline_mean: float
    candidate_mean: float
    mean_delta: float
    relative_change_percent: object
    baseline_sample_std: object
    candidate_sample_std: object
    baseline_calibration_revision_id: object
    candidate_calibration_revision_id: object

    def as_dict(self):
        return dict(self.__dict__)


def compare_characterization_runs(baseline, candidate, protocol):
    """Compare repeated results only when protocol, classification and units match."""
    if not isinstance(protocol, CharacterizationBenchmarkProtocol):
        raise TypeError("protocol must be a CharacterizationBenchmarkProtocol")
    if not isinstance(baseline, CharacterizationBenchmarkRun) or not isinstance(candidate, CharacterizationBenchmarkRun):
        raise TypeError("baseline and candidate must be CharacterizationBenchmarkRun values")
    digest = protocol.content_digest
    for run in (baseline, candidate):
        if run.protocol_digest != digest:
            raise ValueError("run protocol digest does not match the comparison protocol")
        if len(run.measurements) != protocol.repetitions:
            raise ValueError("run measurement count does not match protocol repetitions")
        if any(item.unit != protocol.unit for item in run.measurements):
            raise ValueError("measurement unit does not match protocol")
    if baseline.evidence_classification != candidate.evidence_classification:
        raise ValueError("evidence classifications must match for fair comparison")
    if baseline.evidence_classification == "unspecified":
        raise ValueError("unspecified evidence cannot be used for benchmark comparison")
    baseline_values = [float(item.value) for item in baseline.measurements]
    candidate_values = [float(item.value) for item in candidate.measurements]
    left, right = statistics.mean(baseline_values), statistics.mean(candidate_values)
    delta = right - left
    relative = None if left == 0 else delta / abs(left) * 100.0
    return CharacterizationBenchmarkComparison(
        baseline.run_id, candidate.run_id, digest,
        baseline.evidence_classification, protocol.unit,
        len(baseline_values), len(candidate_values), left, right, delta, relative,
        statistics.stdev(baseline_values) if len(baseline_values) > 1 else None,
        statistics.stdev(candidate_values) if len(candidate_values) > 1 else None,
        baseline.calibration_revision_id, candidate.calibration_revision_id)


class CharacterizationBenchmarkManifest:
    """Portable, integrity-checked archive of protocol, raw runs and provenance."""
    def __init__(self, protocol, runs, content_digest=None):
        if not isinstance(protocol, CharacterizationBenchmarkProtocol):
            raise TypeError("protocol must be a CharacterizationBenchmarkProtocol")
        selected = tuple(runs)
        if not selected or any(not isinstance(item, CharacterizationBenchmarkRun) for item in selected):
            raise ValueError("runs must contain CharacterizationBenchmarkRun values")
        ids = [item.run_id for item in selected]
        if len(set(ids)) != len(ids):
            raise ValueError("run IDs must be unique")
        for run in selected:
            if run.protocol_digest != protocol.content_digest:
                raise ValueError("run protocol digest does not match manifest protocol")
            if len(run.measurements) != protocol.repetitions:
                raise ValueError("run measurement count does not match protocol repetitions")
            if any(item.unit != protocol.unit for item in run.measurements):
                raise ValueError("measurement unit does not match protocol")
        self._protocol = protocol
        self._runs = selected
        computed_digest = _digest(self._payload())
        if content_digest is not None and content_digest != computed_digest:
            raise ValueError("benchmark manifest content digest mismatch")
        self._content_digest = computed_digest

    @property
    def protocol(self):
        return CharacterizationBenchmarkProtocol.from_dict(self._protocol.as_dict())

    @property
    def runs(self):
        return tuple(CharacterizationBenchmarkRun.from_dict(item.as_dict()) for item in self._runs)

    def _payload(self):
        return {
            "schema_version": CHARACTERIZATION_BENCHMARK_SCHEMA_VERSION,
            "protocol": self._protocol.as_dict(),
            "runs": [item.as_dict() for item in self._runs],
        }

    @property
    def content_digest(self):
        return self._content_digest

    def as_dict(self):
        payload = self._payload()
        payload["content_digest"] = self.content_digest
        return payload

    def to_json(self):
        return _canonical(self.as_dict())

    @classmethod
    def from_dict(cls, payload):
        expected = {"schema_version", "protocol", "runs", "content_digest"}
        if not isinstance(payload, dict) or set(payload) != expected:
            raise ValueError("benchmark manifest fields do not match schema")
        if payload["schema_version"] != CHARACTERIZATION_BENCHMARK_SCHEMA_VERSION:
            raise ValueError("unsupported benchmark manifest schema version")
        if not isinstance(payload["runs"], list):
            raise ValueError("runs must be an array")
        protocol = CharacterizationBenchmarkProtocol.from_dict(payload["protocol"])
        runs = tuple(CharacterizationBenchmarkRun.from_dict(item) for item in payload["runs"])
        return cls(protocol, runs, payload["content_digest"])

    @classmethod
    def from_json(cls, value):
        if not isinstance(value, str):
            raise TypeError("benchmark manifest JSON must be text")
        try:
            payload = json.loads(value, object_pairs_hook=_unique_pairs,
                                 parse_constant=lambda item: (_ for _ in ()).throw(ValueError(item)))
        except (ValueError, TypeError) as exc:
            raise ValueError("invalid benchmark manifest JSON") from exc
        return cls.from_dict(payload)

    def verify(self):
        return self._content_digest == _digest(self._payload())


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON object key")
        result[key] = value
    return result
