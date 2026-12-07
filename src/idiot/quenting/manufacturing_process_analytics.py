"""Q10.4 source-linked statistical process and yield control.

Pure-Python, provider-neutral summaries over caller-supplied manufacturing
observations. Control limits and capability indices are descriptive estimates,
not process certification or automatic control actions.
"""
import hashlib
import json
import math
from dataclasses import dataclass
from datetime import datetime


PROCESS_ANALYTICS_SCHEMA_VERSION = "1.0"
_EVIDENCE_CLASSES = frozenset((
    "measured", "user_measurement", "hardware_observation",
    "published_reference", "synthetic", "simulated", "unspecified",
))
_YIELD_OUTCOMES = frozenset(("pass", "fail", "rework", "scrap"))
_CONTROL_RULES = frozenset((
    "point_beyond_3sigma", "eight_on_one_side", "six_trending",
    "two_of_three_beyond_2sigma", "four_of_five_beyond_1sigma",
))
_MR_D2 = 1.128


def _text(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("{} must be a non-empty string".format(field))
    return value.strip()


def _finite(value, field):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError("{} must be a finite number".format(field))
    return float(value)


def _utc(value, field):
    value = _text(value, field)
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("{} must be an ISO-8601 timestamp".format(field)) from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("{} must include a timezone".format(field))
    return value


def _json_object(value, field):
    if value is None:
        value = {}
    if not isinstance(value, dict):
        raise ValueError("{} must be an object".format(field))
    try:
        encoded = json.dumps(value, sort_keys=True, separators=(",", ":"),
                             ensure_ascii=False, allow_nan=False)
        return json.loads(encoded)
    except (TypeError, ValueError) as exc:
        raise ValueError("{} must contain finite JSON-compatible values".format(field)) from exc


def _canonical(value):
    try:
        return json.dumps(value, sort_keys=True, separators=(",", ":"),
                          ensure_ascii=False, allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise ValueError("analytics data must contain finite JSON-compatible values") from exc


def _digest(value):
    return hashlib.sha256(_canonical(value).encode("utf-8")).hexdigest()


def _classification(value):
    value = _text(value, "evidence_classification")
    if value not in _EVIDENCE_CLASSES:
        raise ValueError("unsupported evidence classification")
    return value


@dataclass(frozen=True)
class ProcessMeasurement:
    """One immutable, source-linked observation of a named process metric."""

    measurement_id: str
    metric: str
    value: float
    unit: str
    measured_at_utc: str
    source_reference: str
    evidence_classification: str
    lot_reference: object = None
    wafer_reference: object = None
    die_reference: object = None
    process_step_reference: object = None
    metadata_json: str = "{}"

    @classmethod
    def create(cls, measurement_id, metric, value, unit, measured_at_utc,
               source_reference, evidence_classification="unspecified",
               lot_reference=None, wafer_reference=None, die_reference=None,
               process_step_reference=None, metadata=None):
        optional = {}
        for key, item in (
            ("lot_reference", lot_reference), ("wafer_reference", wafer_reference),
            ("die_reference", die_reference), ("process_step_reference", process_step_reference),
        ):
            optional[key] = None if item is None else _text(item, key)
        return cls(
            _text(measurement_id, "measurement_id"), _text(metric, "metric"),
            _finite(value, "value"), _text(unit, "unit"),
            _utc(measured_at_utc, "measured_at_utc"),
            _text(source_reference, "source_reference"),
            _classification(evidence_classification),
            optional["lot_reference"], optional["wafer_reference"],
            optional["die_reference"], optional["process_step_reference"],
            _canonical(_json_object(metadata, "metadata")),
        )

    def __post_init__(self):
        _text(self.measurement_id, "measurement_id")
        _text(self.metric, "metric")
        _finite(self.value, "value")
        _text(self.unit, "unit")
        _utc(self.measured_at_utc, "measured_at_utc")
        _text(self.source_reference, "source_reference")
        _classification(self.evidence_classification)
        for key in ("lot_reference", "wafer_reference", "die_reference", "process_step_reference"):
            value = getattr(self, key)
            if value is not None:
                _text(value, key)
        parsed = json.loads(self.metadata_json)
        if not isinstance(parsed, dict) or _canonical(parsed) != self.metadata_json:
            raise ValueError("metadata_json must be a canonical JSON object")

    @property
    def metadata(self):
        return json.loads(self.metadata_json)

    def as_dict(self):
        return {
            "measurement_id": self.measurement_id, "metric": self.metric,
            "value": self.value, "unit": self.unit, "measured_at_utc": self.measured_at_utc,
            "source_reference": self.source_reference,
            "evidence_classification": self.evidence_classification,
            "lot_reference": self.lot_reference, "wafer_reference": self.wafer_reference,
            "die_reference": self.die_reference,
            "process_step_reference": self.process_step_reference,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, value):
        expected = {
            "measurement_id", "metric", "value", "unit", "measured_at_utc",
            "source_reference", "evidence_classification", "lot_reference",
            "wafer_reference", "die_reference", "process_step_reference", "metadata",
        }
        if not isinstance(value, dict) or set(value) != expected:
            raise ValueError("process measurement fields do not match schema")
        return cls.create(
            value["measurement_id"], value["metric"], value["value"], value["unit"],
            value["measured_at_utc"], value["source_reference"],
            value["evidence_classification"], value["lot_reference"],
            value["wafer_reference"], value["die_reference"],
            value["process_step_reference"], value["metadata"],
        )


@dataclass(frozen=True)
class DieYieldObservation:
    """One first-pass outcome for a unique die/unit in a manufacturing lot."""

    observation_id: str
    subject_reference: str
    lot_reference: str
    outcome: str
    observed_at_utc: str
    source_reference: str
    evidence_classification: str
    metadata_json: str = "{}"

    @classmethod
    def create(cls, observation_id, subject_reference, lot_reference, outcome,
               observed_at_utc, source_reference, evidence_classification="unspecified",
               metadata=None):
        return cls(
            _text(observation_id, "observation_id"),
            _text(subject_reference, "subject_reference"),
            _text(lot_reference, "lot_reference"),
            _text(outcome, "outcome"),
            _utc(observed_at_utc, "observed_at_utc"),
            _text(source_reference, "source_reference"),
            _classification(evidence_classification),
            _canonical(_json_object(metadata, "metadata")),
        )

    def __post_init__(self):
        for key in ("observation_id", "subject_reference", "lot_reference",
                    "source_reference"):
            _text(getattr(self, key), key)
        if self.outcome not in _YIELD_OUTCOMES:
            raise ValueError("outcome must be pass, fail, rework or scrap")
        _utc(self.observed_at_utc, "observed_at_utc")
        _classification(self.evidence_classification)
        parsed = json.loads(self.metadata_json)
        if not isinstance(parsed, dict) or _canonical(parsed) != self.metadata_json:
            raise ValueError("metadata_json must be a canonical JSON object")

    @property
    def metadata(self):
        return json.loads(self.metadata_json)

    def as_dict(self):
        return {
            "observation_id": self.observation_id,
            "subject_reference": self.subject_reference,
            "lot_reference": self.lot_reference, "outcome": self.outcome,
            "observed_at_utc": self.observed_at_utc,
            "source_reference": self.source_reference,
            "evidence_classification": self.evidence_classification,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, value):
        expected = {
            "observation_id", "subject_reference", "lot_reference", "outcome",
            "observed_at_utc", "source_reference", "evidence_classification", "metadata",
        }
        if not isinstance(value, dict) or set(value) != expected:
            raise ValueError("yield observation fields do not match schema")
        return cls.create(
            value["observation_id"], value["subject_reference"], value["lot_reference"],
            value["outcome"], value["observed_at_utc"], value["source_reference"],
            value["evidence_classification"], value["metadata"],
        )


@dataclass(frozen=True)
class ControlSignal:
    rule: str
    measurement_ids: tuple
    description: str

    def as_dict(self):
        return {"rule": self.rule, "measurement_ids": list(self.measurement_ids),
                "description": self.description}


@dataclass(frozen=True)
class ProcessControlReport:
    metric: str
    unit: str
    measurement_ids: tuple
    center_line: float
    moving_range_average: float
    estimated_sigma: float
    lower_control_limit: float
    upper_control_limit: float
    signals: tuple
    rules_applied: tuple
    evidence_classifications: tuple
    method: str = "individuals_moving_range_d2_1.128"

    def as_dict(self):
        return {
            "metric": self.metric, "unit": self.unit,
            "measurement_ids": list(self.measurement_ids),
            "center_line": self.center_line,
            "moving_range_average": self.moving_range_average,
            "estimated_sigma": self.estimated_sigma,
            "lower_control_limit": self.lower_control_limit,
            "upper_control_limit": self.upper_control_limit,
            "signals": [item.as_dict() for item in self.signals],
            "rules_applied": list(self.rules_applied),
            "evidence_classifications": list(self.evidence_classifications),
            "method": self.method,
        }


@dataclass(frozen=True)
class ProcessCapabilityReport:
    metric: str
    unit: str
    lower_specification_limit: object
    upper_specification_limit: object
    mean: float
    sample_standard_deviation: float
    cp: float
    cpk: float
    sample_count: int
    sigma_method: str = "overall_sample_standard_deviation"

    def as_dict(self):
        return {
            "metric": self.metric, "unit": self.unit,
            "lower_specification_limit": self.lower_specification_limit,
            "upper_specification_limit": self.upper_specification_limit,
            "mean": self.mean, "sample_standard_deviation": self.sample_standard_deviation,
            "cp": self.cp, "cpk": self.cpk, "sample_count": self.sample_count,
            "sigma_method": self.sigma_method,
        }


@dataclass(frozen=True)
class YieldSummary:
    lot_reference: object
    total_units: int
    pass_count: int
    fail_count: int
    rework_count: int
    scrap_count: int
    yield_fraction: float
    confidence_level: float
    confidence_interval: tuple
    evidence_classifications: tuple

    def as_dict(self):
        return {
            "lot_reference": self.lot_reference, "total_units": self.total_units,
            "pass_count": self.pass_count, "fail_count": self.fail_count,
            "rework_count": self.rework_count, "scrap_count": self.scrap_count,
            "yield_fraction": self.yield_fraction, "confidence_level": self.confidence_level,
            "confidence_interval": list(self.confidence_interval),
            "evidence_classifications": list(self.evidence_classifications),
            "yield_definition": "first_pass_pass_count_divided_by_all_observed_units",
        }


def _wilson_interval(successes, total, confidence_level):
    # Normal quantile approximation is adequate for the supported confidence levels;
    # bisection on the normal CDF avoids a third-party statistics dependency.
    target = 0.5 + confidence_level / 2.0
    low, high = 0.0, 8.0
    root_two = math.sqrt(2.0)
    for _ in range(100):
        middle = (low + high) / 2.0
        cdf = 0.5 * (1.0 + math.erf(middle / root_two))
        if cdf < target:
            low = middle
        else:
            high = middle
    z = (low + high) / 2.0
    p = successes / float(total)
    z2 = z * z
    denominator = 1.0 + z2 / total
    center = (p + z2 / (2.0 * total)) / denominator
    half = z * math.sqrt((p * (1.0 - p) / total) + z2 / (4.0 * total * total)) / denominator
    return max(0.0, center - half), min(1.0, center + half)


class ManufacturingProcessAnalytics:
    """Append-only source-linked SPC and die-yield evidence ledger."""

    def __init__(self):
        self._measurements = {}
        self._yield_observations = {}

    def measurements(self):
        return tuple(self._measurements[key] for key in sorted(self._measurements))

    def yield_observations(self):
        return tuple(self._yield_observations[key] for key in sorted(self._yield_observations))

    def add_measurement(self, measurement):
        if not isinstance(measurement, ProcessMeasurement):
            raise TypeError("measurement must be a ProcessMeasurement")
        if measurement.measurement_id in self._measurements:
            raise ValueError("measurement IDs are append-only and unique")
        self._measurements[measurement.measurement_id] = measurement
        return measurement

    def add_yield_observation(self, observation):
        if not isinstance(observation, DieYieldObservation):
            raise TypeError("observation must be a DieYieldObservation")
        if observation.observation_id in self._yield_observations:
            raise ValueError("yield observation IDs are append-only and unique")
        if any(item.subject_reference == observation.subject_reference
               for item in self._yield_observations.values()):
            raise ValueError("each subject may have only one first-pass yield outcome")
        self._yield_observations[observation.observation_id] = observation
        return observation

    def _select_measurements(self, measurement_ids=None):
        if measurement_ids is None:
            selected = list(self._measurements.values())
        else:
            if not isinstance(measurement_ids, (list, tuple)) or not measurement_ids:
                raise ValueError("measurement_ids must be a non-empty array")
            if len(set(measurement_ids)) != len(measurement_ids):
                raise ValueError("measurement_ids must be unique")
            missing = sorted(set(measurement_ids) - set(self._measurements))
            if missing:
                raise ValueError("unknown measurement IDs: {}".format(missing))
            selected = [self._measurements[item] for item in measurement_ids]
        if len(selected) < 2:
            raise ValueError("at least two measurements are required")
        selected.sort(key=lambda item: (datetime.fromisoformat(item.measured_at_utc.replace("Z", "+00:00")).timestamp(), item.measurement_id))
        metric_units = {(item.metric, item.unit) for item in selected}
        if len(metric_units) != 1:
            raise ValueError("analysis requires one exact metric and unit")
        return selected

    def control_chart(self, measurement_ids=None, rules=None):
        selected = self._select_measurements(measurement_ids)
        chosen = tuple(sorted(_CONTROL_RULES if rules is None else set(rules)))
        if not chosen or any(item not in _CONTROL_RULES for item in chosen):
            raise ValueError("rules must contain supported control-chart rules")
        values = [item.value for item in selected]
        center = sum(values) / len(values)
        ranges = [abs(values[index] - values[index - 1]) for index in range(1, len(values))]
        mrbar = sum(ranges) / len(ranges)
        sigma = mrbar / _MR_D2
        lower, upper = center - 3.0 * sigma, center + 3.0 * sigma
        signals = []

        def add(rule, indices, description):
            signals.append(ControlSignal(
                rule, tuple(selected[index].measurement_id for index in indices), description
            ))

        if "point_beyond_3sigma" in chosen:
            for i, value in enumerate(values):
                if value < lower or value > upper:
                    add("point_beyond_3sigma", (i,), "Point outside the estimated 3-sigma control limits")
        if "eight_on_one_side" in chosen:
            for end in range(7, len(values)):
                window = values[end - 7:end + 1]
                if all(value > center for value in window) or all(value < center for value in window):
                    add("eight_on_one_side", range(end - 7, end + 1), "Eight consecutive points on one side of the center line")
        if "six_trending" in chosen:
            for end in range(5, len(values)):
                window = values[end - 5:end + 1]
                if all(window[i] < window[i + 1] for i in range(5)) or all(window[i] > window[i + 1] for i in range(5)):
                    add("six_trending", range(end - 5, end + 1), "Six consecutive points strictly increasing or decreasing")
        if sigma > 0.0 and "two_of_three_beyond_2sigma" in chosen:
            for end in range(2, len(values)):
                window = values[end - 2:end + 1]
                indices = [end - 2 + i for i, value in enumerate(window) if abs(value - center) > 2.0 * sigma]
                if len(indices) >= 2 and (all(values[i] > center for i in indices) or all(values[i] < center for i in indices)):
                    add("two_of_three_beyond_2sigma", indices, "Two of three consecutive points beyond 2 sigma on the same side")
        if sigma > 0.0 and "four_of_five_beyond_1sigma" in chosen:
            for end in range(4, len(values)):
                indices = [end - 4 + i for i, value in enumerate(values[end - 4:end + 1])
                           if abs(value - center) > sigma]
                if len(indices) >= 4 and (all(values[i] > center for i in indices) or all(values[i] < center for i in indices)):
                    add("four_of_five_beyond_1sigma", indices, "Four of five consecutive points beyond 1 sigma on the same side")
        metric, unit = next(iter({(item.metric, item.unit) for item in selected}))
        return ProcessControlReport(
            metric, unit, tuple(item.measurement_id for item in selected),
            center, mrbar, sigma, lower, upper, tuple(signals), chosen,
            tuple(sorted({item.evidence_classification for item in selected})),
        )

    def capability(self, lower_specification_limit, upper_specification_limit,
                   measurement_ids=None):
        selected = self._select_measurements(measurement_ids)
        lsl = _finite(lower_specification_limit, "lower_specification_limit")
        usl = _finite(upper_specification_limit, "upper_specification_limit")
        if lsl >= usl:
            raise ValueError("lower specification limit must be below upper specification limit")
        values = [item.value for item in selected]
        mean = sum(values) / len(values)
        variance = sum((value - mean) ** 2 for value in values) / (len(values) - 1)
        standard_deviation = math.sqrt(variance)
        if standard_deviation <= 0.0:
            raise ValueError("capability requires non-zero sample standard deviation")
        cp = (usl - lsl) / (6.0 * standard_deviation)
        cpk = min((usl - mean) / (3.0 * standard_deviation),
                  (mean - lsl) / (3.0 * standard_deviation))
        metric, unit = selected[0].metric, selected[0].unit
        return ProcessCapabilityReport(
            metric, unit, lsl, usl, mean, standard_deviation, cp, cpk, len(values)
        )

    def yield_summary(self, lot_reference=None, confidence_level=0.95):
        confidence = _finite(confidence_level, "confidence_level")
        if not 0.0 < confidence < 1.0:
            raise ValueError("confidence_level must be between zero and one")
        lot = None if lot_reference is None else _text(lot_reference, "lot_reference")
        selected = [item for item in self._yield_observations.values()
                    if lot is None or item.lot_reference == lot]
        if not selected:
            raise ValueError("no yield observations match the requested lot")
        counts = {key: 0 for key in _YIELD_OUTCOMES}
        for item in selected:
            counts[item.outcome] += 1
        total = len(selected)
        interval = _wilson_interval(counts["pass"], total, confidence)
        return YieldSummary(
            lot, total, counts["pass"], counts["fail"], counts["rework"],
            counts["scrap"], counts["pass"] / float(total), confidence, interval,
            tuple(sorted({item.evidence_classification for item in selected})),
        )

    def export_json(self):
        payload = {
            "schema_version": PROCESS_ANALYTICS_SCHEMA_VERSION,
            "measurements": [item.as_dict() for item in self.measurements()],
            "yield_observations": [item.as_dict() for item in self.yield_observations()],
        }
        envelope = {"payload": payload, "sha256": _digest(payload)}
        return _canonical(envelope)

    @classmethod
    def restore_json(cls, serialized):
        try:
            envelope = json.loads(serialized)
        except (TypeError, ValueError) as exc:
            raise ValueError("serialized analytics ledger must be valid JSON") from exc
        if not isinstance(envelope, dict) or set(envelope) != {"payload", "sha256"}:
            raise ValueError("analytics envelope fields do not match schema")
        payload = envelope["payload"]
        if not isinstance(payload, dict) or set(payload) != {
            "schema_version", "measurements", "yield_observations"
        }:
            raise ValueError("analytics payload fields do not match schema")
        if payload["schema_version"] != PROCESS_ANALYTICS_SCHEMA_VERSION:
            raise ValueError("unsupported process analytics schema version")
        if envelope["sha256"] != _digest(payload):
            raise ValueError("analytics ledger digest mismatch")
        if not isinstance(payload["measurements"], list) or not isinstance(payload["yield_observations"], list):
            raise ValueError("analytics records must be arrays")
        ledger = cls()
        for value in payload["measurements"]:
            ledger.add_measurement(ProcessMeasurement.from_dict(value))
        for value in payload["yield_observations"]:
            ledger.add_yield_observation(DieYieldObservation.from_dict(value))
        return ledger

    def validate(self):
        issues = []
        try:
            for item in self._measurements.values():
                ProcessMeasurement.from_dict(item.as_dict())
            for item in self._yield_observations.values():
                DieYieldObservation.from_dict(item.as_dict())
        except (TypeError, ValueError) as exc:
            issues.append(str(exc))
        return {
            "valid": not issues,
            "measurement_count": len(self._measurements),
            "yield_observation_count": len(self._yield_observations),
            "issues": issues,
        }
