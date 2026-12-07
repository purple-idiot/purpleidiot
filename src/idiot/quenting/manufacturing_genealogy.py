"""Manufacturing lot, wafer, die and package genealogy.

Records caller-supplied manufacturing events and entity relationships. This
module is a traceability ledger, not a MES, equipment controller or certification.
"""
import hashlib
import json
from dataclasses import dataclass
from datetime import datetime

MANUFACTURING_GENEALOGY_SCHEMA_VERSION = "1.0"
_ENTITY_TYPES = ("lot", "wafer", "die", "package", "assembly", "material", "other")
_EVIDENCE_CLASSES = (
    "unspecified", "synthetic", "published_reference",
    "user_measurement", "hardware_observation",
)


def _text(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("{} must be a non-empty string".format(field))
    return value


def _time(value, field):
    _text(value, field)
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (AttributeError, TypeError, ValueError) as exc:
        raise ValueError("{} must be an ISO 8601 timestamp".format(field)) from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("{} must include a timezone".format(field))


def _canonical(value):
    try:
        return json.dumps(value, sort_keys=True, separators=(",", ":"),
                          ensure_ascii=False, allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise ValueError("genealogy data must contain finite JSON-compatible values") from exc


def _digest(value):
    return hashlib.sha256(_canonical(value).encode("utf-8")).hexdigest()


def _freeze_json_object(value, field):
    if not isinstance(value, dict):
        raise ValueError("{} must be an object".format(field))
    return _canonical(value)


@dataclass(frozen=True)
class ManufacturingEntity:
    """One traceable manufacturing object with explicit parent lineage."""

    entity_id: str
    entity_type: str
    name: str
    parent_entity_ids: tuple
    created_at_utc: str
    created_by: str
    attributes_json: str
    source_reference: object = None
    evidence_classification: str = "unspecified"

    def __post_init__(self):
        _text(self.entity_id, "entity_id")
        _text(self.entity_type, "entity_type")
        if self.entity_type not in _ENTITY_TYPES:
            raise ValueError("unsupported entity_type")
        _text(self.name, "name")
        _time(self.created_at_utc, "created_at_utc")
        _text(self.created_by, "created_by")
        if not isinstance(self.parent_entity_ids, tuple):
            raise TypeError("parent_entity_ids must be a tuple")
        for parent in self.parent_entity_ids:
            _text(parent, "parent_entity_id")
        if len(self.parent_entity_ids) != len(set(self.parent_entity_ids)):
            raise ValueError("parent_entity_ids must be unique")
        if self.entity_id in self.parent_entity_ids:
            raise ValueError("entity cannot be its own parent")
        if self.source_reference is not None:
            _text(self.source_reference, "source_reference")
        if self.evidence_classification not in _EVIDENCE_CLASSES:
            raise ValueError("unsupported evidence_classification")
        try:
            attrs = json.loads(self.attributes_json)
        except (TypeError, ValueError) as exc:
            raise ValueError("attributes_json must be valid JSON") from exc
        if not isinstance(attrs, dict) or _canonical(attrs) != self.attributes_json:
            raise ValueError("attributes_json must be a canonical JSON object")

    @classmethod
    def create(cls, entity_id, entity_type, name, parent_entity_ids=(),
               created_at_utc=None, created_by="unspecified", attributes=None,
               source_reference=None, evidence_classification="unspecified"):
        return cls(
            entity_id, entity_type, name, tuple(parent_entity_ids),
            created_at_utc, created_by,
            _freeze_json_object({} if attributes is None else attributes, "attributes"),
            source_reference, evidence_classification,
        )

    @property
    def attributes(self):
        return json.loads(self.attributes_json)

    def as_dict(self):
        return {
            "entity_id": self.entity_id, "entity_type": self.entity_type,
            "name": self.name, "parent_entity_ids": list(self.parent_entity_ids),
            "created_at_utc": self.created_at_utc, "created_by": self.created_by,
            "attributes": self.attributes, "source_reference": self.source_reference,
            "evidence_classification": self.evidence_classification,
        }

    @classmethod
    def from_dict(cls, value):
        expected = {
            "entity_id", "entity_type", "name", "parent_entity_ids",
            "created_at_utc", "created_by", "attributes", "source_reference",
            "evidence_classification",
        }
        if not isinstance(value, dict) or set(value) != expected:
            raise ValueError("manufacturing entity fields do not match schema")
        if not isinstance(value["parent_entity_ids"], list):
            raise ValueError("parent_entity_ids must be an array")
        return cls.create(
            value["entity_id"], value["entity_type"], value["name"],
            value["parent_entity_ids"], value["created_at_utc"],
            value["created_by"], value["attributes"], value["source_reference"],
            value["evidence_classification"],
        )


@dataclass(frozen=True)
class GenealogyEvent:
    """A source-linked transformation, inspection, split, merge or receipt event."""

    event_id: str
    event_type: str
    occurred_at_utc: str
    actor: str
    input_entity_ids: tuple
    output_entity_ids: tuple
    source_reference: object = None
    evidence_classification: str = "unspecified"
    attributes_json: str = "{}"

    def __post_init__(self):
        for field, value in (
            ("event_id", self.event_id), ("event_type", self.event_type),
            ("actor", self.actor),
        ):
            _text(value, field)
        _time(self.occurred_at_utc, "occurred_at_utc")
        for field, values in (
            ("input_entity_ids", self.input_entity_ids),
            ("output_entity_ids", self.output_entity_ids),
        ):
            if not isinstance(values, tuple):
                raise TypeError("{} must be a tuple".format(field))
            for item in values:
                _text(item, field)
            if len(values) != len(set(values)):
                raise ValueError("{} must be unique".format(field))
        if not self.output_entity_ids:
            raise ValueError("event must reference at least one output entity")
        if self.source_reference is not None:
            _text(self.source_reference, "source_reference")
        if self.evidence_classification not in _EVIDENCE_CLASSES:
            raise ValueError("unsupported evidence_classification")
        attrs = json.loads(self.attributes_json)
        if not isinstance(attrs, dict) or _canonical(attrs) != self.attributes_json:
            raise ValueError("attributes_json must be a canonical JSON object")

    @classmethod
    def create(cls, event_id, event_type, occurred_at_utc, actor,
               input_entity_ids, output_entity_ids, source_reference=None,
               evidence_classification="unspecified", attributes=None):
        return cls(
            event_id, event_type, occurred_at_utc, actor,
            tuple(input_entity_ids), tuple(output_entity_ids), source_reference,
            evidence_classification,
            _freeze_json_object({} if attributes is None else attributes, "attributes"),
        )

    @property
    def attributes(self):
        return json.loads(self.attributes_json)

    def as_dict(self):
        return {
            "event_id": self.event_id, "event_type": self.event_type,
            "occurred_at_utc": self.occurred_at_utc, "actor": self.actor,
            "input_entity_ids": list(self.input_entity_ids),
            "output_entity_ids": list(self.output_entity_ids),
            "source_reference": self.source_reference,
            "evidence_classification": self.evidence_classification,
            "attributes": self.attributes,
        }

    @classmethod
    def from_dict(cls, value):
        expected = {
            "event_id", "event_type", "occurred_at_utc", "actor",
            "input_entity_ids", "output_entity_ids", "source_reference",
            "evidence_classification", "attributes",
        }
        if not isinstance(value, dict) or set(value) != expected:
            raise ValueError("genealogy event fields do not match schema")
        if not isinstance(value["input_entity_ids"], list) or not isinstance(value["output_entity_ids"], list):
            raise ValueError("event entity references must be arrays")
        return cls.create(
            value["event_id"], value["event_type"], value["occurred_at_utc"],
            value["actor"], value["input_entity_ids"], value["output_entity_ids"],
            value["source_reference"], value["evidence_classification"],
            value["attributes"],
        )


@dataclass(frozen=True)
class TraceabilityReport:
    valid: bool
    entity_count: int
    event_count: int
    unreferenced_entities: tuple
    issues: tuple

    def as_dict(self):
        return {
            "valid": self.valid, "entity_count": self.entity_count,
            "event_count": self.event_count,
            "unreferenced_entities": list(self.unreferenced_entities),
            "issues": list(self.issues),
        }


class ManufacturingTraceabilityGraph:
    """Append-only genealogy graph with deterministic export and lineage queries."""

    def __init__(self):
        self._entities = {}
        self._events = {}

    def entities(self):
        return tuple(self._entities.values())

    def events(self):
        return tuple(self._events[key] for key in sorted(self._events))

    def get_entity(self, entity_id):
        try:
            return self._entities[entity_id]
        except KeyError as exc:
            raise KeyError("unknown manufacturing entity: {}".format(entity_id)) from exc

    def add_entity(self, entity):
        if not isinstance(entity, ManufacturingEntity):
            raise TypeError("entity must be a ManufacturingEntity")
        if entity.entity_id in self._entities:
            raise ValueError("manufacturing entity IDs are append-only and unique")
        missing = sorted(set(entity.parent_entity_ids) - set(self._entities))
        if missing:
            raise ValueError("parent entities must exist before child creation: {}".format(missing))
        self._entities[entity.entity_id] = entity
        return entity

    def add_event(self, event):
        if not isinstance(event, GenealogyEvent):
            raise TypeError("event must be a GenealogyEvent")
        if event.event_id in self._events:
            raise ValueError("genealogy event IDs are append-only and unique")
        referenced = set(event.input_entity_ids) | set(event.output_entity_ids)
        missing = sorted(referenced - set(self._entities))
        if missing:
            raise ValueError("event references unknown entities: {}".format(missing))
        if set(event.input_entity_ids) & set(event.output_entity_ids):
            raise ValueError("event input and output entities must be distinct")
        if event.input_entity_ids:
            for output_id in event.output_entity_ids:
                output = self._entities[output_id]
                if not set(event.input_entity_ids).intersection(output.parent_entity_ids):
                    raise ValueError("each event output must descend from at least one input")
        self._events[event.event_id] = event
        return event

    def ancestors(self, entity_id):
        self.get_entity(entity_id)
        visited = set()
        pending = list(self._entities[entity_id].parent_entity_ids)
        while pending:
            current = pending.pop()
            if current not in visited:
                visited.add(current)
                pending.extend(self._entities[current].parent_entity_ids)
        return tuple(self._entities[key] for key in sorted(visited))

    def descendants(self, entity_id):
        self.get_entity(entity_id)
        children = {}
        for item in self._entities.values():
            for parent in item.parent_entity_ids:
                children.setdefault(parent, []).append(item.entity_id)
        visited = set()
        pending = list(children.get(entity_id, ()))
        while pending:
            current = pending.pop()
            if current not in visited:
                visited.add(current)
                pending.extend(children.get(current, ()))
        return tuple(self._entities[key] for key in sorted(visited))

    def events_for_entity(self, entity_id):
        self.get_entity(entity_id)
        return tuple(
            event for event in self.events()
            if entity_id in event.input_entity_ids or entity_id in event.output_entity_ids
        )

    def validate(self):
        issues = []
        root_entities = set()
        for entity in self._entities.values():
            if not entity.parent_entity_ids:
                root_entities.add(entity.entity_id)
            for parent in entity.parent_entity_ids:
                if parent not in self._entities:
                    issues.append("entity {} has missing parent {}".format(entity.entity_id, parent))
        for event in self._events.values():
            for entity_id in event.input_entity_ids + event.output_entity_ids:
                if entity_id not in self._entities:
                    issues.append("event {} has missing entity {}".format(event.event_id, entity_id))
        unreferenced = tuple(sorted(root_entities))
        return TraceabilityReport(
            not issues, len(self._entities), len(self._events), unreferenced,
            tuple(issues),
        )

    def _payload(self):
        return {
            "schema_version": MANUFACTURING_GENEALOGY_SCHEMA_VERSION,
            "entities": [item.as_dict() for item in self.entities()],
            "events": [item.as_dict() for item in self.events()],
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
        expected = {"schema_version", "entities", "events", "content_digest"}
        if not isinstance(value, dict) or set(value) != expected:
            raise ValueError("traceability graph fields do not match schema")
        if value["schema_version"] != MANUFACTURING_GENEALOGY_SCHEMA_VERSION:
            raise ValueError("unsupported manufacturing genealogy schema version")
        payload = {
            "schema_version": value["schema_version"],
            "entities": value["entities"], "events": value["events"],
        }
        if not isinstance(value["content_digest"], str) or _digest(payload) != value["content_digest"]:
            raise ValueError("traceability graph content digest mismatch")
        if not isinstance(value["entities"], list) or not isinstance(value["events"], list):
            raise ValueError("entities and events must be arrays")
        graph = cls()
        for item in value["entities"]:
            graph.add_entity(ManufacturingEntity.from_dict(item))
        for item in value["events"]:
            graph.add_event(GenealogyEvent.from_dict(item))
        if not graph.validate().valid:
            raise ValueError("traceability graph validation failed")
        return graph

    @classmethod
    def from_json(cls, serialized):
        if not isinstance(serialized, str):
            raise TypeError("serialized graph must be a string")
        try:
            value = json.loads(serialized)
        except ValueError as exc:
            raise ValueError("serialized graph is not valid JSON") from exc
        return cls.from_dict(value)
