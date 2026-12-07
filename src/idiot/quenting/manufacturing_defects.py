"""Controlled defect taxonomy and append-only failure-analysis records.

This is a provider-neutral quality evidence ledger. It records caller-supplied
nonconformances, observations, containment and corrective-action references; it
does not determine root cause, authenticate evidence or authorize disposition.
"""
import hashlib
import json
from dataclasses import dataclass
from datetime import datetime

DEFECT_ANALYSIS_SCHEMA_VERSION = 1
_SEVERITIES = frozenset(("observation", "minor", "major", "critical"))
_EVIDENCE_CLASSES = frozenset((
    "measured", "user_measurement", "hardware_observation",
    "published_reference", "synthetic", "simulated", "unspecified",
))
_OBSERVATION_TYPES = frozenset((
    "visual", "electrical", "dimensional", "materials", "process",
    "microscopy", "spectroscopy", "other",
))
_ACTION_TYPES = frozenset(("corrective", "preventive"))


def _text(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("{} must be a non-empty string".format(field))
    return value.strip()


def _timestamp(value, field):
    value = _text(value, field)
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("{} must be an ISO-8601 timestamp".format(field)) from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("{} must include a timezone".format(field))
    return value


def _json(value, field):
    try:
        return json.loads(json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False))
    except (TypeError, ValueError) as exc:
        raise ValueError("{} must contain finite JSON-compatible values".format(field)) from exc


def _metadata(value):
    value = {} if value is None else value
    if not isinstance(value, dict):
        raise ValueError("metadata must be an object")
    return _json(value, "metadata")


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def _digest(value):
    return hashlib.sha256(_canonical(value).encode("utf-8")).hexdigest()


def _classification(value):
    value = _text(value, "evidence_classification")
    if value not in _EVIDENCE_CLASSES:
        raise ValueError("unsupported evidence_classification")
    return value


@dataclass(frozen=True)
class DefectCategory:
    category_id: str
    code: str
    name: str
    description: str
    severity: str
    parent_category_id: object = None
    metadata_json: str = "{}"

    @classmethod
    def create(cls, category_id, code, name, description, severity,
               parent_category_id=None, metadata=None):
        category_id = _text(category_id, "category_id")
        code = _text(code, "code").upper()
        name = _text(name, "name")
        description = _text(description, "description")
        if severity not in _SEVERITIES:
            raise ValueError("unsupported defect severity")
        if parent_category_id is not None:
            parent_category_id = _text(parent_category_id, "parent_category_id")
            if parent_category_id == category_id:
                raise ValueError("category cannot be its own parent")
        return cls(category_id, code, name, description, severity,
                   parent_category_id, _canonical(_metadata(metadata)))

    @property
    def metadata(self):
        return json.loads(self.metadata_json)

    def as_dict(self):
        return {
            "category_id": self.category_id, "code": self.code,
            "name": self.name, "description": self.description,
            "severity": self.severity, "parent_category_id": self.parent_category_id,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, value):
        expected = {"category_id", "code", "name", "description", "severity",
                    "parent_category_id", "metadata"}
        if not isinstance(value, dict) or set(value) != expected:
            raise ValueError("defect category fields do not match schema")
        return cls.create(value["category_id"], value["code"], value["name"],
                          value["description"], value["severity"],
                          value["parent_category_id"], value["metadata"])


@dataclass(frozen=True)
class NonconformanceRecord:
    nonconformance_id: str
    category_id: str
    subject_reference: str
    description: str
    detected_at_utc: str
    detected_by: str
    source_reference: str
    evidence_classification: str
    process_execution_reference: object = None
    metadata_json: str = "{}"

    @classmethod
    def create(cls, nonconformance_id, category_id, subject_reference, description,
               detected_at_utc, detected_by, source_reference,
               evidence_classification="unspecified",
               process_execution_reference=None, metadata=None):
        optional = (None if process_execution_reference is None else
                    _text(process_execution_reference, "process_execution_reference"))
        return cls(
            _text(nonconformance_id, "nonconformance_id"),
            _text(category_id, "category_id"),
            _text(subject_reference, "subject_reference"),
            _text(description, "description"),
            _timestamp(detected_at_utc, "detected_at_utc"),
            _text(detected_by, "detected_by"),
            _text(source_reference, "source_reference"),
            _classification(evidence_classification), optional,
            _canonical(_metadata(metadata)),
        )

    @property
    def metadata(self):
        return json.loads(self.metadata_json)

    def as_dict(self):
        return {
            "nonconformance_id": self.nonconformance_id,
            "category_id": self.category_id, "subject_reference": self.subject_reference,
            "description": self.description, "detected_at_utc": self.detected_at_utc,
            "detected_by": self.detected_by, "source_reference": self.source_reference,
            "evidence_classification": self.evidence_classification,
            "process_execution_reference": self.process_execution_reference,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, value):
        expected = {"nonconformance_id", "category_id", "subject_reference",
                    "description", "detected_at_utc", "detected_by", "source_reference",
                    "evidence_classification", "process_execution_reference", "metadata"}
        if not isinstance(value, dict) or set(value) != expected:
            raise ValueError("nonconformance fields do not match schema")
        return cls.create(
            value["nonconformance_id"], value["category_id"], value["subject_reference"],
            value["description"], value["detected_at_utc"], value["detected_by"],
            value["source_reference"], value["evidence_classification"],
            value["process_execution_reference"], value["metadata"],
        )


@dataclass(frozen=True)
class FailureAnalysisObservation:
    observation_id: str
    nonconformance_id: str
    observation_type: str
    finding: str
    observed_at_utc: str
    analyst: str
    source_reference: str
    evidence_classification: str
    evidence_references: tuple = ()
    metadata_json: str = "{}"

    @classmethod
    def create(cls, observation_id, nonconformance_id, observation_type, finding,
               observed_at_utc, analyst, source_reference,
               evidence_classification="unspecified", evidence_references=(), metadata=None):
        if observation_type not in _OBSERVATION_TYPES:
            raise ValueError("unsupported observation_type")
        if not isinstance(evidence_references, (list, tuple)):
            raise ValueError("evidence_references must be an array")
        refs = tuple(_text(item, "evidence_reference") for item in evidence_references)
        if len(set(refs)) != len(refs):
            raise ValueError("evidence_references must be unique")
        return cls(
            _text(observation_id, "observation_id"),
            _text(nonconformance_id, "nonconformance_id"),
            observation_type, _text(finding, "finding"),
            _timestamp(observed_at_utc, "observed_at_utc"),
            _text(analyst, "analyst"), _text(source_reference, "source_reference"),
            _classification(evidence_classification), refs,
            _canonical(_metadata(metadata)),
        )

    @property
    def metadata(self):
        return json.loads(self.metadata_json)

    def as_dict(self):
        return {
            "observation_id": self.observation_id,
            "nonconformance_id": self.nonconformance_id,
            "observation_type": self.observation_type, "finding": self.finding,
            "observed_at_utc": self.observed_at_utc, "analyst": self.analyst,
            "source_reference": self.source_reference,
            "evidence_classification": self.evidence_classification,
            "evidence_references": list(self.evidence_references),
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, value):
        expected = {"observation_id", "nonconformance_id", "observation_type", "finding",
                    "observed_at_utc", "analyst", "source_reference",
                    "evidence_classification", "evidence_references", "metadata"}
        if not isinstance(value, dict) or set(value) != expected:
            raise ValueError("failure-analysis observation fields do not match schema")
        return cls.create(
            value["observation_id"], value["nonconformance_id"], value["observation_type"],
            value["finding"], value["observed_at_utc"], value["analyst"],
            value["source_reference"], value["evidence_classification"],
            value["evidence_references"], value["metadata"],
        )


@dataclass(frozen=True)
class ContainmentAction:
    containment_id: str
    nonconformance_id: str
    action: str
    owner: str
    opened_at_utc: str
    source_reference: str
    affected_subject_references: tuple = ()
    completed_at_utc: object = None
    metadata_json: str = "{}"

    @classmethod
    def create(cls, containment_id, nonconformance_id, action, owner, opened_at_utc,
               source_reference, affected_subject_references=(), completed_at_utc=None,
               metadata=None):
        if not isinstance(affected_subject_references, (list, tuple)):
            raise ValueError("affected_subject_references must be an array")
        refs = tuple(_text(item, "affected_subject_reference") for item in affected_subject_references)
        if len(set(refs)) != len(refs):
            raise ValueError("affected subject references must be unique")
        opened = _timestamp(opened_at_utc, "opened_at_utc")
        completed = None if completed_at_utc is None else _timestamp(completed_at_utc, "completed_at_utc")
        if completed is not None and datetime.fromisoformat(completed.replace("Z", "+00:00")) < datetime.fromisoformat(opened.replace("Z", "+00:00")):
            raise ValueError("completed_at_utc cannot precede opened_at_utc")
        return cls(
            _text(containment_id, "containment_id"),
            _text(nonconformance_id, "nonconformance_id"),
            _text(action, "action"), _text(owner, "owner"), opened,
            _text(source_reference, "source_reference"), refs, completed,
            _canonical(_metadata(metadata)),
        )

    @property
    def metadata(self):
        return json.loads(self.metadata_json)

    def as_dict(self):
        return {
            "containment_id": self.containment_id,
            "nonconformance_id": self.nonconformance_id, "action": self.action,
            "owner": self.owner, "opened_at_utc": self.opened_at_utc,
            "source_reference": self.source_reference,
            "affected_subject_references": list(self.affected_subject_references),
            "completed_at_utc": self.completed_at_utc, "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, value):
        expected = {"containment_id", "nonconformance_id", "action", "owner",
                    "opened_at_utc", "source_reference", "affected_subject_references",
                    "completed_at_utc", "metadata"}
        if not isinstance(value, dict) or set(value) != expected:
            raise ValueError("containment action fields do not match schema")
        return cls.create(
            value["containment_id"], value["nonconformance_id"], value["action"],
            value["owner"], value["opened_at_utc"], value["source_reference"],
            value["affected_subject_references"], value["completed_at_utc"],
            value["metadata"],
        )


@dataclass(frozen=True)
class CorrectiveActionReference:
    action_reference_id: str
    nonconformance_id: str
    action_type: str
    external_reference: str
    description: str
    owner: str
    recorded_at_utc: str
    source_reference: str
    metadata_json: str = "{}"

    @classmethod
    def create(cls, action_reference_id, nonconformance_id, action_type,
               external_reference, description, owner, recorded_at_utc,
               source_reference, metadata=None):
        if action_type not in _ACTION_TYPES:
            raise ValueError("action_type must be corrective or preventive")
        return cls(
            _text(action_reference_id, "action_reference_id"),
            _text(nonconformance_id, "nonconformance_id"), action_type,
            _text(external_reference, "external_reference"),
            _text(description, "description"), _text(owner, "owner"),
            _timestamp(recorded_at_utc, "recorded_at_utc"),
            _text(source_reference, "source_reference"),
            _canonical(_metadata(metadata)),
        )

    @property
    def metadata(self):
        return json.loads(self.metadata_json)

    def as_dict(self):
        return {
            "action_reference_id": self.action_reference_id,
            "nonconformance_id": self.nonconformance_id, "action_type": self.action_type,
            "external_reference": self.external_reference, "description": self.description,
            "owner": self.owner, "recorded_at_utc": self.recorded_at_utc,
            "source_reference": self.source_reference, "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, value):
        expected = {"action_reference_id", "nonconformance_id", "action_type",
                    "external_reference", "description", "owner", "recorded_at_utc",
                    "source_reference", "metadata"}
        if not isinstance(value, dict) or set(value) != expected:
            raise ValueError("corrective action reference fields do not match schema")
        return cls.create(
            value["action_reference_id"], value["nonconformance_id"], value["action_type"],
            value["external_reference"], value["description"], value["owner"],
            value["recorded_at_utc"], value["source_reference"], value["metadata"],
        )


@dataclass(frozen=True)
class DefectAnalysisReport:
    valid: bool
    category_count: int
    nonconformance_count: int
    observation_count: int
    containment_count: int
    corrective_action_reference_count: int
    issues: tuple

    def as_dict(self):
        return {
            "valid": self.valid, "category_count": self.category_count,
            "nonconformance_count": self.nonconformance_count,
            "observation_count": self.observation_count,
            "containment_count": self.containment_count,
            "corrective_action_reference_count": self.corrective_action_reference_count,
            "issues": list(self.issues),
        }


class DefectAnalysisLedger:
    """Append-only defect taxonomy and failure-analysis evidence ledger."""

    def __init__(self):
        self._categories = {}
        self._nonconformances = {}
        self._observations = {}
        self._containments = {}
        self._actions = {}

    def categories(self):
        return tuple(self._categories.values())

    def nonconformances(self):
        return tuple(self._nonconformances.values())

    def observations(self, nonconformance_id=None):
        values = tuple(self._observations.values())
        return values if nonconformance_id is None else tuple(
            item for item in values if item.nonconformance_id == nonconformance_id
        )

    def containments(self, nonconformance_id=None):
        values = tuple(self._containments.values())
        return values if nonconformance_id is None else tuple(
            item for item in values if item.nonconformance_id == nonconformance_id
        )

    def corrective_actions(self, nonconformance_id=None):
        values = tuple(self._actions.values())
        return values if nonconformance_id is None else tuple(
            item for item in values if item.nonconformance_id == nonconformance_id
        )

    def add_category(self, category):
        if not isinstance(category, DefectCategory):
            raise TypeError("category must be a DefectCategory")
        if category.category_id in self._categories:
            raise ValueError("category_id already exists")
        if any(item.code == category.code for item in self._categories.values()):
            raise ValueError("defect category code already exists")
        if category.parent_category_id is not None and category.parent_category_id not in self._categories:
            raise ValueError("parent defect category must be registered first")
        self._categories[category.category_id] = category
        return category

    def record_nonconformance(self, record):
        if not isinstance(record, NonconformanceRecord):
            raise TypeError("record must be a NonconformanceRecord")
        if record.nonconformance_id in self._nonconformances:
            raise ValueError("nonconformance_id already exists")
        if record.category_id not in self._categories:
            raise ValueError("nonconformance references an unknown defect category")
        self._nonconformances[record.nonconformance_id] = record
        return record

    def add_observation(self, observation):
        if not isinstance(observation, FailureAnalysisObservation):
            raise TypeError("observation must be a FailureAnalysisObservation")
        if observation.observation_id in self._observations:
            raise ValueError("observation_id already exists")
        if observation.nonconformance_id not in self._nonconformances:
            raise ValueError("observation references an unknown nonconformance")
        self._observations[observation.observation_id] = observation
        return observation

    def add_containment(self, containment):
        if not isinstance(containment, ContainmentAction):
            raise TypeError("containment must be a ContainmentAction")
        if containment.containment_id in self._containments:
            raise ValueError("containment_id already exists")
        if containment.nonconformance_id not in self._nonconformances:
            raise ValueError("containment references an unknown nonconformance")
        self._containments[containment.containment_id] = containment
        return containment

    def add_corrective_action(self, action):
        if not isinstance(action, CorrectiveActionReference):
            raise TypeError("action must be a CorrectiveActionReference")
        if action.action_reference_id in self._actions:
            raise ValueError("action_reference_id already exists")
        if action.nonconformance_id not in self._nonconformances:
            raise ValueError("corrective action references an unknown nonconformance")
        self._actions[action.action_reference_id] = action
        return action

    def validate(self):
        issues = []
        codes = [item.code for item in self._categories.values()]
        if len(codes) != len(set(codes)):
            issues.append("duplicate defect category codes")
        for item in self._categories.values():
            if item.parent_category_id is not None and item.parent_category_id not in self._categories:
                issues.append("unknown parent category: {}".format(item.category_id))
        for collection, label in (
            (self._observations.values(), "observation"),
            (self._containments.values(), "containment"),
            (self._actions.values(), "corrective action"),
        ):
            for item in collection:
                if item.nonconformance_id not in self._nonconformances:
                    issues.append("{} has unknown nonconformance: {}".format(label, item.nonconformance_id))
        return DefectAnalysisReport(
            not issues, len(self._categories), len(self._nonconformances),
            len(self._observations), len(self._containments), len(self._actions),
            tuple(issues),
        )

    def _payload(self):
        return {
            "schema_version": DEFECT_ANALYSIS_SCHEMA_VERSION,
            "categories": [item.as_dict() for item in self._categories.values()],
            "nonconformances": [item.as_dict() for item in self._nonconformances.values()],
            "observations": [item.as_dict() for item in self._observations.values()],
            "containments": [item.as_dict() for item in self._containments.values()],
            "corrective_actions": [item.as_dict() for item in self._actions.values()],
        }

    def export_json(self):
        payload = self._payload()
        return _canonical({"payload": payload, "sha256": _digest(payload)})

    @classmethod
    def restore_json(cls, serialized):
        try:
            envelope = json.loads(serialized)
        except (TypeError, ValueError) as exc:
            raise ValueError("serialized defect analysis data must be valid JSON") from exc
        if not isinstance(envelope, dict) or set(envelope) != {"payload", "sha256"}:
            raise ValueError("defect analysis envelope fields do not match schema")
        payload = envelope["payload"]
        if not isinstance(payload, dict) or set(payload) != {
            "schema_version", "categories", "nonconformances", "observations",
            "containments", "corrective_actions",
        }:
            raise ValueError("defect analysis payload fields do not match schema")
        if payload["schema_version"] != DEFECT_ANALYSIS_SCHEMA_VERSION:
            raise ValueError("unsupported defect analysis schema version")
        if _digest(payload) != envelope["sha256"]:
            raise ValueError("defect analysis SHA-256 digest mismatch")
        ledger = cls()
        for value in payload["categories"]:
            ledger.add_category(DefectCategory.from_dict(value))
        for value in payload["nonconformances"]:
            ledger.record_nonconformance(NonconformanceRecord.from_dict(value))
        for value in payload["observations"]:
            ledger.add_observation(FailureAnalysisObservation.from_dict(value))
        for value in payload["containments"]:
            ledger.add_containment(ContainmentAction.from_dict(value))
        for value in payload["corrective_actions"]:
            ledger.add_corrective_action(CorrectiveActionReference.from_dict(value))
        report = ledger.validate()
        if not report.valid:
            raise ValueError("restored defect analysis ledger is invalid")
        return ledger
