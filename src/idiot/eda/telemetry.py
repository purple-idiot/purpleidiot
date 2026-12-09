"""Dependency-light, host-controlled telemetry and diagnostics contracts.

This module records only explicitly supplied observations. It does not probe
adapters, export data, create threads, write files or perform network I/O.
"""
import json
import math
import re
from dataclasses import dataclass
from datetime import datetime, timezone

from .audit import redact as _redact


TELEMETRY_SCHEMA_VERSION = "1.0"
_IDENTIFIER = re.compile(r"^[a-zA-Z][a-zA-Z0-9_.-]{0,127}$")
_HIGH_CARDINALITY_LABELS = frozenset((
    "job_id", "request_id", "correlation_id", "trace_id", "span_id",
    "artifact_id", "user_id", "workspace_id", "path", "file", "filename",
    "email", "ip", "address", "url", "token", "secret",
))
_EVENT_SEVERITIES = frozenset(("debug", "info", "warning", "error", "critical"))
_METRIC_KINDS = frozenset(("counter", "gauge", "histogram"))
_HEALTH_STATUSES = frozenset(("healthy", "degraded", "unavailable", "unknown"))


def _identifier(value, field):
    if not isinstance(value, str) or not _IDENTIFIER.fullmatch(value):
        raise ValueError("{} must be a stable identifier".format(field))
    return value


def _timestamp(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("{} must be a non-empty ISO-8601 timestamp".format(field))
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("{} must be an ISO-8601 timestamp".format(field)) from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("{} must include a timezone".format(field))
    return value


def _finite_number(value, field):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("{} must be a finite number".format(field))
    if not math.isfinite(value):
        raise ValueError("{} must be a finite number".format(field))
    return value


def _safe_attributes(value):
    if not isinstance(value, dict):
        raise TypeError("attributes must be a dictionary")
    try:
        # Reject non-JSON values and non-finite numbers before redaction.
        json.dumps(value, allow_nan=False)
        safe = _redact(value)
        encoded = json.dumps(
            safe, sort_keys=True, separators=(",", ":"),
            ensure_ascii=True, allow_nan=False,
        )
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("attributes must contain finite JSON-compatible values") from exc
    if len(encoded.encode("utf-8")) > 8192:
        raise ValueError("redacted attributes exceed 8192 bytes")
    return encoded


@dataclass(frozen=True)
class TelemetryEvent:
    """Immutable structured event with redacted, canonical JSON attributes."""

    event_name: str
    timestamp: str
    severity: str
    component: str
    correlation_id: str = ""
    job_id: str = ""
    _attributes_json: str = "{}"
    schema_version: str = TELEMETRY_SCHEMA_VERSION

    def __post_init__(self):
        if self.schema_version != TELEMETRY_SCHEMA_VERSION:
            raise ValueError("unsupported telemetry schema_version")
        object.__setattr__(self, "event_name", _identifier(self.event_name, "event_name"))
        object.__setattr__(self, "timestamp", _timestamp(self.timestamp, "timestamp"))
        if self.severity not in _EVENT_SEVERITIES:
            raise ValueError("unsupported event severity")
        object.__setattr__(self, "component", _identifier(self.component, "component"))
        for field in ("correlation_id", "job_id"):
            value = getattr(self, field)
            if value:
                if not isinstance(value, str) or len(value) > 128 or not value.strip():
                    raise ValueError("{} must be a non-empty string up to 128 chars".format(field))
        raw = self._attributes_json
        if isinstance(raw, dict):
            raw = _safe_attributes(raw)
        if not isinstance(raw, str):
            raise TypeError("attributes must be a dictionary or canonical JSON string")
        try:
            parsed = json.loads(raw)
        except ValueError as exc:
            raise ValueError("attributes_json must contain valid JSON") from exc
        object.__setattr__(self, "_attributes_json", _safe_attributes(parsed))

    @classmethod
    def create(
        cls, event_name, timestamp, severity, component, attributes=None,
        correlation_id="", job_id="",
    ):
        return cls(
            event_name=event_name, timestamp=timestamp, severity=severity,
            component=component, correlation_id=correlation_id, job_id=job_id,
            _attributes_json=_safe_attributes(attributes or {}),
        )

    @property
    def attributes(self):
        """Return a fresh copy; callers cannot mutate the stored event."""
        return json.loads(self._attributes_json)

    def as_dict(self):
        return {
            "schema_version": self.schema_version,
            "event_name": self.event_name,
            "timestamp": self.timestamp,
            "severity": self.severity,
            "component": self.component,
            "correlation_id": self.correlation_id,
            "job_id": self.job_id,
            "attributes": self.attributes,
        }


@dataclass(frozen=True)
class MetricDescriptor:
    """Metric definition with an explicit, bounded label-key allowlist."""

    name: str
    kind: str
    unit: str
    description: str = ""
    label_keys: tuple = ()

    def __post_init__(self):
        object.__setattr__(self, "name", _identifier(self.name, "metric name"))
        if self.kind not in _METRIC_KINDS:
            raise ValueError("metric kind must be counter, gauge or histogram")
        if not isinstance(self.unit, str) or not self.unit.strip() or len(self.unit) > 32:
            raise ValueError("metric unit must be a non-empty string up to 32 chars")
        if not isinstance(self.description, str) or len(self.description) > 256:
            raise ValueError("metric description must be a string up to 256 chars")
        if isinstance(self.label_keys, str) or not isinstance(self.label_keys, (tuple, list)):
            raise TypeError("label_keys must be a sequence")
        keys = tuple(_identifier(item, "metric label key") for item in self.label_keys)
        if len(keys) > 5 or len(keys) != len(set(keys)):
            raise ValueError("metric label_keys must contain at most five unique keys")
        if any(key.lower() in _HIGH_CARDINALITY_LABELS for key in keys):
            raise ValueError("high-cardinality metric label keys are not allowed")
        object.__setattr__(self, "label_keys", keys)


@dataclass(frozen=True)
class MetricObservation:
    """One host-supplied sample for a declared metric."""

    metric_name: str
    kind: str
    unit: str
    value: float
    timestamp: str
    labels: tuple = ()

    def __post_init__(self):
        object.__setattr__(self, "metric_name", _identifier(self.metric_name, "metric_name"))
        if self.kind not in _METRIC_KINDS:
            raise ValueError("unsupported metric kind")
        if not isinstance(self.unit, str) or not self.unit.strip():
            raise ValueError("metric unit must be non-empty")
        object.__setattr__(self, "value", _finite_number(self.value, "metric value"))
        if self.kind in ("counter", "histogram") and self.value < 0:
            raise ValueError("counter and histogram observations must be non-negative")
        object.__setattr__(self, "timestamp", _timestamp(self.timestamp, "timestamp"))
        normalized = tuple(self.labels)
        if len(normalized) > 5:
            raise ValueError("metric observations may contain at most five labels")
        keys = [item[0] for item in normalized]
        if keys != sorted(keys) or len(keys) != len(set(keys)):
            raise ValueError("metric labels must be unique and sorted")
        for key, value in normalized:
            _identifier(key, "metric label key")
            if key.lower() in _HIGH_CARDINALITY_LABELS:
                raise ValueError("high-cardinality metric label keys are not allowed")
            if not isinstance(value, str) or not value or len(value) > 64:
                raise ValueError("metric label values must be strings up to 64 chars")
        object.__setattr__(self, "labels", normalized)

    def as_dict(self):
        return {
            "metric_name": self.metric_name, "kind": self.kind, "unit": self.unit,
            "value": self.value, "timestamp": self.timestamp,
            "labels": dict(self.labels),
        }


@dataclass(frozen=True)
class AdapterHealthSnapshot:
    """Host-reported adapter health; construction never probes an adapter."""

    adapter_id: str
    adapter_version: str
    observed_at: str
    status: str
    capabilities: tuple = ()
    reason_codes: tuple = ()

    def __post_init__(self):
        object.__setattr__(self, "adapter_id", _identifier(self.adapter_id, "adapter_id"))
        if not isinstance(self.adapter_version, str) or not self.adapter_version.strip() or len(self.adapter_version) > 64:
            raise ValueError("adapter_version must be a non-empty string up to 64 chars")
        object.__setattr__(self, "observed_at", _timestamp(self.observed_at, "observed_at"))
        if self.status not in _HEALTH_STATUSES:
            raise ValueError("unsupported adapter health status")
        for field in ("capabilities", "reason_codes"):
            values = getattr(self, field)
            if isinstance(values, str) or not isinstance(values, (tuple, list)):
                raise TypeError("{} must be a sequence".format(field))
            normalized = tuple(_identifier(item, field) for item in values)
            if len(normalized) > 32 or len(normalized) != len(set(normalized)):
                raise ValueError("{} must contain at most 32 unique identifiers".format(field))
            object.__setattr__(self, field, normalized)

    def as_dict(self):
        return {
            "adapter_id": self.adapter_id, "adapter_version": self.adapter_version,
            "observed_at": self.observed_at, "status": self.status,
            "capabilities": list(self.capabilities),
            "reason_codes": list(self.reason_codes),
        }


@dataclass(frozen=True)
class HealthDiagnostic:
    """A host-reported health snapshot plus its independently evaluated freshness."""

    snapshot: AdapterHealthSnapshot
    freshness: str

    def __post_init__(self):
        if not isinstance(self.snapshot, AdapterHealthSnapshot):
            raise TypeError("snapshot must be AdapterHealthSnapshot")
        if self.freshness not in ("fresh", "stale", "future"):
            raise ValueError("unsupported health freshness")

    def as_dict(self):
        return {"health": self.snapshot.as_dict(), "freshness": self.freshness}


@dataclass(frozen=True)
class DiagnosticsReport:
    """Immutable summary over explicitly supplied telemetry and health records."""

    generated_at: str
    event_count: int
    metric_count: int
    health: tuple

    def __post_init__(self):
        object.__setattr__(self, "generated_at", _timestamp(self.generated_at, "generated_at"))
        for field in ("event_count", "metric_count"):
            value = getattr(self, field)
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise ValueError("{} must be a non-negative integer".format(field))
        items = tuple(self.health)
        if any(not isinstance(item, HealthDiagnostic) for item in items):
            raise TypeError("health must contain HealthDiagnostic records")
        object.__setattr__(self, "health", items)

    def as_dict(self):
        counts = {status: 0 for status in _HEALTH_STATUSES}
        freshness = {"fresh": 0, "stale": 0, "future": 0}
        for item in self.health:
            counts[item.snapshot.status] += 1
            freshness[item.freshness] += 1
        return {
            "generated_at": self.generated_at,
            "event_count": self.event_count,
            "metric_count": self.metric_count,
            "health_count": len(self.health),
            "health_status_counts": counts,
            "health_freshness_counts": freshness,
            "health": [item.as_dict() for item in self.health],
        }


class MemoryTelemetrySink:
    """Bounded in-memory sink for tests and explicitly configured single-process hosts."""

    def __init__(self, max_records=1000):
        if isinstance(max_records, bool) or not isinstance(max_records, int) or not 1 <= max_records <= 10000:
            raise ValueError("max_records must be an integer from 1 to 10000")
        self.max_records = max_records
        self._events = []
        self._metrics = []
        self._health = {}

    def record_event(self, event):
        if not isinstance(event, TelemetryEvent):
            raise TypeError("event must be TelemetryEvent")
        self._events.append(event)
        del self._events[:-self.max_records]
        return event

    def record_metric(self, descriptor, value, timestamp, labels=None):
        if not isinstance(descriptor, MetricDescriptor):
            raise TypeError("descriptor must be MetricDescriptor")
        labels = {} if labels is None else labels
        if not isinstance(labels, dict):
            raise TypeError("labels must be a dictionary")
        if set(labels) != set(descriptor.label_keys):
            raise ValueError("metric labels must exactly match descriptor label_keys")
        if len(labels) > 5:
            raise ValueError("metric observations may contain at most five labels")
        normalized = tuple(sorted(labels.items()))
        observation = MetricObservation(
            metric_name=descriptor.name, kind=descriptor.kind, unit=descriptor.unit,
            value=value, timestamp=timestamp, labels=normalized,
        )
        self._metrics.append(observation)
        del self._metrics[:-self.max_records]
        return observation

    def set_adapter_health(self, snapshot):
        if not isinstance(snapshot, AdapterHealthSnapshot):
            raise TypeError("snapshot must be AdapterHealthSnapshot")
        self._health[snapshot.adapter_id] = snapshot
        if len(self._health) > self.max_records:
            oldest = min(self._health, key=lambda key: self._health[key].observed_at)
            del self._health[oldest]
        return snapshot

    def snapshot(self):
        """Return immutable tuples in a detached snapshot."""
        return {
            "events": tuple(self._events),
            "metrics": tuple(self._metrics),
            "health": tuple(self._health[key] for key in sorted(self._health)),
        }


def build_diagnostics_report(
    events, metrics, health, generated_at, max_health_age_seconds=300,
):
    """Summarize caller-supplied records and label host health freshness.

    No adapter is contacted. Future-dated health observations are surfaced as
    'future' rather than silently treated as fresh.
    """
    if isinstance(max_health_age_seconds, bool) or not isinstance(max_health_age_seconds, int) or max_health_age_seconds < 0:
        raise ValueError("max_health_age_seconds must be a non-negative integer")
    now_text = _timestamp(generated_at, "generated_at")
    now = datetime.fromisoformat(now_text.replace("Z", "+00:00")).astimezone(timezone.utc)
    event_items, metric_items, health_items = tuple(events), tuple(metrics), tuple(health)
    if any(not isinstance(item, TelemetryEvent) for item in event_items):
        raise TypeError("events must contain TelemetryEvent records")
    if any(not isinstance(item, MetricObservation) for item in metric_items):
        raise TypeError("metrics must contain MetricObservation records")
    if any(not isinstance(item, AdapterHealthSnapshot) for item in health_items):
        raise TypeError("health must contain AdapterHealthSnapshot records")
    diagnostics = []
    for snapshot in sorted(health_items, key=lambda item: item.adapter_id):
        observed = datetime.fromisoformat(
            snapshot.observed_at.replace("Z", "+00:00")
        ).astimezone(timezone.utc)
        age = (now - observed).total_seconds()
        freshness = "future" if age < 0 else (
            "stale" if age > max_health_age_seconds else "fresh"
        )
        diagnostics.append(HealthDiagnostic(snapshot, freshness))
    return DiagnosticsReport(
        generated_at=now_text, event_count=len(event_items),
        metric_count=len(metric_items), health=tuple(diagnostics),
    )


__all__ = [
    "TELEMETRY_SCHEMA_VERSION", "TelemetryEvent", "MetricDescriptor",
    "MetricObservation", "AdapterHealthSnapshot", "HealthDiagnostic",
    "DiagnosticsReport", "MemoryTelemetrySink", "build_diagnostics_report",
]
