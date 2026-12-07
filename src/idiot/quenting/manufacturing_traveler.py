"""Versioned process travelers and append-only operator evidence records.

This module is a provider-neutral evidence ledger. It does not dispatch equipment,
authenticate identities, approve production, or replace an MES.
"""
import hashlib
import json
import re
from dataclasses import dataclass


PROCESS_TRAVELER_SCHEMA_VERSION = 1
_PROCESS_STATUSES = frozenset(("completed", "failed", "deviation", "skipped", "rework"))
_EVIDENCE_CLASSES = frozenset((
    "measured", "user_measurement", "published_reference",
    "synthetic", "simulated", "unspecified",
))


def _text(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("{} must be a non-empty string".format(field))
    return value.strip()


def _utc(value, field):
    value = _text(value, field)
    from datetime import datetime
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("{} must be an ISO-8601 timestamp".format(field)) from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("{} must include a timezone".format(field))
    return value


def _classification(value):
    value = _text(value, "evidence_classification")
    if value not in _EVIDENCE_CLASSES:
        raise ValueError("unsupported evidence classification: {}".format(value))
    return value


def _json_value(value, field):
    try:
        return json.loads(json.dumps(value, sort_keys=True, allow_nan=False))
    except (TypeError, ValueError) as exc:
        raise ValueError("{} must contain finite JSON-compatible values".format(field)) from exc


def _metadata(value, field="metadata"):
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise ValueError("{} must be an object".format(field))
    return _json_value(value, field)


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def _digest(value):
    return hashlib.sha256(_canonical(value).encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class ProcessStepDefinition:
    step_id: str
    name: str
    sequence: int
    required_evidence_types: tuple = ()
    requires_operator: bool = True
    requires_approval: bool = False

    @classmethod
    def create(cls, step_id, name, sequence, required_evidence_types=(),
               requires_operator=True, requires_approval=False):
        step_id = _text(step_id, "step_id")
        name = _text(name, "step name")
        if isinstance(sequence, bool) or not isinstance(sequence, int) or sequence < 1:
            raise ValueError("step sequence must be a positive integer")
        if not isinstance(required_evidence_types, (list, tuple)):
            raise ValueError("required_evidence_types must be an array")
        evidence_types = tuple(_text(item, "required evidence type") for item in required_evidence_types)
        if len(set(evidence_types)) != len(evidence_types):
            raise ValueError("required evidence types must be unique")
        if not isinstance(requires_operator, bool) or not isinstance(requires_approval, bool):
            raise ValueError("step requirement flags must be booleans")
        return cls(step_id, name, sequence, evidence_types, requires_operator, requires_approval)

    def as_dict(self):
        return {
            "step_id": self.step_id, "name": self.name, "sequence": self.sequence,
            "required_evidence_types": list(self.required_evidence_types),
            "requires_operator": self.requires_operator,
            "requires_approval": self.requires_approval,
        }

    @classmethod
    def from_dict(cls, value):
        expected = {"step_id", "name", "sequence", "required_evidence_types",
                    "requires_operator", "requires_approval"}
        if not isinstance(value, dict) or set(value) != expected:
            raise ValueError("process step definition fields do not match schema")
        return cls.create(value["step_id"], value["name"], value["sequence"],
                          value["required_evidence_types"], value["requires_operator"],
                          value["requires_approval"])


@dataclass(frozen=True)
class ProcessRouteRevision:
    route_id: str
    revision: int
    effective_at_utc: str
    created_by: str
    steps: tuple
    source_reference: str = None
    evidence_classification: str = "unspecified"
    metadata: dict = None

    @classmethod
    def create(cls, route_id, revision, effective_at_utc, created_by, steps,
               source_reference=None, evidence_classification="unspecified", metadata=None):
        route_id = _text(route_id, "route_id")
        if isinstance(revision, bool) or not isinstance(revision, int) or revision < 1:
            raise ValueError("route revision must be a positive integer")
        effective_at_utc = _utc(effective_at_utc, "effective_at_utc")
        created_by = _text(created_by, "created_by")
        if not isinstance(steps, (list, tuple)) or not steps:
            raise ValueError("a process route must contain at least one step")
        normalized = tuple(
            item if isinstance(item, ProcessStepDefinition)
            else ProcessStepDefinition.from_dict(item) if isinstance(item, dict)
            else (_ for _ in ()).throw(TypeError("steps must contain ProcessStepDefinition values"))
            for item in steps
        )
        ids = [item.step_id for item in normalized]
        sequences = [item.sequence for item in normalized]
        if len(set(ids)) != len(ids) or len(set(sequences)) != len(sequences):
            raise ValueError("process step IDs and sequence numbers must be unique")
        if sorted(sequences) != list(range(1, len(sequences) + 1)):
            raise ValueError("process step sequences must be contiguous from 1")
        source_reference = None if source_reference is None else _text(source_reference, "source_reference")
        return cls(route_id, revision, effective_at_utc, created_by, normalized,
                   source_reference, _classification(evidence_classification),
                   _metadata(metadata))

    def step(self, step_id):
        for item in self.steps:
            if item.step_id == step_id:
                return item
        raise KeyError("unknown process step: {}".format(step_id))

    def as_dict(self):
        return {
            "route_id": self.route_id, "revision": self.revision,
            "effective_at_utc": self.effective_at_utc, "created_by": self.created_by,
            "steps": [item.as_dict() for item in self.steps],
            "source_reference": self.source_reference,
            "evidence_classification": self.evidence_classification,
            "metadata": self.metadata or {},
        }

    @classmethod
    def from_dict(cls, value):
        expected = {"route_id", "revision", "effective_at_utc", "created_by", "steps",
                    "source_reference", "evidence_classification", "metadata"}
        if not isinstance(value, dict) or set(value) != expected:
            raise ValueError("process route revision fields do not match schema")
        return cls.create(value["route_id"], value["revision"], value["effective_at_utc"],
                          value["created_by"], value["steps"], value["source_reference"],
                          value["evidence_classification"], value["metadata"])


@dataclass(frozen=True)
class OperatorEvidence:
    evidence_id: str
    evidence_type: str
    source_reference: str
    evidence_classification: str
    captured_at_utc: str
    captured_by: str
    sha256: str = None
    metadata: dict = None

    @classmethod
    def create(cls, evidence_id, evidence_type, source_reference,
               evidence_classification, captured_at_utc, captured_by,
               sha256=None, metadata=None):
        evidence_id = _text(evidence_id, "evidence_id")
        evidence_type = _text(evidence_type, "evidence_type")
        source_reference = _text(source_reference, "source_reference")
        captured_at_utc = _utc(captured_at_utc, "captured_at_utc")
        captured_by = _text(captured_by, "captured_by")
        if sha256 is not None:
            sha256 = _text(sha256, "sha256").lower()
            if not re.fullmatch(r"[0-9a-f]{64}", sha256):
                raise ValueError("sha256 must be a 64-character hexadecimal digest")
        return cls(evidence_id, evidence_type, source_reference,
                   _classification(evidence_classification), captured_at_utc,
                   captured_by, sha256, _metadata(metadata))

    def as_dict(self):
        return {
            "evidence_id": self.evidence_id, "evidence_type": self.evidence_type,
            "source_reference": self.source_reference,
            "evidence_classification": self.evidence_classification,
            "captured_at_utc": self.captured_at_utc, "captured_by": self.captured_by,
            "sha256": self.sha256, "metadata": self.metadata or {},
        }

    @classmethod
    def from_dict(cls, value):
        expected = {"evidence_id", "evidence_type", "source_reference",
                    "evidence_classification", "captured_at_utc", "captured_by",
                    "sha256", "metadata"}
        if not isinstance(value, dict) or set(value) != expected:
            raise ValueError("operator evidence fields do not match schema")
        return cls.create(value["evidence_id"], value["evidence_type"],
                          value["source_reference"], value["evidence_classification"],
                          value["captured_at_utc"], value["captured_by"],
                          value["sha256"], value["metadata"])


@dataclass(frozen=True)
class ProcessStepExecution:
    execution_id: str
    route_id: str
    route_revision: int
    step_id: str
    entity_id: str
    status: str
    started_at_utc: str
    completed_at_utc: str = None
    operator_id: str = None
    evidence_ids: tuple = ()
    deviation_reference: str = None
    rework_of_execution_id: str = None
    approval_reference: str = None
    source_reference: str = None
    evidence_classification: str = "unspecified"
    attributes: dict = None

    @classmethod
    def create(cls, execution_id, route_id, route_revision, step_id, entity_id,
               status, started_at_utc, completed_at_utc=None, operator_id=None,
               evidence_ids=(), deviation_reference=None, rework_of_execution_id=None,
               approval_reference=None, source_reference=None,
               evidence_classification="unspecified", attributes=None):
        execution_id = _text(execution_id, "execution_id")
        route_id = _text(route_id, "route_id")
        if isinstance(route_revision, bool) or not isinstance(route_revision, int) or route_revision < 1:
            raise ValueError("route_revision must be a positive integer")
        step_id = _text(step_id, "step_id")
        entity_id = _text(entity_id, "entity_id")
        if status not in _PROCESS_STATUSES:
            raise ValueError("unsupported process execution status")
        started_at_utc = _utc(started_at_utc, "started_at_utc")
        if completed_at_utc is not None:
            completed_at_utc = _utc(completed_at_utc, "completed_at_utc")
            from datetime import datetime
            start = datetime.fromisoformat(started_at_utc.replace("Z", "+00:00"))
            end = datetime.fromisoformat(completed_at_utc.replace("Z", "+00:00"))
            if end < start:
                raise ValueError("completed_at_utc cannot precede started_at_utc")
        operator_id = None if operator_id is None else _text(operator_id, "operator_id")
        if not isinstance(evidence_ids, (list, tuple)):
            raise ValueError("evidence_ids must be an array")
        evidence_ids = tuple(_text(item, "evidence_id") for item in evidence_ids)
        if len(set(evidence_ids)) != len(evidence_ids):
            raise ValueError("evidence_ids must be unique")
        deviation_reference = None if deviation_reference is None else _text(deviation_reference, "deviation_reference")
        rework_of_execution_id = None if rework_of_execution_id is None else _text(rework_of_execution_id, "rework_of_execution_id")
        approval_reference = None if approval_reference is None else _text(approval_reference, "approval_reference")
        source_reference = None if source_reference is None else _text(source_reference, "source_reference")
        if status in ("deviation", "skipped") and deviation_reference is None:
            raise ValueError("deviation and skipped executions require a deviation_reference")
        if status == "rework" and rework_of_execution_id is None:
            raise ValueError("rework execution requires rework_of_execution_id")
        if status != "rework" and rework_of_execution_id is not None:
            raise ValueError("rework_of_execution_id is only valid for rework executions")
        return cls(execution_id, route_id, route_revision, step_id, entity_id, status,
                   started_at_utc, completed_at_utc, operator_id, evidence_ids,
                   deviation_reference, rework_of_execution_id, approval_reference,
                   source_reference, _classification(evidence_classification),
                   _metadata(attributes, "attributes"))

    def as_dict(self):
        return {
            "execution_id": self.execution_id, "route_id": self.route_id,
            "route_revision": self.route_revision, "step_id": self.step_id,
            "entity_id": self.entity_id, "status": self.status,
            "started_at_utc": self.started_at_utc, "completed_at_utc": self.completed_at_utc,
            "operator_id": self.operator_id, "evidence_ids": list(self.evidence_ids),
            "deviation_reference": self.deviation_reference,
            "rework_of_execution_id": self.rework_of_execution_id,
            "approval_reference": self.approval_reference,
            "source_reference": self.source_reference,
            "evidence_classification": self.evidence_classification,
            "attributes": self.attributes or {},
        }

    @classmethod
    def from_dict(cls, value):
        expected = {"execution_id", "route_id", "route_revision", "step_id", "entity_id",
                    "status", "started_at_utc", "completed_at_utc", "operator_id",
                    "evidence_ids", "deviation_reference", "rework_of_execution_id",
                    "approval_reference", "source_reference", "evidence_classification",
                    "attributes"}
        if not isinstance(value, dict) or set(value) != expected:
            raise ValueError("process step execution fields do not match schema")
        return cls.create(
            value["execution_id"], value["route_id"], value["route_revision"],
            value["step_id"], value["entity_id"], value["status"],
            value["started_at_utc"], value["completed_at_utc"], value["operator_id"],
            value["evidence_ids"], value["deviation_reference"],
            value["rework_of_execution_id"], value["approval_reference"],
            value["source_reference"], value["evidence_classification"], value["attributes"],
        )


@dataclass(frozen=True)
class ProcessTravelerReport:
    valid: bool
    route_revision_count: int
    evidence_count: int
    execution_count: int
    issues: tuple

    def as_dict(self):
        return {
            "valid": self.valid, "route_revision_count": self.route_revision_count,
            "evidence_count": self.evidence_count, "execution_count": self.execution_count,
            "issues": list(self.issues),
        }


class ProcessTravelerLedger:
    """Append-only versioned process routes, operator evidence and step executions."""

    def __init__(self):
        self._routes = {}
        self._evidence = {}
        self._executions = {}

    def route_revisions(self, route_id=None):
        values = [item for item in self._routes.values()
                  if route_id is None or item.route_id == route_id]
        return tuple(sorted(values, key=lambda item: (item.route_id, item.revision)))

    def evidence(self):
        return tuple(self._evidence[key] for key in sorted(self._evidence))

    def executions(self):
        # Preserve append order so rework references always restore after their source execution.
        return tuple(self._executions.values())

    def get_route_revision(self, route_id, revision):
        try:
            return self._routes[(route_id, revision)]
        except KeyError as exc:
            raise KeyError("unknown process route revision: {}@{}".format(route_id, revision)) from exc

    def add_route_revision(self, route):
        if not isinstance(route, ProcessRouteRevision):
            raise TypeError("route must be a ProcessRouteRevision")
        key = (route.route_id, route.revision)
        if key in self._routes:
            raise ValueError("process route revisions are append-only and unique")
        existing = [revision for route_id, revision in self._routes if route_id == route.route_id]
        expected = max(existing) + 1 if existing else 1
        if route.revision != expected:
            raise ValueError("route revisions must be appended sequentially; expected {}".format(expected))
        self._routes[key] = route
        return route

    def add_evidence(self, evidence):
        if not isinstance(evidence, OperatorEvidence):
            raise TypeError("evidence must be an OperatorEvidence")
        if evidence.evidence_id in self._evidence:
            raise ValueError("operator evidence IDs are append-only and unique")
        self._evidence[evidence.evidence_id] = evidence
        return evidence

    def add_execution(self, execution):
        if not isinstance(execution, ProcessStepExecution):
            raise TypeError("execution must be a ProcessStepExecution")
        if execution.execution_id in self._executions:
            raise ValueError("process execution IDs are append-only and unique")
        route = self.get_route_revision(execution.route_id, execution.route_revision)
        step = route.step(execution.step_id)
        if step.requires_operator and execution.operator_id is None:
            raise ValueError("this process step requires an operator reference")
        if execution.status in ("completed", "rework") and step.requires_approval and execution.approval_reference is None:
            raise ValueError("this process step requires an approval reference")
        missing = sorted(set(execution.evidence_ids) - set(self._evidence))
        if missing:
            raise ValueError("execution references unknown evidence: {}".format(missing))
        evidence_types = {self._evidence[key].evidence_type for key in execution.evidence_ids}
        if execution.status in ("completed", "rework"):
            missing_types = sorted(set(step.required_evidence_types) - evidence_types)
            if missing_types:
                raise ValueError("execution is missing required evidence types: {}".format(missing_types))
            if execution.completed_at_utc is None:
                raise ValueError("completed and rework executions require completed_at_utc")
        if execution.status == "rework":
            original = self._executions.get(execution.rework_of_execution_id)
            if original is None:
                raise ValueError("rework must reference an earlier execution")
            if (original.route_id, original.route_revision, original.step_id, original.entity_id) != (
                    execution.route_id, execution.route_revision, execution.step_id, execution.entity_id):
                raise ValueError("rework must target the same route revision, step and entity")
            if original.status not in ("failed", "deviation", "skipped"):
                raise ValueError("rework must reference a failed, deviation or skipped execution")
        self._executions[execution.execution_id] = execution
        return execution

    def executions_for_entity(self, entity_id):
        entity_id = _text(entity_id, "entity_id")
        return tuple(item for item in self.executions() if item.entity_id == entity_id)

    def executions_for_step(self, route_id, route_revision, step_id):
        self.get_route_revision(route_id, route_revision).step(step_id)
        return tuple(sorted(
            (item for item in self.executions()
             if (item.route_id, item.route_revision, item.step_id) ==
             (route_id, route_revision, step_id)),
            key=lambda item: item.execution_id,
        ))

    def validate(self):
        issues = []
        for execution in self._executions.values():
            route = self._routes.get((execution.route_id, execution.route_revision))
            if route is None:
                issues.append("execution {} has missing route revision".format(execution.execution_id))
                continue
            try:
                step = route.step(execution.step_id)
            except KeyError:
                issues.append("execution {} has unknown step".format(execution.execution_id))
                continue
            if step.requires_operator and execution.operator_id is None:
                issues.append("execution {} has no operator".format(execution.execution_id))
            if execution.status in ("completed", "rework") and step.requires_approval and execution.approval_reference is None:
                issues.append("execution {} has no approval".format(execution.execution_id))
            for evidence_id in execution.evidence_ids:
                if evidence_id not in self._evidence:
                    issues.append("execution {} has missing evidence {}".format(execution.execution_id, evidence_id))
        return ProcessTravelerReport(
            not issues, len(self._routes), len(self._evidence), len(self._executions),
            tuple(issues),
        )

    def _payload(self):
        return {
            "schema_version": PROCESS_TRAVELER_SCHEMA_VERSION,
            "route_revisions": [item.as_dict() for item in self.route_revisions()],
            "evidence": [item.as_dict() for item in self.evidence()],
            "executions": [item.as_dict() for item in self.executions()],
        }

    @property
    def content_digest(self):
        return _digest(self._payload())

    def as_dict(self):
        payload = self._payload()
        payload["content_digest"] = _digest(payload)
        return payload

    def to_json(self):
        return _canonical(self.as_dict())

    @classmethod
    def from_dict(cls, value):
        expected = {"schema_version", "route_revisions", "evidence", "executions", "content_digest"}
        if not isinstance(value, dict) or set(value) != expected:
            raise ValueError("process traveler ledger fields do not match schema")
        if value["schema_version"] != PROCESS_TRAVELER_SCHEMA_VERSION:
            raise ValueError("unsupported process traveler schema version")
        payload = {key: value[key] for key in ("schema_version", "route_revisions", "evidence", "executions")}
        if not isinstance(value["content_digest"], str) or _digest(payload) != value["content_digest"]:
            raise ValueError("process traveler ledger content digest mismatch")
        for key in ("route_revisions", "evidence", "executions"):
            if not isinstance(value[key], list):
                raise ValueError("{} must be an array".format(key))
        ledger = cls()
        for item in value["route_revisions"]:
            ledger.add_route_revision(ProcessRouteRevision.from_dict(item))
        for item in value["evidence"]:
            ledger.add_evidence(OperatorEvidence.from_dict(item))
        for item in value["executions"]:
            ledger.add_execution(ProcessStepExecution.from_dict(item))
        if not ledger.validate().valid:
            raise ValueError("process traveler ledger validation failed")
        return ledger

    @classmethod
    def from_json(cls, serialized):
        if not isinstance(serialized, str):
            raise TypeError("serialized ledger must be a string")
        try:
            value = json.loads(serialized)
        except ValueError as exc:
            raise ValueError("serialized process traveler ledger is not valid JSON") from exc
        return cls.from_dict(value)
