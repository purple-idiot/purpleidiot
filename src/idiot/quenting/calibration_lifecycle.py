"""Versioned calibration lifecycle, review, rollback and drift analysis.

All records are provider-neutral. This module manages caller-supplied evidence;
it does not calibrate hardware or certify physical accuracy.
"""
import hashlib
import json
import math
from dataclasses import dataclass
from datetime import datetime

from .characterization import CalibrationRecord, CalibrationSet

CALIBRATION_LIFECYCLE_SCHEMA_VERSION = "1.0"


def _time(value, field="timestamp_utc"):
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (AttributeError, TypeError, ValueError) as exc:
        raise ValueError("{} must be ISO 8601".format(field)) from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("{} must include a timezone".format(field))
    return parsed


def _required(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("{} must be a non-empty string".format(field))
    return value


class _FrozenDict(dict):
    """JSON-compatible dictionary that rejects mutation."""
    def __init__(self, value):
        dict.__init__(self, ((key, _freeze(item)) for key, item in value.items()))

    def _immutable(self, *args, **kwargs):
        raise TypeError("calibration revision snapshots are immutable")

    __setitem__ = __delitem__ = clear = pop = popitem = setdefault = update = _immutable


class _FrozenList(list):
    """JSON-compatible list that rejects mutation."""
    def __init__(self, value):
        list.__init__(self, (_freeze(item) for item in value))

    def _immutable(self, *args, **kwargs):
        raise TypeError("calibration revision snapshots are immutable")

    __setitem__ = __delitem__ = append = clear = extend = insert = pop = remove = reverse = sort = _immutable


def _freeze(value):
    if isinstance(value, dict):
        return _FrozenDict(value)
    if isinstance(value, list):
        return _FrozenList(value)
    return value


def _canonical_digest(payload):
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"),
                         ensure_ascii=False, allow_nan=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


@dataclass(frozen=True)
class CalibrationRevision:
    """Immutable snapshot with a content-derived revision identifier."""
    revision_id: str
    revision_number: int
    parent_revision_id: object
    created_at_utc: str
    created_by: str
    reason: str
    calibration_set: dict
    rollback_of_revision_id: object = None

    def __post_init__(self):
        _required(self.revision_id, "revision_id")
        _required(self.created_by, "created_by")
        _required(self.reason, "reason")
        _time(self.created_at_utc)
        if isinstance(self.revision_number, bool) or not isinstance(self.revision_number, int) or self.revision_number < 1:
            raise ValueError("revision_number must be a positive integer")
        restored = CalibrationSet.from_dict(self.calibration_set)
        object.__setattr__(self, "calibration_set", _freeze(restored.as_dict()))
        expected = _canonical_digest({
            "schema_version": CALIBRATION_LIFECYCLE_SCHEMA_VERSION,
            "revision_number": self.revision_number,
            "parent_revision_id": self.parent_revision_id,
            "created_at_utc": self.created_at_utc,
            "created_by": self.created_by,
            "reason": self.reason,
            "calibration_set": restored.as_dict(),
            "rollback_of_revision_id": self.rollback_of_revision_id,
        })
        if self.revision_id != expected:
            raise ValueError("revision_id does not match revision content")

    def as_dict(self):
        return {
            "revision_id": self.revision_id,
            "revision_number": self.revision_number,
            "parent_revision_id": self.parent_revision_id,
            "created_at_utc": self.created_at_utc,
            "created_by": self.created_by,
            "reason": self.reason,
            "calibration_set": CalibrationSet.from_dict(self.calibration_set).as_dict(),
            "rollback_of_revision_id": self.rollback_of_revision_id,
        }


@dataclass(frozen=True)
class CalibrationApproval:
    revision_id: str
    approver: str
    decision: str
    timestamp_utc: str
    comment: str = ""

    def __post_init__(self):
        _required(self.revision_id, "revision_id")
        _required(self.approver, "approver")
        if self.decision not in ("approved", "rejected"):
            raise ValueError("decision must be approved or rejected")
        if not isinstance(self.comment, str):
            raise ValueError("comment must be a string")
        _time(self.timestamp_utc)

    def as_dict(self):
        return {"revision_id": self.revision_id, "approver": self.approver,
                "decision": self.decision, "timestamp_utc": self.timestamp_utc,
                "comment": self.comment}


@dataclass(frozen=True)
class CalibrationDifference:
    parameter: str
    baseline_value: float
    candidate_value: float
    unit: str
    value_delta: float
    uncertainty_delta: float

    def as_dict(self):
        return dict(self.__dict__)


@dataclass(frozen=True)
class CalibrationDriftAlert:
    parameter: str
    baseline_value: float
    candidate_value: float
    unit: str
    drift_percent: float
    threshold_percent: float
    baseline_revision_id: str
    candidate_revision_id: str

    def as_dict(self):
        return dict(self.__dict__)


class CalibrationLifecycle:
    """Append-only revision history with explicit approval and activation.

    A revision is never edited or deleted. Rollback creates a new revision
    whose content is copied from a prior snapshot and whose ancestry records
    the rollback target.
    """
    def __init__(self):
        self._revisions = []
        self._approvals = []
        self._active_revision_id = None

    @property
    def active_revision_id(self):
        return self._active_revision_id

    def revisions(self):
        return tuple(self._revisions)

    def approvals(self):
        return tuple(self._approvals)

    def get_revision(self, revision_id):
        for revision in self._revisions:
            if revision.revision_id == revision_id:
                return revision
        raise KeyError("unknown calibration revision")

    def create_revision(self, calibration_set, created_by, reason,
                        timestamp_utc, parent_revision_id=None):
        if isinstance(calibration_set, CalibrationSet):
            snapshot = calibration_set.as_dict()
        elif isinstance(calibration_set, dict):
            snapshot = CalibrationSet.from_dict(calibration_set).as_dict()
        else:
            raise TypeError("calibration_set must be CalibrationSet or serialized payload")
        _required(created_by, "created_by")
        _required(reason, "reason")
        _time(timestamp_utc)
        if parent_revision_id is None:
            parent_revision_id = self._active_revision_id
        if parent_revision_id is not None:
            self.get_revision(parent_revision_id)
        number = len(self._revisions) + 1
        body = {
            "schema_version": CALIBRATION_LIFECYCLE_SCHEMA_VERSION,
            "revision_number": number,
            "parent_revision_id": parent_revision_id,
            "created_at_utc": timestamp_utc,
            "created_by": created_by,
            "reason": reason,
            "calibration_set": snapshot,
            "rollback_of_revision_id": None,
        }
        revision = CalibrationRevision(
            revision_id=_canonical_digest(body), revision_number=number,
            parent_revision_id=parent_revision_id, created_at_utc=timestamp_utc,
            created_by=created_by, reason=reason, calibration_set=snapshot)
        self._revisions.append(revision)
        return revision

    def approve(self, revision_id, approver, timestamp_utc, comment=""):
        self.get_revision(revision_id)
        approval = CalibrationApproval(revision_id, approver, "approved",
                                       timestamp_utc, comment)
        self._approvals.append(approval)
        return approval

    def reject(self, revision_id, approver, timestamp_utc, comment=""):
        self.get_revision(revision_id)
        approval = CalibrationApproval(revision_id, approver, "rejected",
                                       timestamp_utc, comment)
        self._approvals.append(approval)
        return approval

    def activate(self, revision_id):
        self.get_revision(revision_id)
        decisions = [a for a in self._approvals if a.revision_id == revision_id]
        if not decisions or decisions[-1].decision != "approved":
            raise ValueError("revision requires a latest approved decision before activation")
        self._active_revision_id = revision_id
        return self.get_revision(revision_id)

    def rollback(self, target_revision_id, created_by, reason, timestamp_utc):
        target = self.get_revision(target_revision_id)
        decisions = [a for a in self._approvals if a.revision_id == target_revision_id]
        if not decisions or decisions[-1].decision != "approved":
            raise ValueError("rollback target must have a latest approved decision")
        snapshot = CalibrationSet.from_dict(target.calibration_set)
        number = len(self._revisions) + 1
        body = {
            "schema_version": CALIBRATION_LIFECYCLE_SCHEMA_VERSION,
            "revision_number": number,
            "parent_revision_id": self._active_revision_id,
            "created_at_utc": timestamp_utc,
            "created_by": created_by,
            "reason": reason,
            "calibration_set": snapshot.as_dict(),
            "rollback_of_revision_id": target_revision_id,
        }
        _time(timestamp_utc)
        _required(created_by, "created_by")
        _required(reason, "reason")
        revision = CalibrationRevision(
            revision_id=_canonical_digest(body), revision_number=number,
            parent_revision_id=self._active_revision_id,
            created_at_utc=timestamp_utc, created_by=created_by,
            reason=reason, calibration_set=snapshot.as_dict(),
            rollback_of_revision_id=target_revision_id)
        self._revisions.append(revision)
        return revision

    def compare(self, baseline_revision_id, candidate_revision_id):
        baseline = self._latest_by_parameter(self.get_revision(baseline_revision_id))
        candidate = self._latest_by_parameter(self.get_revision(candidate_revision_id))
        differences = []
        for name in sorted(set(baseline) & set(candidate)):
            left, right = baseline[name], candidate[name]
            if left.unit != right.unit:
                continue
            differences.append(CalibrationDifference(
                name, left.value, right.value, left.unit,
                right.value - left.value, right.uncertainty - left.uncertainty))
        return tuple(differences)

    def drift_alerts(self, baseline_revision_id, candidate_revision_id,
                     thresholds_percent):
        if not isinstance(thresholds_percent, dict) or not thresholds_percent:
            raise ValueError("thresholds_percent must be a non-empty mapping")
        for name, threshold in thresholds_percent.items():
            _required(name, "threshold parameter")
            if (isinstance(threshold, bool) or not isinstance(threshold, (int, float))
                    or not math.isfinite(threshold) or threshold < 0):
                raise ValueError("drift thresholds must be finite and non-negative")
        baseline_revision = self.get_revision(baseline_revision_id)
        candidate_revision = self.get_revision(candidate_revision_id)
        baseline = self._latest_by_parameter(baseline_revision)
        candidate = self._latest_by_parameter(candidate_revision)
        alerts = []
        for name, threshold in sorted(thresholds_percent.items()):
            if name not in baseline or name not in candidate:
                continue
            left, right = baseline[name], candidate[name]
            if left.unit != right.unit:
                continue
            drift = abs(right.value - left.value) / abs(left.value) * 100.0
            if drift > threshold:
                alerts.append(CalibrationDriftAlert(
                    name, left.value, right.value, left.unit, drift, float(threshold),
                    baseline_revision_id, candidate_revision_id))
        return tuple(alerts)

    @staticmethod
    def _latest_by_parameter(revision):
        records = CalibrationSet.from_dict(revision.calibration_set).records()
        latest = {}
        for record in records:
            current = latest.get(record.parameter)
            if current is None or _time(record.timestamp_utc) > _time(current.timestamp_utc):
                latest[record.parameter] = record
        return latest

    def as_dict(self):
        return {
            "schema_version": CALIBRATION_LIFECYCLE_SCHEMA_VERSION,
            "revisions": [item.as_dict() for item in self._revisions],
            "approvals": [item.as_dict() for item in self._approvals],
            "active_revision_id": self._active_revision_id,
        }
