"""Measurement-data characterization and calibration record utilities."""
import math
from datetime import datetime
from dataclasses import dataclass

CALIBRATION_SET_SCHEMA_VERSION = "1.0"


def _timestamp(value):
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (AttributeError, TypeError, ValueError) as exc:
        raise ValueError("timestamp_utc must be ISO 8601") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("timestamp_utc must include a timezone")
    return parsed


@dataclass(frozen=True)
class DecaySample:
    time_us: float
    signal: float

    def __post_init__(self):
        for name in ("time_us", "signal"):
            value = getattr(self, name)
            if (isinstance(value, bool) or not isinstance(value, (int, float))
                    or not math.isfinite(value)):
                raise ValueError("{} must be finite".format(name))
        if self.time_us < 0 or self.signal <= 0:
            raise ValueError("time_us must be non-negative and signal must be positive")


@dataclass(frozen=True)
class DecayFit:
    time_constant_us: float
    amplitude: float
    intercept: float
    r_squared: float
    sample_count: int
    model: str = "single_exponential_zero_offset"

    def as_dict(self):
        return {
            "time_constant_us": self.time_constant_us,
            "amplitude": self.amplitude,
            "intercept": self.intercept,
            "r_squared": self.r_squared,
            "sample_count": self.sample_count,
            "model": self.model,
        }


@dataclass(frozen=True)
class CalibrationRecord:
    """One measured calibration value with explicit method and source provenance."""
    parameter: str
    value: float
    unit: str
    uncertainty: float
    method: str
    source: str
    timestamp_utc: str

    def __post_init__(self):
        for name in ("parameter", "unit", "method", "source", "timestamp_utc"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError("{} must be a non-empty string".format(name))
        for name in ("value", "uncertainty"):
            value = getattr(self, name)
            if (isinstance(value, bool) or not isinstance(value, (int, float))
                    or not math.isfinite(value)):
                raise ValueError("{} must be finite".format(name))
        if self.value <= 0 or self.uncertainty < 0:
            raise ValueError("calibration value must be positive and uncertainty non-negative")
        _timestamp(self.timestamp_utc)

    def as_dict(self):
        """Return the complete record without converting units or uncertainty."""
        return {
            "parameter": self.parameter,
            "value": self.value,
            "unit": self.unit,
            "uncertainty": self.uncertainty,
            "method": self.method,
            "source": self.source,
            "timestamp_utc": self.timestamp_utc,
        }

    @classmethod
    def from_dict(cls, payload):
        if not isinstance(payload, dict):
            raise TypeError("calibration record payload must be a dictionary")
        expected = {
            "parameter", "value", "unit", "uncertainty",
            "method", "source", "timestamp_utc",
        }
        if set(payload) != expected:
            raise ValueError("calibration record fields do not match schema")
        return cls(**payload)


class CalibrationSet:
    """Append-only, versioned collection of calibration records."""
    def __init__(self):
        self._records = []

    def add(self, record):
        if not isinstance(record, CalibrationRecord):
            raise TypeError("record must be a CalibrationRecord")
        self._records.append(record)
        return self

    def records(self):
        return tuple(self._records)

    def latest(self, parameter):
        matches = [record for record in self._records if record.parameter == parameter]
        if not matches:
            return None
        return max(matches, key=lambda record: _timestamp(record.timestamp_utc))

    def as_dict(self):
        """Serialize records in insertion order; no record is overwritten."""
        return {
            "schema_version": CALIBRATION_SET_SCHEMA_VERSION,
            "records": [record.as_dict() for record in self._records],
        }

    @classmethod
    def from_dict(cls, payload):
        """Restore a calibration set, rejecting unknown versions and malformed records."""
        if not isinstance(payload, dict):
            raise TypeError("calibration set payload must be a dictionary")
        if payload.get("schema_version") != CALIBRATION_SET_SCHEMA_VERSION:
            raise ValueError("unsupported calibration set schema version")
        if set(payload) != {"schema_version", "records"}:
            raise ValueError("calibration set fields do not match schema")
        records = payload["records"]
        if not isinstance(records, list):
            raise TypeError("calibration set records must be a list")
        restored = cls()
        for item in records:
            restored.add(CalibrationRecord.from_dict(item))
        return restored


class CharacterizationAnalyzer:
    """Fits simple exponential decays to caller-supplied measured samples.

    The fit assumes a zero-offset single exponential. Data with a baseline,
    multiple decay channels, drift or outliers require a richer model.
    """
    def fit_exponential(self, samples):
        samples = tuple(samples)
        if len(samples) < 3:
            raise ValueError("at least three decay samples are required")
        if any(not isinstance(item, DecaySample) for item in samples):
            raise TypeError("samples must contain DecaySample records")
        xs = [float(item.time_us) for item in samples]
        ys = [math.log(float(item.signal)) for item in samples]
        mean_x = sum(xs) / len(xs)
        mean_y = sum(ys) / len(ys)
        sxx = sum((x - mean_x) ** 2 for x in xs)
        if sxx <= 0:
            raise ValueError("decay sample times must not all be identical")
        slope = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys)) / sxx
        intercept = mean_y - slope * mean_x
        if slope >= 0:
            raise ValueError("signal does not show a decaying exponential trend")
        predicted = [intercept + slope * x for x in xs]
        residual = sum((actual - estimate) ** 2 for actual, estimate in zip(ys, predicted))
        total = sum((actual - mean_y) ** 2 for actual in ys)
        r_squared = 1.0 if total == 0 else max(0.0, 1.0 - residual / total)
        return DecayFit(-1.0 / slope, math.exp(intercept), intercept,
                        r_squared, len(samples))

    def fit_t1(self, samples):
        return self.fit_exponential(samples)

    def fit_t2(self, samples):
        return self.fit_exponential(samples)
