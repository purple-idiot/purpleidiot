"""TACTO product-definition records."""
import math
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from uuid import uuid4


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _required(value, name, allow_empty=False):
    if not isinstance(value, str):
        raise TypeError("{} must be a string".format(name))
    value = value.strip()
    if not value and not allow_empty:
        raise ValueError("{} must not be empty".format(name))
    return value


def _valid_id(value, name):
    if not isinstance(value, str) or len(value) != 32 or any(c not in "0123456789abcdef" for c in value):
        raise ValueError("{} must be a 32-character lowercase hexadecimal ID".format(name))
    return value


@dataclass
class ProductRequirement:
    title: str
    statement: str
    category: str = "functional"
    priority: str = "medium"
    status: str = "proposed"
    verification_method: str = "not_set"
    source: str = ""
    requirement_id: str = field(default_factory=lambda: uuid4().hex)
    created_at: str = field(default_factory=_now)
    updated_at: str = field(default_factory=_now)
    target_value: object = None
    unit: str = ""
    constraints: dict = field(default_factory=dict)
    owner_ref: str = "unassigned"

    def __post_init__(self):
        self.requirement_id = _valid_id(self.requirement_id, "requirement_id")
        self.title = _required(self.title, "title")
        self.statement = _required(self.statement, "statement")
        self.source = _required(self.source, "source", True)
        self.unit = _required(self.unit, "unit", True)
        self.owner_ref = _required(self.owner_ref, "owner_ref")
        if self.target_value is not None and not isinstance(
            self.target_value, (str, int, float, bool)
        ):
            raise TypeError("target_value must be a JSON scalar or None")
        if isinstance(self.target_value, float) and not math.isfinite(self.target_value):
            raise ValueError("target_value must be finite")
        if not isinstance(self.constraints, dict):
            raise TypeError("constraints must be a dictionary")
        try:
            self.constraints = json.loads(json.dumps(
                self.constraints, sort_keys=True, allow_nan=False
            ))
        except (TypeError, ValueError) as exc:
            raise ValueError("constraints must contain finite JSON-compatible values") from exc
        if self.category not in {"functional", "performance", "mechanical", "electrical", "software", "safety", "regulatory", "manufacturing", "reliability", "other"}:
            raise ValueError("unsupported requirement category")
        if self.priority not in {"critical", "high", "medium", "low"}:
            raise ValueError("unsupported requirement priority")
        if self.status not in {"proposed", "approved", "implemented", "verified", "rejected"}:
            raise ValueError("unsupported requirement status")
        if self.verification_method not in {"test", "analysis", "inspection", "demonstration", "not_set"}:
            raise ValueError("unsupported verification method")

    def to_dict(self):
        return dict(self.__dict__)

    @classmethod
    def from_dict(cls, data):
        return cls(**data)


@dataclass
class ProductSpecification:
    key: str
    value: object
    unit: str = ""
    category: str = "general"
    notes: str = ""
    specification_id: str = field(default_factory=lambda: uuid4().hex)

    def __post_init__(self):
        self.specification_id = _valid_id(self.specification_id, "specification_id")
        self.key = _required(self.key, "key")
        self.unit = _required(self.unit, "unit", True)
        self.category = _required(self.category, "category")
        self.notes = _required(self.notes, "notes", True)
        if self.value is not None and not isinstance(self.value, (str, int, float, bool)):
            raise TypeError("specification value must be a JSON scalar")
        if isinstance(self.value, float) and not math.isfinite(self.value):
            raise ValueError("specification value must be finite")

    def to_dict(self):
        return dict(self.__dict__)

    @classmethod
    def from_dict(cls, data):
        return cls(**data)


@dataclass
class ProductRevision:
    revision: int
    summary: str
    changed_fields: tuple
    created_at: str = field(default_factory=_now)
    revision_id: str = field(default_factory=lambda: uuid4().hex)

    def __post_init__(self):
        self.revision_id = _valid_id(self.revision_id, "revision_id")
        if isinstance(self.revision, bool) or not isinstance(self.revision, int) or self.revision < 1:
            raise ValueError("revision must be a positive integer")
        self.summary = _required(self.summary, "summary")
        self.changed_fields = tuple(_required(x, "changed field") for x in self.changed_fields)
        if not self.changed_fields:
            raise ValueError("changed_fields must not be empty")

    def to_dict(self):
        return {"revision_id": self.revision_id, "revision": self.revision,
                "summary": self.summary, "changed_fields": list(self.changed_fields),
                "created_at": self.created_at}

    @classmethod
    def from_dict(cls, data):
        values = dict(data)
        values["changed_fields"] = tuple(values["changed_fields"])
        return cls(**values)



@dataclass
class ProductSubsystem:
    name: str
    category: str
    description: str = ""
    requirement_ids: tuple = ()
    subsystem_id: str = field(default_factory=lambda: uuid4().hex)
    created_at: str = field(default_factory=_now)

    def __post_init__(self):
        self.subsystem_id = _valid_id(self.subsystem_id, "subsystem_id")
        self.name = _required(self.name, "subsystem name")
        self.category = _required(self.category, "subsystem category")
        self.description = _required(self.description, "subsystem description", True)
        if self.category not in {"compute", "display", "power", "battery", "rf", "camera",
            "audio", "sensors", "mechanical", "thermal", "connectivity", "security",
            "software", "firmware", "user_interface", "other"}:
            raise ValueError("unsupported subsystem category")
        self.requirement_ids = tuple(_valid_id(x, "requirement_id") for x in self.requirement_ids)
        if len(self.requirement_ids) != len(set(self.requirement_ids)):
            raise ValueError("duplicate requirement reference in subsystem")

    def to_dict(self):
        return {"subsystem_id": self.subsystem_id, "name": self.name,
            "category": self.category, "description": self.description,
            "requirement_ids": list(self.requirement_ids), "created_at": self.created_at}

    @classmethod
    def from_dict(cls, data):
        values = dict(data)
        values["requirement_ids"] = tuple(values.get("requirement_ids", ()))
        return cls(**values)


@dataclass
class ArchitectureComponent:
    name: str
    discipline: str
    component_type: str
    subsystem_id: str
    description: str = ""
    manufacturer: str = ""
    part_number: str = ""
    version: str = ""
    interfaces: tuple = ()
    requirement_ids: tuple = ()
    attributes: dict = field(default_factory=dict)
    component_id: str = field(default_factory=lambda: uuid4().hex)
    created_at: str = field(default_factory=_now)

    def __post_init__(self):
        self.component_id = _valid_id(self.component_id, "component_id")
        self.subsystem_id = _valid_id(self.subsystem_id, "subsystem_id")
        self.name = _required(self.name, "component name")
        self.component_type = _required(self.component_type, "component_type")
        self.description = _required(self.description, "description", True)
        self.manufacturer = _required(self.manufacturer, "manufacturer", True)
        self.part_number = _required(self.part_number, "part_number", True)
        self.version = _required(self.version, "version", True)
        if self.discipline not in {"hardware", "software"}:
            raise ValueError("discipline must be hardware or software")
        self.interfaces = tuple(_required(x, "interface") for x in self.interfaces)
        self.requirement_ids = tuple(_valid_id(x, "requirement_id") for x in self.requirement_ids)
        if len(self.interfaces) != len(set(self.interfaces)):
            raise ValueError("duplicate component interface")
        if len(self.requirement_ids) != len(set(self.requirement_ids)):
            raise ValueError("duplicate requirement reference in component")
        if not isinstance(self.attributes, dict):
            raise TypeError("attributes must be a dictionary of JSON scalar values")
        for key, value in self.attributes.items():
            _required(key, "attribute key")
            if value is not None and not isinstance(value, (str, int, float, bool)):
                raise TypeError("component attributes must contain JSON scalar values")
            if isinstance(value, float) and not math.isfinite(value):
                raise ValueError("component attributes must be finite")

    def to_dict(self):
        return {"component_id": self.component_id, "name": self.name,
            "discipline": self.discipline, "component_type": self.component_type,
            "subsystem_id": self.subsystem_id, "description": self.description,
            "manufacturer": self.manufacturer, "part_number": self.part_number,
            "version": self.version, "interfaces": list(self.interfaces),
            "requirement_ids": list(self.requirement_ids), "attributes": dict(self.attributes),
            "created_at": self.created_at}

    @classmethod
    def from_dict(cls, data):
        values = dict(data)
        values["interfaces"] = tuple(values.get("interfaces", ()))
        values["requirement_ids"] = tuple(values.get("requirement_ids", ()))
        return cls(**values)



@dataclass
class BOMSupplier:
    name: str
    supplier_part_number: str = ""
    lifecycle_status: str = "active"
    unit_cost: object = None
    currency: str = ""
    lead_time_days: object = None
    notes: str = ""

    def __post_init__(self):
        self.name = _required(self.name, "supplier name")
        self.supplier_part_number = _required(self.supplier_part_number, "supplier_part_number", True)
        self.notes = _required(self.notes, "supplier notes", True)
        if self.lifecycle_status not in {"active", "nrnd", "obsolete", "unknown"}:
            raise ValueError("unsupported supplier lifecycle status")
        if self.unit_cost is not None:
            if isinstance(self.unit_cost, bool) or not isinstance(self.unit_cost, (int, float)):
                raise TypeError("unit_cost must be a non-negative number or None")
            if not math.isfinite(float(self.unit_cost)) or self.unit_cost < 0:
                raise ValueError("unit_cost must be finite and non-negative")
        if self.currency:
            if not isinstance(self.currency, str) or len(self.currency) != 3 or not self.currency.isalpha() or self.currency.upper() != self.currency:
                raise ValueError("currency must be a three-letter uppercase code")
        if self.unit_cost is not None and not self.currency:
            raise ValueError("currency is required when unit_cost is set")
        if self.lead_time_days is not None:
            if isinstance(self.lead_time_days, bool) or not isinstance(self.lead_time_days, int) or self.lead_time_days < 0:
                raise ValueError("lead_time_days must be a non-negative integer or None")

    def to_dict(self):
        return dict(self.__dict__)

    @classmethod
    def from_dict(cls, data):
        return cls(**data)


@dataclass
class BOMItem:
    component_id: str
    quantity: object = 1
    unit: str = "each"
    supplier_sources: tuple = ()
    alternate_item_ids: tuple = ()
    reference_designators: tuple = ()
    notes: str = ""
    lifecycle_status: str = "active"
    bom_item_id: str = field(default_factory=lambda: uuid4().hex)
    created_at: str = field(default_factory=_now)

    def __post_init__(self):
        self.bom_item_id = _valid_id(self.bom_item_id, "bom_item_id")
        self.component_id = _valid_id(self.component_id, "component_id")
        if isinstance(self.quantity, bool) or not isinstance(self.quantity, (int, float)):
            raise TypeError("quantity must be a positive number")
        if not math.isfinite(float(self.quantity)) or self.quantity <= 0:
            raise ValueError("quantity must be finite and greater than zero")
        self.unit = _required(self.unit, "unit")
        self.notes = _required(self.notes, "notes", True)
        if self.lifecycle_status not in {"active", "nrnd", "obsolete", "unknown"}:
            raise ValueError("unsupported BOM item lifecycle status")
        if isinstance(self.supplier_sources, (str, bytes)):
            raise TypeError("supplier_sources must be an iterable of BOMSupplier records")
        self.supplier_sources = tuple(x if isinstance(x, BOMSupplier) else BOMSupplier.from_dict(x) for x in self.supplier_sources)
        supplier_keys = [(x.name.casefold(), x.supplier_part_number.casefold()) for x in self.supplier_sources]
        if len(supplier_keys) != len(set(supplier_keys)):
            raise ValueError("duplicate supplier source")
        self.alternate_item_ids = tuple(_valid_id(x, "alternate_item_id") for x in self.alternate_item_ids)
        if len(self.alternate_item_ids) != len(set(self.alternate_item_ids)):
            raise ValueError("duplicate alternate BOM item reference")
        if self.bom_item_id in self.alternate_item_ids:
            raise ValueError("BOM item cannot be its own alternate")
        self.reference_designators = tuple(_required(x, "reference designator") for x in self.reference_designators)
        if len(self.reference_designators) != len(set(self.reference_designators)):
            raise ValueError("duplicate reference designator within BOM item")

    def to_dict(self):
        return {"bom_item_id": self.bom_item_id, "component_id": self.component_id,
            "quantity": self.quantity, "unit": self.unit,
            "supplier_sources": [x.to_dict() for x in self.supplier_sources],
            "alternate_item_ids": list(self.alternate_item_ids),
            "reference_designators": list(self.reference_designators),
            "notes": self.notes, "lifecycle_status": self.lifecycle_status,
            "created_at": self.created_at}

    @classmethod
    def from_dict(cls, data):
        values = dict(data)
        values["supplier_sources"] = tuple(values.get("supplier_sources", ()))
        values["alternate_item_ids"] = tuple(values.get("alternate_item_ids", ()))
        values["reference_designators"] = tuple(values.get("reference_designators", ()))
        return cls(**values)


@dataclass
class BOMRevision:
    revision: int
    summary: str
    changed_item_ids: tuple
    created_at: str = field(default_factory=_now)
    revision_id: str = field(default_factory=lambda: uuid4().hex)

    def __post_init__(self):
        self.revision_id = _valid_id(self.revision_id, "BOM revision_id")
        if isinstance(self.revision, bool) or not isinstance(self.revision, int) or self.revision < 1:
            raise ValueError("BOM revision must be a positive integer")
        self.summary = _required(self.summary, "BOM revision summary")
        self.changed_item_ids = tuple(_valid_id(x, "changed BOM item ID") for x in self.changed_item_ids)
        if not self.changed_item_ids:
            raise ValueError("changed_item_ids must not be empty")
        if len(self.changed_item_ids) != len(set(self.changed_item_ids)):
            raise ValueError("duplicate changed BOM item ID")

    def to_dict(self):
        return {"revision_id": self.revision_id, "revision": self.revision,
            "summary": self.summary, "changed_item_ids": list(self.changed_item_ids),
            "created_at": self.created_at}

    @classmethod
    def from_dict(cls, data):
        values = dict(data)
        values["changed_item_ids"] = tuple(values["changed_item_ids"])
        return cls(**values)


@dataclass
class VerificationCase:
    """A planned verification activity; this record does not represent execution."""
    title: str
    method: str
    objective: str
    requirement_ids: tuple
    subsystem_ids: tuple = ()
    component_ids: tuple = ()
    bom_item_ids: tuple = ()
    procedure_steps: tuple = ()
    acceptance_criteria: tuple = ()
    verification_case_id: str = field(default_factory=lambda: uuid4().hex)
    created_at: str = field(default_factory=_now)

    def __post_init__(self):
        self.verification_case_id = _valid_id(self.verification_case_id, "verification_case_id")
        self.title = _required(self.title, "verification case title")
        self.objective = _required(self.objective, "verification objective")
        if self.method not in {"test", "analysis", "inspection", "demonstration"}:
            raise ValueError("unsupported verification method")
        for field_name in ("requirement_ids", "subsystem_ids", "component_ids", "bom_item_ids"):
            raw_values = getattr(self, field_name)
            if isinstance(raw_values, (str, bytes)):
                raise TypeError(field_name + " must be an iterable of IDs")
            values = tuple(_valid_id(x, field_name[:-1] + "_id") for x in raw_values)
            if len(values) != len(set(values)):
                raise ValueError("duplicate reference in " + field_name)
            setattr(self, field_name, values)
        if not self.requirement_ids:
            raise ValueError("verification case must reference at least one requirement")
        for field_name in ("procedure_steps", "acceptance_criteria"):
            raw_values = getattr(self, field_name)
            if isinstance(raw_values, (str, bytes)):
                raise TypeError(field_name + " must be an iterable of strings")
            setattr(self, field_name, tuple(_required(x, field_name[:-1].replace("_", " ")) for x in raw_values))
        if not self.procedure_steps:
            raise ValueError("verification case must define at least one procedure step")
        if not self.acceptance_criteria:
            raise ValueError("verification case must define at least one acceptance criterion")

    def to_dict(self):
        return {"verification_case_id": self.verification_case_id, "title": self.title,
            "method": self.method, "objective": self.objective,
            "requirement_ids": list(self.requirement_ids), "subsystem_ids": list(self.subsystem_ids),
            "component_ids": list(self.component_ids), "bom_item_ids": list(self.bom_item_ids),
            "procedure_steps": list(self.procedure_steps),
            "acceptance_criteria": list(self.acceptance_criteria), "created_at": self.created_at}

    @classmethod
    def from_dict(cls, data):
        values = dict(data)
        for key in ("requirement_ids", "subsystem_ids", "component_ids", "bom_item_ids",
                    "procedure_steps", "acceptance_criteria"):
            values[key] = tuple(values.get(key, ()))
        return cls(**values)


@dataclass
class VerificationPlanRevision:
    revision: int
    summary: str
    changed_case_ids: tuple
    created_at: str = field(default_factory=_now)
    revision_id: str = field(default_factory=lambda: uuid4().hex)

    def __post_init__(self):
        self.revision_id = _valid_id(self.revision_id, "verification revision_id")
        if isinstance(self.revision, bool) or not isinstance(self.revision, int) or self.revision < 1:
            raise ValueError("verification plan revision must be a positive integer")
        self.summary = _required(self.summary, "verification revision summary")
        self.changed_case_ids = tuple(_valid_id(x, "changed verification case ID") for x in self.changed_case_ids)
        if not self.changed_case_ids:
            raise ValueError("changed_case_ids must not be empty")
        if len(self.changed_case_ids) != len(set(self.changed_case_ids)):
            raise ValueError("duplicate changed verification case ID")

    def to_dict(self):
        return {"revision_id": self.revision_id, "revision": self.revision,
            "summary": self.summary, "changed_case_ids": list(self.changed_case_ids),
            "created_at": self.created_at}

    @classmethod
    def from_dict(cls, data):
        values = dict(data)
        values["changed_case_ids"] = tuple(values["changed_case_ids"])
        return cls(**values)


@dataclass
class VerificationEvidence:
    """A reference to externally stored verification evidence; bytes are not copied."""
    label: str
    uri: str
    evidence_type: str = "other"
    checksum_sha256: str = ""
    evidence_id: str = field(default_factory=lambda: uuid4().hex)
    created_at: str = field(default_factory=_now)

    def __post_init__(self):
        self.evidence_id = _valid_id(self.evidence_id, "evidence_id")
        self.label = _required(self.label, "evidence label")
        self.uri = _required(self.uri, "evidence URI or path")
        if self.evidence_type not in {"log", "image", "video", "measurement", "report", "data", "other"}:
            raise ValueError("unsupported evidence type")
        self.checksum_sha256 = _required(self.checksum_sha256, "checksum_sha256", True)
        if self.checksum_sha256 and (len(self.checksum_sha256) != 64 or any(c not in "0123456789abcdef" for c in self.checksum_sha256)):
            raise ValueError("checksum_sha256 must be 64 lowercase hexadecimal characters")

    def to_dict(self):
        return dict(self.__dict__)

    @classmethod
    def from_dict(cls, data):
        return cls(**data)


@dataclass
class VerificationRun:
    """Append-only record of an operator-reported verification execution."""
    verification_case_id: str
    outcome: str
    expected_result: str
    actual_result: str
    executed_by: str
    plan_revision: int
    environment: str = ""
    notes: str = ""
    evidence: tuple = ()
    run_id: str = field(default_factory=lambda: uuid4().hex)
    executed_at: str = field(default_factory=_now)

    def __post_init__(self):
        self.run_id = _valid_id(self.run_id, "verification run_id")
        self.verification_case_id = _valid_id(self.verification_case_id, "verification_case_id")
        self.expected_result = _required(self.expected_result, "expected_result")
        self.actual_result = _required(self.actual_result, "actual_result")
        self.executed_by = _required(self.executed_by, "executed_by")
        self.environment = _required(self.environment, "environment", True)
        self.notes = _required(self.notes, "notes", True)
        if self.outcome not in {"passed", "failed", "blocked", "inconclusive", "not_run"}:
            raise ValueError("unsupported verification outcome")
        if isinstance(self.plan_revision, bool) or not isinstance(self.plan_revision, int) or self.plan_revision < 1:
            raise ValueError("plan_revision must be a positive integer")
        if isinstance(self.evidence, (str, bytes)):
            raise TypeError("evidence must be an iterable of VerificationEvidence records")
        self.evidence = tuple(x if isinstance(x, VerificationEvidence) else VerificationEvidence.from_dict(x) for x in self.evidence)
        evidence_ids = [x.evidence_id for x in self.evidence]
        if len(evidence_ids) != len(set(evidence_ids)):
            raise ValueError("duplicate evidence ID in verification run")

    def to_dict(self):
        return {"run_id": self.run_id, "verification_case_id": self.verification_case_id,
            "outcome": self.outcome, "expected_result": self.expected_result,
            "actual_result": self.actual_result, "executed_by": self.executed_by,
            "plan_revision": self.plan_revision, "environment": self.environment,
            "notes": self.notes, "evidence": [x.to_dict() for x in self.evidence],
            "executed_at": self.executed_at}

    @classmethod
    def from_dict(cls, data):
        values = dict(data)
        values["evidence"] = tuple(values.get("evidence", ()))
        return cls(**values)




@dataclass
class LifecycleCriterion:
    """A gate entry/exit criterion with a stable identity."""
    description: str
    kind: str
    required: bool = True
    criterion_id: str = field(default_factory=lambda: uuid4().hex)

    def __post_init__(self):
        self.criterion_id = _valid_id(self.criterion_id, "criterion_id")
        self.description = _required(self.description, "criterion description")
        if self.kind not in {"entry", "exit"}:
            raise ValueError("criterion kind must be entry or exit")
        if not isinstance(self.required, bool):
            raise TypeError("criterion required must be a boolean")

    def to_dict(self):
        return dict(self.__dict__)

    @classmethod
    def from_dict(cls, data):
        return cls(**data)


@dataclass
class LifecycleGate:
    """Definition of a product lifecycle gate; decisions are recorded separately."""
    stage: str
    title: str
    entry_criteria: tuple = ()
    exit_criteria: tuple = ()
    description: str = ""
    gate_id: str = field(default_factory=lambda: uuid4().hex)
    created_at: str = field(default_factory=_now)

    STAGES = ("concept", "feasibility", "evt", "dvt", "pvt", "mp")

    def __post_init__(self):
        self.gate_id = _valid_id(self.gate_id, "gate_id")
        if self.stage not in self.STAGES:
            raise ValueError("unsupported lifecycle gate stage")
        self.title = _required(self.title, "gate title")
        self.description = _required(self.description, "gate description", True)
        for field_name, kind in (("entry_criteria", "entry"), ("exit_criteria", "exit")):
            raw = getattr(self, field_name)
            if isinstance(raw, (str, bytes)):
                raise TypeError(field_name + " must be an iterable of LifecycleCriterion records")
            criteria = tuple(x if isinstance(x, LifecycleCriterion) else LifecycleCriterion.from_dict(x) for x in raw)
            if any(x.kind != kind for x in criteria):
                raise ValueError(field_name + " contains a criterion of the wrong kind")
            ids = [x.criterion_id for x in criteria]
            if len(ids) != len(set(ids)):
                raise ValueError("duplicate criterion ID in " + field_name)
            setattr(self, field_name, criteria)
        all_ids = [x.criterion_id for x in self.entry_criteria + self.exit_criteria]
        if len(all_ids) != len(set(all_ids)):
            raise ValueError("criterion IDs must be unique within a lifecycle gate")

    def to_dict(self):
        return {"gate_id": self.gate_id, "stage": self.stage, "title": self.title,
            "description": self.description,
            "entry_criteria": [x.to_dict() for x in self.entry_criteria],
            "exit_criteria": [x.to_dict() for x in self.exit_criteria],
            "created_at": self.created_at}

    @classmethod
    def from_dict(cls, data):
        values = dict(data)
        values["entry_criteria"] = tuple(values.get("entry_criteria", ()))
        values["exit_criteria"] = tuple(values.get("exit_criteria", ()))
        return cls(**values)


@dataclass
class LifecycleGateReview:
    """Append-only review decision against one lifecycle gate definition."""
    gate_id: str
    decision: str
    reviewed_by: str
    rationale: str
    met_criterion_ids: tuple = ()
    verification_run_ids: tuple = ()
    evidence_ids: tuple = ()
    review_id: str = field(default_factory=lambda: uuid4().hex)
    reviewed_at: str = field(default_factory=_now)

    def __post_init__(self):
        self.review_id = _valid_id(self.review_id, "gate review_id")
        self.gate_id = _valid_id(self.gate_id, "gate_id")
        self.reviewed_by = _required(self.reviewed_by, "reviewed_by")
        self.rationale = _required(self.rationale, "review rationale")
        if self.decision not in {"approved", "rejected", "conditional", "blocked"}:
            raise ValueError("unsupported lifecycle gate decision")
        for field_name in ("met_criterion_ids", "verification_run_ids", "evidence_ids"):
            raw = getattr(self, field_name)
            if isinstance(raw, (str, bytes)):
                raise TypeError(field_name + " must be an iterable of IDs")
            values = tuple(_valid_id(x, field_name[:-1] + "_id") for x in raw)
            if len(values) != len(set(values)):
                raise ValueError("duplicate ID in " + field_name)
            setattr(self, field_name, values)

    def to_dict(self):
        return {"review_id": self.review_id, "gate_id": self.gate_id,
            "decision": self.decision, "reviewed_by": self.reviewed_by,
            "rationale": self.rationale, "met_criterion_ids": list(self.met_criterion_ids),
            "verification_run_ids": list(self.verification_run_ids),
            "evidence_ids": list(self.evidence_ids), "reviewed_at": self.reviewed_at}

    @classmethod
    def from_dict(cls, data):
        values = dict(data)
        for key in ("met_criterion_ids", "verification_run_ids", "evidence_ids"):
            values[key] = tuple(values.get(key, ()))
        return cls(**values)



@dataclass
class ManufacturingAssessment:
    """A recorded design-for-manufacture or design-for-assembly finding."""
    discipline: str
    title: str
    finding: str
    recommendation: str
    severity: str = "medium"
    disposition: str = "open"
    component_ids: tuple = ()
    bom_item_ids: tuple = ()
    assessment_id: str = field(default_factory=lambda: uuid4().hex)
    created_at: str = field(default_factory=_now)

    def __post_init__(self):
        self.assessment_id = _valid_id(self.assessment_id, "assessment_id")
        if self.discipline not in {"dfm", "dfa"}:
            raise ValueError("discipline must be dfm or dfa")
        if self.severity not in {"low", "medium", "high", "critical"}:
            raise ValueError("unsupported manufacturing finding severity")
        if self.disposition not in {"open", "accepted", "mitigated", "deferred"}:
            raise ValueError("unsupported manufacturing finding disposition")
        self.title = _required(self.title, "assessment title")
        self.finding = _required(self.finding, "finding")
        self.recommendation = _required(self.recommendation, "recommendation")
        for key in ("component_ids", "bom_item_ids"):
            values = tuple(_valid_id(x, key[:-1] + "_id") for x in getattr(self, key))
            if len(values) != len(set(values)):
                raise ValueError("duplicate reference in " + key)
            setattr(self, key, values)

    def to_dict(self):
        return {"assessment_id": self.assessment_id, "discipline": self.discipline,
            "title": self.title, "finding": self.finding, "recommendation": self.recommendation,
            "severity": self.severity, "disposition": self.disposition,
            "component_ids": list(self.component_ids), "bom_item_ids": list(self.bom_item_ids),
            "created_at": self.created_at}

    @classmethod
    def from_dict(cls, data):
        values = dict(data)
        values["component_ids"] = tuple(values.get("component_ids", ()))
        values["bom_item_ids"] = tuple(values.get("bom_item_ids", ()))
        return cls(**values)


@dataclass
class ManufacturingOperation:
    """An ordered, descriptive manufacturing process step."""
    sequence: int
    name: str
    work_center: str
    description: str = ""
    bom_item_ids: tuple = ()
    operation_id: str = field(default_factory=lambda: uuid4().hex)
    created_at: str = field(default_factory=_now)

    def __post_init__(self):
        self.operation_id = _valid_id(self.operation_id, "operation_id")
        if isinstance(self.sequence, bool) or not isinstance(self.sequence, int) or self.sequence < 1:
            raise ValueError("operation sequence must be a positive integer")
        self.name = _required(self.name, "operation name")
        self.work_center = _required(self.work_center, "work_center")
        self.description = _required(self.description, "operation description", True)
        self.bom_item_ids = tuple(_valid_id(x, "bom_item_id") for x in self.bom_item_ids)
        if len(self.bom_item_ids) != len(set(self.bom_item_ids)):
            raise ValueError("duplicate BOM item reference in operation")

    def to_dict(self):
        return {"operation_id": self.operation_id, "sequence": self.sequence,
            "name": self.name, "work_center": self.work_center, "description": self.description,
            "bom_item_ids": list(self.bom_item_ids), "created_at": self.created_at}

    @classmethod
    def from_dict(cls, data):
        values = dict(data)
        values["bom_item_ids"] = tuple(values.get("bom_item_ids", ()))
        return cls(**values)


@dataclass
class WorkInstruction:
    """A versioned work-instruction reference linked to a process operation."""
    operation_id: str
    title: str
    revision: int
    steps: tuple
    document_uri: str = ""
    status: str = "draft"
    instruction_id: str = field(default_factory=lambda: uuid4().hex)
    created_at: str = field(default_factory=_now)

    def __post_init__(self):
        self.instruction_id = _valid_id(self.instruction_id, "instruction_id")
        self.operation_id = _valid_id(self.operation_id, "operation_id")
        self.title = _required(self.title, "work instruction title")
        if isinstance(self.revision, bool) or not isinstance(self.revision, int) or self.revision < 1:
            raise ValueError("work instruction revision must be a positive integer")
        if self.status not in {"draft", "released", "obsolete"}:
            raise ValueError("unsupported work instruction status")
        self.document_uri = _required(self.document_uri, "document_uri", True)
        if isinstance(self.steps, (str, bytes)):
            raise TypeError("work instruction steps must be an iterable of strings")
        self.steps = tuple(_required(x, "work instruction step") for x in self.steps)
        if not self.steps:
            raise ValueError("work instruction must contain at least one step")

    def to_dict(self):
        return {"instruction_id": self.instruction_id, "operation_id": self.operation_id,
            "title": self.title, "revision": self.revision, "steps": list(self.steps),
            "document_uri": self.document_uri, "status": self.status, "created_at": self.created_at}

    @classmethod
    def from_dict(cls, data):
        values = dict(data)
        values["steps"] = tuple(values.get("steps", ()))
        return cls(**values)


@dataclass
class ToolingRecord:
    """A descriptive tooling, fixture, gauge, or test-equipment record."""
    name: str
    tooling_type: str
    identifier: str
    revision: str = ""
    status: str = "planned"
    external_uri: str = ""
    tooling_id: str = field(default_factory=lambda: uuid4().hex)
    created_at: str = field(default_factory=_now)

    def __post_init__(self):
        self.tooling_id = _valid_id(self.tooling_id, "tooling_id")
        self.name = _required(self.name, "tooling name")
        self.identifier = _required(self.identifier, "tooling identifier")
        self.revision = _required(self.revision, "tooling revision", True)
        self.external_uri = _required(self.external_uri, "external_uri", True)
        if self.tooling_type not in {"tool", "fixture", "gauge", "mold", "test_equipment", "other"}:
            raise ValueError("unsupported tooling type")
        if self.status not in {"planned", "available", "maintenance", "retired"}:
            raise ValueError("unsupported tooling status")

    def to_dict(self):
        return dict(self.__dict__)

    @classmethod
    def from_dict(cls, data):
        return cls(**data)


@dataclass
class PilotLot:
    """A planned or reported pilot build lot; no factory execution is implied."""
    lot_number: str
    quantity: int
    product_revision: int
    bom_revision: int
    status: str = "planned"
    outcome: str = ""
    notes: str = ""
    lot_id: str = field(default_factory=lambda: uuid4().hex)
    created_at: str = field(default_factory=_now)

    def __post_init__(self):
        self.lot_id = _valid_id(self.lot_id, "lot_id")
        self.lot_number = _required(self.lot_number, "lot_number")
        for key in ("quantity", "product_revision", "bom_revision"):
            value = getattr(self, key)
            if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                raise ValueError(key + " must be a positive integer")
        if self.status not in {"planned", "in_progress", "completed", "held", "cancelled"}:
            raise ValueError("unsupported pilot lot status")
        self.outcome = _required(self.outcome, "pilot lot outcome", True)
        self.notes = _required(self.notes, "pilot lot notes", True)

    def to_dict(self):
        return dict(self.__dict__)

    @classmethod
    def from_dict(cls, data):
        return cls(**data)


@dataclass
class ManufacturingReadinessCriterion:
    description: str
    required: bool = True
    criterion_id: str = field(default_factory=lambda: uuid4().hex)

    def __post_init__(self):
        self.criterion_id = _valid_id(self.criterion_id, "manufacturing criterion_id")
        self.description = _required(self.description, "manufacturing criterion")
        if not isinstance(self.required, bool):
            raise TypeError("required must be a boolean")

    def to_dict(self):
        return dict(self.__dict__)

    @classmethod
    def from_dict(cls, data):
        return cls(**data)


@dataclass
class ProductionReadinessReview:
    decision: str
    reviewed_by: str
    rationale: str
    criteria: tuple = ()
    met_criterion_ids: tuple = ()
    assessment_ids: tuple = ()
    pilot_lot_ids: tuple = ()
    tooling_ids: tuple = ()
    review_id: str = field(default_factory=lambda: uuid4().hex)
    created_at: str = field(default_factory=_now)

    def __post_init__(self):
        self.review_id = _valid_id(self.review_id, "review_id")
        if self.decision not in {"approved", "rejected", "conditional", "blocked"}:
            raise ValueError("unsupported production readiness decision")
        self.reviewed_by = _required(self.reviewed_by, "reviewed_by")
        self.rationale = _required(self.rationale, "rationale")
        self.criteria = tuple(x if isinstance(x, ManufacturingReadinessCriterion)
                              else ManufacturingReadinessCriterion.from_dict(x) for x in self.criteria)
        ids = [x.criterion_id for x in self.criteria]
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate manufacturing readiness criterion ID")
        for key in ("met_criterion_ids", "assessment_ids", "pilot_lot_ids", "tooling_ids"):
            values = tuple(_valid_id(x, key[:-1] + "_id") for x in getattr(self, key))
            if len(values) != len(set(values)):
                raise ValueError("duplicate reference in " + key)
            setattr(self, key, values)

    def to_dict(self):
        return {"review_id": self.review_id, "decision": self.decision,
            "reviewed_by": self.reviewed_by, "rationale": self.rationale,
            "criteria": [x.to_dict() for x in self.criteria],
            "met_criterion_ids": list(self.met_criterion_ids),
            "assessment_ids": list(self.assessment_ids), "pilot_lot_ids": list(self.pilot_lot_ids),
            "tooling_ids": list(self.tooling_ids), "created_at": self.created_at}

    @classmethod
    def from_dict(cls, data):
        values = dict(data)
        for key in ("criteria", "met_criterion_ids", "assessment_ids", "pilot_lot_ids", "tooling_ids"):
            values[key] = tuple(values.get(key, ()))
        return cls(**values)



@dataclass
class NonconformanceReport:
    """Append-only quality record describing a product nonconformance."""
    title: str
    description: str
    severity: str = "medium"
    status: str = "open"
    source: str = "inspection"
    requirement_ids: tuple = ()
    component_ids: tuple = ()
    bom_item_ids: tuple = ()
    containment_action: str = ""
    resolution: str = ""
    owner: str = ""
    ncr_id: str = field(default_factory=lambda: uuid4().hex)
    created_at: str = field(default_factory=_now)

    def __post_init__(self):
        self.ncr_id = _valid_id(self.ncr_id, "ncr_id")
        self.title = _required(self.title, "NCR title")
        self.description = _required(self.description, "NCR description")
        self.source = _required(self.source, "NCR source")
        self.severity = _required(self.severity, "NCR severity")
        if self.severity not in {"low", "medium", "high", "critical"}:
            raise ValueError("unsupported NCR severity")
        if self.status not in {"open", "investigating", "contained", "resolved", "closed"}:
            raise ValueError("unsupported NCR status")
        for key in ("requirement_ids", "component_ids", "bom_item_ids"):
            values = tuple(_valid_id(x, key[:-1] + "_id") for x in getattr(self, key))
            if len(values) != len(set(values)):
                raise ValueError("duplicate reference in " + key)
            setattr(self, key, values)
        self.containment_action = _required(self.containment_action, "containment_action", True)
        self.resolution = _required(self.resolution, "NCR resolution", True)
        self.owner = _required(self.owner, "NCR owner", True)
        if self.status == "closed" and not self.resolution:
            raise ValueError("a closed NCR requires a resolution")

    def to_dict(self):
        return {"ncr_id": self.ncr_id, "title": self.title, "description": self.description,
            "severity": self.severity, "status": self.status, "source": self.source,
            "requirement_ids": list(self.requirement_ids), "component_ids": list(self.component_ids),
            "bom_item_ids": list(self.bom_item_ids), "containment_action": self.containment_action,
            "resolution": self.resolution, "owner": self.owner, "created_at": self.created_at}

    @classmethod
    def from_dict(cls, data):
        values = dict(data)
        for key in ("requirement_ids", "component_ids", "bom_item_ids"):
            values[key] = tuple(values.get(key, ()))
        return cls(**values)


@dataclass
class CAPARecord:
    """Corrective/preventive action record linked to one or more NCRs."""
    title: str
    ncr_ids: tuple
    root_cause: str
    corrective_action: str
    preventive_action: str
    owner: str
    status: str = "open"
    effectiveness_check: str = ""
    capa_id: str = field(default_factory=lambda: uuid4().hex)
    created_at: str = field(default_factory=_now)

    def __post_init__(self):
        self.capa_id = _valid_id(self.capa_id, "capa_id")
        self.title = _required(self.title, "CAPA title")
        self.root_cause = _required(self.root_cause, "CAPA root cause")
        self.corrective_action = _required(self.corrective_action, "CAPA corrective action")
        self.preventive_action = _required(self.preventive_action, "CAPA preventive action")
        self.owner = _required(self.owner, "CAPA owner")
        if self.status not in {"open", "in_progress", "effectiveness_pending", "closed"}:
            raise ValueError("unsupported CAPA status")
        if isinstance(self.ncr_ids, (str, bytes)):
            raise TypeError("ncr_ids must be an iterable of NCR IDs")
        self.ncr_ids = tuple(_valid_id(x, "ncr_id") for x in self.ncr_ids)
        if not self.ncr_ids or len(self.ncr_ids) != len(set(self.ncr_ids)):
            raise ValueError("CAPA must reference one or more unique NCRs")
        self.effectiveness_check = _required(self.effectiveness_check, "effectiveness_check", True)
        if self.status == "closed" and not self.effectiveness_check:
            raise ValueError("a closed CAPA requires an effectiveness check")

    def to_dict(self):
        return {"capa_id": self.capa_id, "title": self.title, "ncr_ids": list(self.ncr_ids),
            "root_cause": self.root_cause, "corrective_action": self.corrective_action,
            "preventive_action": self.preventive_action, "owner": self.owner,
            "status": self.status, "effectiveness_check": self.effectiveness_check,
            "created_at": self.created_at}

    @classmethod
    def from_dict(cls, data):
        values = dict(data)
        values["ncr_ids"] = tuple(values.get("ncr_ids", ()))
        return cls(**values)


@dataclass
class ChangeImpact:
    """Human-authored impact assessment for one engineering domain."""
    area: str
    impact: str
    required_action: str
    affected_record_ids: tuple = ()

    def __post_init__(self):
        self.area = _required(self.area, "impact area")
        self.impact = _required(self.impact, "impact description")
        self.required_action = _required(self.required_action, "required action")
        if isinstance(self.affected_record_ids, (str, bytes)):
            raise TypeError("affected_record_ids must be an iterable of IDs")
        self.affected_record_ids = tuple(_valid_id(x, "affected_record_id") for x in self.affected_record_ids)
        if len(self.affected_record_ids) != len(set(self.affected_record_ids)):
            raise ValueError("duplicate affected record ID")

    def to_dict(self):
        return {"area": self.area, "impact": self.impact, "required_action": self.required_action,
                "affected_record_ids": list(self.affected_record_ids)}

    @classmethod
    def from_dict(cls, data):
        values = dict(data)
        values["affected_record_ids"] = tuple(values.get("affected_record_ids", ()))
        return cls(**values)


@dataclass
class EngineeringChangeRequest:
    """Controlled request to change product definition or implementation."""
    title: str
    reason: str
    requested_by: str
    impact_analysis: tuple
    requirement_ids: tuple = ()
    component_ids: tuple = ()
    bom_item_ids: tuple = ()
    verification_case_ids: tuple = ()
    manufacturing_operation_ids: tuple = ()
    status: str = "submitted"
    decision_by: str = ""
    decision_rationale: str = ""
    request_id: str = field(default_factory=lambda: uuid4().hex)
    created_at: str = field(default_factory=_now)

    def __post_init__(self):
        self.request_id = _valid_id(self.request_id, "change request_id")
        self.title = _required(self.title, "change request title")
        self.reason = _required(self.reason, "change request reason")
        self.requested_by = _required(self.requested_by, "change requester")
        if self.status not in {"draft", "submitted", "approved", "rejected"}:
            raise ValueError("unsupported engineering change request status")
        if isinstance(self.impact_analysis, (str, bytes)):
            raise TypeError("impact_analysis must be an iterable of ChangeImpact records")
        self.impact_analysis = tuple(x if isinstance(x, ChangeImpact) else ChangeImpact.from_dict(x)
                                     for x in self.impact_analysis)
        if self.status != "draft" and not self.impact_analysis:
            raise ValueError("submitted change requests require an impact analysis")
        for key in ("requirement_ids", "component_ids", "bom_item_ids",
                    "verification_case_ids", "manufacturing_operation_ids"):
            if isinstance(getattr(self, key), (str, bytes)):
                raise TypeError(key + " must be an iterable of IDs")
            values = tuple(_valid_id(x, key[:-1] + "_id") for x in getattr(self, key))
            if len(values) != len(set(values)):
                raise ValueError("duplicate reference in " + key)
            setattr(self, key, values)
        self.decision_by = _required(self.decision_by, "change decision maker", True)
        self.decision_rationale = _required(self.decision_rationale, "change decision rationale", True)
        if self.status in {"approved", "rejected"} and (not self.decision_by or not self.decision_rationale):
            raise ValueError("approved or rejected change requests require a decision maker and rationale")

    def to_dict(self):
        return {"request_id": self.request_id, "title": self.title, "reason": self.reason,
            "requested_by": self.requested_by, "impact_analysis": [x.to_dict() for x in self.impact_analysis],
            "requirement_ids": list(self.requirement_ids), "component_ids": list(self.component_ids),
            "bom_item_ids": list(self.bom_item_ids), "verification_case_ids": list(self.verification_case_ids),
            "manufacturing_operation_ids": list(self.manufacturing_operation_ids), "status": self.status,
            "decision_by": self.decision_by, "decision_rationale": self.decision_rationale,
            "created_at": self.created_at}

    @classmethod
    def from_dict(cls, data):
        values = dict(data)
        values["impact_analysis"] = tuple(values.get("impact_analysis", ()))
        for key in ("requirement_ids", "component_ids", "bom_item_ids",
                    "verification_case_ids", "manufacturing_operation_ids"):
            values[key] = tuple(values.get(key, ()))
        return cls(**values)


@dataclass
class EngineeringChangeOrder:
    """Implementation record created only for an approved engineering change."""
    request_id: str
    implementation_summary: str
    implemented_by: str
    status: str = "planned"
    verification_run_ids: tuple = ()
    change_order_id: str = field(default_factory=lambda: uuid4().hex)
    implemented_product_revision: int = 0
    created_at: str = field(default_factory=_now)

    def __post_init__(self):
        self.change_order_id = _valid_id(self.change_order_id, "change_order_id")
        self.request_id = _valid_id(self.request_id, "change request_id")
        self.implementation_summary = _required(self.implementation_summary, "implementation_summary")
        self.implemented_by = _required(self.implemented_by, "implemented_by")
        if self.status not in {"planned", "implemented", "cancelled"}:
            raise ValueError("unsupported engineering change order status")
        if isinstance(self.verification_run_ids, (str, bytes)):
            raise TypeError("verification_run_ids must be an iterable of IDs")
        self.verification_run_ids = tuple(_valid_id(x, "verification_run_id") for x in self.verification_run_ids)
        if len(self.verification_run_ids) != len(set(self.verification_run_ids)):
            raise ValueError("duplicate verification run reference")
        if isinstance(self.implemented_product_revision, bool) or not isinstance(self.implemented_product_revision, int) or self.implemented_product_revision < 0:
            raise ValueError("implemented_product_revision must be a non-negative integer")
        if self.status == "implemented" and self.implemented_product_revision < 1:
            raise ValueError("implemented change orders require an implemented product revision")

    def to_dict(self):
        return {"change_order_id": self.change_order_id, "request_id": self.request_id,
            "implementation_summary": self.implementation_summary, "implemented_by": self.implemented_by,
            "status": self.status, "verification_run_ids": list(self.verification_run_ids),
            "implemented_product_revision": self.implemented_product_revision,
            "created_at": self.created_at}

    @classmethod
    def from_dict(cls, data):
        values = dict(data)
        values["verification_run_ids"] = tuple(values.get("verification_run_ids", ()))
        return cls(**values)


@dataclass
class Product:
    name: str
    product_type: str
    description: str = ""
    family: str = ""
    product_id: str = field(default_factory=lambda: uuid4().hex)
    status: str = "concept"
    created_at: str = field(default_factory=_now)
    updated_at: str = field(default_factory=_now)
    requirements: list = field(default_factory=list)
    specifications: list = field(default_factory=list)
    revisions: list = field(default_factory=list)
    subsystems: list = field(default_factory=list)
    architecture_components: list = field(default_factory=list)
    bom_items: list = field(default_factory=list)
    bom_revisions: list = field(default_factory=list)
    verification_cases: list = field(default_factory=list)
    verification_revisions: list = field(default_factory=list)
    verification_runs: list = field(default_factory=list)
    lifecycle_gates: list = field(default_factory=list)
    lifecycle_gate_reviews: list = field(default_factory=list)
    manufacturing_assessments: list = field(default_factory=list)
    manufacturing_operations: list = field(default_factory=list)
    work_instructions: list = field(default_factory=list)
    tooling_records: list = field(default_factory=list)
    pilot_lots: list = field(default_factory=list)
    production_readiness_reviews: list = field(default_factory=list)
    nonconformance_reports: list = field(default_factory=list)
    capa_records: list = field(default_factory=list)
    change_requests: list = field(default_factory=list)
    change_orders: list = field(default_factory=list)

    def __post_init__(self):
        self.product_id = _valid_id(self.product_id, "product_id")
        self.name = _required(self.name, "name")
        self.description = _required(self.description, "description", True)
        self.family = _required(self.family, "family", True)
        if self.product_type not in {"smartphone", "tablet", "wearable", "iot", "embedded", "other"}:
            raise ValueError("unsupported product_type")
        if self.status not in {"concept", "feasibility", "development", "archived"}:
            raise ValueError("unsupported product status")
        self.requirements = [x if isinstance(x, ProductRequirement) else ProductRequirement.from_dict(x) for x in self.requirements]
        self.specifications = [x if isinstance(x, ProductSpecification) else ProductSpecification.from_dict(x) for x in self.specifications]
        self.revisions = [x if isinstance(x, ProductRevision) else ProductRevision.from_dict(x) for x in self.revisions]
        self.subsystems = [x if isinstance(x, ProductSubsystem) else ProductSubsystem.from_dict(x) for x in self.subsystems]
        self.architecture_components = [x if isinstance(x, ArchitectureComponent) else ArchitectureComponent.from_dict(x) for x in self.architecture_components]
        self.bom_items = [x if isinstance(x, BOMItem) else BOMItem.from_dict(x) for x in self.bom_items]
        self.bom_revisions = [x if isinstance(x, BOMRevision) else BOMRevision.from_dict(x) for x in self.bom_revisions]
        self.verification_cases = [x if isinstance(x, VerificationCase) else VerificationCase.from_dict(x) for x in self.verification_cases]
        self.verification_revisions = [x if isinstance(x, VerificationPlanRevision) else VerificationPlanRevision.from_dict(x) for x in self.verification_revisions]
        self.verification_runs = [x if isinstance(x, VerificationRun) else VerificationRun.from_dict(x) for x in self.verification_runs]
        self.lifecycle_gates = [x if isinstance(x, LifecycleGate) else LifecycleGate.from_dict(x) for x in self.lifecycle_gates]
        self.lifecycle_gate_reviews = [x if isinstance(x, LifecycleGateReview) else LifecycleGateReview.from_dict(x) for x in self.lifecycle_gate_reviews]
        self.manufacturing_assessments = [x if isinstance(x, ManufacturingAssessment) else ManufacturingAssessment.from_dict(x) for x in self.manufacturing_assessments]
        self.manufacturing_operations = [x if isinstance(x, ManufacturingOperation) else ManufacturingOperation.from_dict(x) for x in self.manufacturing_operations]
        self.work_instructions = [x if isinstance(x, WorkInstruction) else WorkInstruction.from_dict(x) for x in self.work_instructions]
        self.tooling_records = [x if isinstance(x, ToolingRecord) else ToolingRecord.from_dict(x) for x in self.tooling_records]
        self.pilot_lots = [x if isinstance(x, PilotLot) else PilotLot.from_dict(x) for x in self.pilot_lots]
        self.production_readiness_reviews = [x if isinstance(x, ProductionReadinessReview) else ProductionReadinessReview.from_dict(x) for x in self.production_readiness_reviews]
        self.nonconformance_reports = [x if isinstance(x, NonconformanceReport) else NonconformanceReport.from_dict(x) for x in self.nonconformance_reports]
        self.capa_records = [x if isinstance(x, CAPARecord) else CAPARecord.from_dict(x) for x in self.capa_records]
        self.change_requests = [x if isinstance(x, EngineeringChangeRequest) else EngineeringChangeRequest.from_dict(x) for x in self.change_requests]
        self.change_orders = [x if isinstance(x, EngineeringChangeOrder) else EngineeringChangeOrder.from_dict(x) for x in self.change_orders]
        for records, attr in ((self.requirements, "requirement_id"), (self.specifications, "specification_id"), (self.revisions, "revision_id")):
            ids = [getattr(x, attr) for x in records]
            if len(ids) != len(set(ids)):
                raise ValueError("duplicate record ID")
        if [item.revision for item in self.revisions] != list(range(1, len(self.revisions) + 1)):
            raise ValueError("product revision history must be sequential starting at 1")
        if len({x.revision_id for x in self.bom_revisions}) != len(self.bom_revisions):
            raise ValueError("duplicate BOM revision ID")
        if [item.revision for item in self.bom_revisions] != list(range(1, len(self.bom_revisions) + 1)):
            raise ValueError("BOM revision history must be sequential starting at 1")
        if len({x.verification_case_id for x in self.verification_cases}) != len(self.verification_cases):
            raise ValueError("duplicate verification case ID")
        if len({x.revision_id for x in self.verification_revisions}) != len(self.verification_revisions):
            raise ValueError("duplicate verification revision ID")
        if [item.revision for item in self.verification_revisions] != list(range(1, len(self.verification_revisions) + 1)):
            raise ValueError("verification plan revision history must be sequential starting at 1")
        if len({x.run_id for x in self.verification_runs}) != len(self.verification_runs):
            raise ValueError("duplicate verification run ID")
        self._validate_architecture()
        self._validate_bom()
        self._validate_verification()
        self._validate_lifecycle_gates()
        self._validate_manufacturing()
        self._validate_quality_and_change_control()

    def _validate_architecture(self):
        requirement_ids = {item.requirement_id for item in self.requirements}
        subsystem_ids = [item.subsystem_id for item in self.subsystems]
        component_ids = [item.component_id for item in self.architecture_components]
        if len(subsystem_ids) != len(set(subsystem_ids)) or len(component_ids) != len(set(component_ids)):
            raise ValueError("duplicate architecture record ID")
        for subsystem in self.subsystems:
            if not set(subsystem.requirement_ids).issubset(requirement_ids):
                raise ValueError("subsystem references an unknown product requirement")
        known_subsystems = set(subsystem_ids)
        for component in self.architecture_components:
            if component.subsystem_id not in known_subsystems:
                raise ValueError("architecture component references an unknown subsystem")
            if not set(component.requirement_ids).issubset(requirement_ids):
                raise ValueError("architecture component references an unknown product requirement")

    def add_subsystem(self, subsystem, *, change_summary="Added product subsystem"):
        change_summary = _required(change_summary, "change_summary")
        if not isinstance(subsystem, ProductSubsystem):
            raise TypeError("subsystem must be a ProductSubsystem")
        if any(x.subsystem_id == subsystem.subsystem_id for x in self.subsystems):
            raise ValueError("subsystem ID already exists")
        known_requirements = {x.requirement_id for x in self.requirements}
        if not set(subsystem.requirement_ids).issubset(known_requirements):
            raise ValueError("subsystem references an unknown product requirement")
        self.subsystems.append(subsystem)
        self._revise(change_summary, ("subsystems",))
        return subsystem

    def add_architecture_component(self, component, *, change_summary="Added architecture component"):
        change_summary = _required(change_summary, "change_summary")
        if not isinstance(component, ArchitectureComponent):
            raise TypeError("component must be an ArchitectureComponent")
        if any(x.component_id == component.component_id for x in self.architecture_components):
            raise ValueError("component ID already exists")
        if not any(x.subsystem_id == component.subsystem_id for x in self.subsystems):
            raise ValueError("architecture component references an unknown subsystem")
        known_requirements = {x.requirement_id for x in self.requirements}
        if not set(component.requirement_ids).issubset(known_requirements):
            raise ValueError("architecture component references an unknown product requirement")
        self.architecture_components.append(component)
        self._revise(change_summary, ("architecture_components",))
        return component


    def _validate_bom(self):
        architecture_ids = {item.component_id for item in self.architecture_components}
        item_ids = [item.bom_item_id for item in self.bom_items]
        if len(item_ids) != len(set(item_ids)):
            raise ValueError("duplicate BOM item ID")
        known_items = set(item_ids)
        designators = set()
        for item in self.bom_items:
            if item.component_id not in architecture_ids:
                raise ValueError("BOM item references an unknown architecture component")
            if item.bom_item_id in item.alternate_item_ids:
                raise ValueError("BOM item cannot be its own alternate")
            if not set(item.alternate_item_ids).issubset(known_items):
                raise ValueError("BOM item references an unknown alternate item")
            for designator in item.reference_designators:
                if designator in designators:
                    raise ValueError("duplicate reference designator across BOM items")
                designators.add(designator)
        for revision in self.bom_revisions:
            if not set(revision.changed_item_ids).issubset(known_items):
                raise ValueError("BOM revision references an unknown BOM item")

    def _validate_verification(self, cases=None):
        cases = self.verification_cases if cases is None else cases
        requirement_map = {item.requirement_id: item for item in self.requirements}
        subsystem_ids = {item.subsystem_id for item in self.subsystems}
        component_ids = {item.component_id for item in self.architecture_components}
        bom_item_ids = {item.bom_item_id for item in self.bom_items}
        case_ids = [item.verification_case_id for item in cases]
        if len(case_ids) != len(set(case_ids)):
            raise ValueError("duplicate verification case ID")
        for case in cases:
            if not set(case.requirement_ids).issubset(requirement_map):
                raise ValueError("verification case references an unknown product requirement")
            if not set(case.subsystem_ids).issubset(subsystem_ids):
                raise ValueError("verification case references an unknown subsystem")
            if not set(case.component_ids).issubset(component_ids):
                raise ValueError("verification case references an unknown architecture component")
            if not set(case.bom_item_ids).issubset(bom_item_ids):
                raise ValueError("verification case references an unknown BOM item")
            for requirement_id in case.requirement_ids:
                declared_method = requirement_map[requirement_id].verification_method
                if declared_method != "not_set" and declared_method != case.method:
                    raise ValueError("verification case method does not match its requirement")
        known_case_ids = set(case_ids)
        for run in self.verification_runs:
            if run.verification_case_id not in known_case_ids:
                raise ValueError("verification run references an unknown verification case")
            if run.plan_revision > len(self.verification_revisions):
                raise ValueError("verification run references an unknown verification plan revision")
        for revision in self.verification_revisions:
            if not set(revision.changed_case_ids).issubset(known_case_ids):
                raise ValueError("verification plan revision references an unknown case")

    def add_verification_cases(self, cases, *, change_summary="Added verification cases"):
        change_summary = _required(change_summary, "change_summary")
        if isinstance(cases, (str, bytes)):
            raise TypeError("cases must be an iterable of VerificationCase records")
        candidates = list(cases)
        if not candidates:
            raise ValueError("at least one verification case is required")
        if any(not isinstance(item, VerificationCase) for item in candidates):
            raise TypeError("all cases must be VerificationCase records")
        existing_ids = {item.verification_case_id for item in self.verification_cases}
        candidate_ids = [item.verification_case_id for item in candidates]
        if len(candidate_ids) != len(set(candidate_ids)) or existing_ids.intersection(candidate_ids):
            raise ValueError("duplicate verification case ID")
        self._validate_verification(self.verification_cases + candidates)
        revision_number = self.verification_revisions[-1].revision + 1 if self.verification_revisions else 1
        revision = VerificationPlanRevision(revision_number, change_summary, tuple(candidate_ids))
        self.verification_cases.extend(candidates)
        self.verification_revisions.append(revision)
        self._revise(change_summary, ("verification_cases",))
        return tuple(candidates)

    def add_verification_case(self, case, *, change_summary="Added verification case"):
        return self.add_verification_cases((case,), change_summary=change_summary)[0]

    @property
    def current_verification_revision(self):
        return self.verification_revisions[-1].revision if self.verification_revisions else 0

    def add_verification_run(self, run):
        """Append a run without changing requirement status or prior run records."""
        if not isinstance(run, VerificationRun):
            raise TypeError("run must be a VerificationRun")
        if any(item.run_id == run.run_id for item in self.verification_runs):
            raise ValueError("verification run ID already exists")
        if not any(item.verification_case_id == run.verification_case_id for item in self.verification_cases):
            raise ValueError("verification run references an unknown verification case")
        if run.plan_revision > self.current_verification_revision:
            raise ValueError("verification run references an unknown verification plan revision")
        self.verification_runs.append(run)
        self.updated_at = _now()
        return run

    def runs_for_case(self, verification_case_id):
        verification_case_id = _valid_id(verification_case_id, "verification_case_id")
        return tuple(item for item in self.verification_runs
                     if item.verification_case_id == verification_case_id)



    def _validate_manufacturing(self):
        component_ids = {x.component_id for x in self.architecture_components}
        bom_ids = {x.bom_item_id for x in self.bom_items}
        operation_ids = {x.operation_id for x in self.manufacturing_operations}
        id_sets = (
            [x.assessment_id for x in self.manufacturing_assessments],
            [x.instruction_id for x in self.work_instructions],
            [x.tooling_id for x in self.tooling_records],
            [x.lot_id for x in self.pilot_lots],
            [x.review_id for x in self.production_readiness_reviews],
        )
        if any(len(ids) != len(set(ids)) for ids in id_sets):
            raise ValueError("duplicate manufacturing record ID")
        sequences = [x.sequence for x in self.manufacturing_operations]
        if len(sequences) != len(set(sequences)):
            raise ValueError("duplicate manufacturing operation sequence")
        for item in self.manufacturing_assessments:
            if not set(item.component_ids).issubset(component_ids) or not set(item.bom_item_ids).issubset(bom_ids):
                raise ValueError("manufacturing assessment references an unknown component or BOM item")
        for item in self.manufacturing_operations:
            if not set(item.bom_item_ids).issubset(bom_ids):
                raise ValueError("manufacturing operation references an unknown BOM item")
        for item in self.work_instructions:
            if item.operation_id not in operation_ids:
                raise ValueError("work instruction references an unknown operation")
        bom_revisions = {x.revision for x in self.bom_revisions}
        product_revisions = {x.revision for x in self.revisions}
        for lot in self.pilot_lots:
            if lot.bom_revision not in bom_revisions or lot.product_revision not in product_revisions:
                raise ValueError("pilot lot references an unknown product or BOM revision")
        assessments = {x.assessment_id for x in self.manufacturing_assessments}
        lots = {x.lot_id for x in self.pilot_lots}
        tooling = {x.tooling_id for x in self.tooling_records}
        for review in self.production_readiness_reviews:
            criteria = {x.criterion_id for x in review.criteria}
            if not set(review.met_criterion_ids).issubset(criteria):
                raise ValueError("readiness review references an unknown criterion")
            if not set(review.assessment_ids).issubset(assessments):
                raise ValueError("readiness review references an unknown assessment")
            if not set(review.pilot_lot_ids).issubset(lots):
                raise ValueError("readiness review references an unknown pilot lot")
            if not set(review.tooling_ids).issubset(tooling):
                raise ValueError("readiness review references unknown tooling")
            if review.decision == "approved":
                if not review.criteria:
                    raise ValueError("production readiness approval requires at least one criterion")
                required = {x.criterion_id for x in review.criteria if x.required}
                if not required.issubset(review.met_criterion_ids):
                    raise ValueError("production readiness cannot be approved with unmet required criteria")
                if any(x.severity == "critical" and x.disposition == "open"
                       for x in self.manufacturing_assessments):
                    raise ValueError("production readiness cannot approve while critical findings remain open")

    def add_manufacturing_assessment(self, assessment, *, change_summary="Recorded manufacturing assessment"):
        change_summary = _required(change_summary, "change_summary")
        if not isinstance(assessment, ManufacturingAssessment):
            raise TypeError("assessment must be a ManufacturingAssessment")
        if any(x.assessment_id == assessment.assessment_id for x in self.manufacturing_assessments):
            raise ValueError("manufacturing assessment ID already exists")
        if not set(assessment.component_ids).issubset({x.component_id for x in self.architecture_components}):
            raise ValueError("assessment references an unknown architecture component")
        if not set(assessment.bom_item_ids).issubset({x.bom_item_id for x in self.bom_items}):
            raise ValueError("assessment references an unknown BOM item")
        self.manufacturing_assessments.append(assessment)
        self._revise(change_summary, ("manufacturing_assessments",))
        return assessment

    def add_manufacturing_operation(self, operation, *, change_summary="Added manufacturing operation"):
        change_summary = _required(change_summary, "change_summary")
        if not isinstance(operation, ManufacturingOperation):
            raise TypeError("operation must be a ManufacturingOperation")
        if any(x.operation_id == operation.operation_id for x in self.manufacturing_operations):
            raise ValueError("manufacturing operation ID already exists")
        if any(x.sequence == operation.sequence for x in self.manufacturing_operations):
            raise ValueError("manufacturing operation sequence already exists")
        if not set(operation.bom_item_ids).issubset({x.bom_item_id for x in self.bom_items}):
            raise ValueError("operation references an unknown BOM item")
        self.manufacturing_operations.append(operation)
        self.manufacturing_operations.sort(key=lambda x: x.sequence)
        self._revise(change_summary, ("manufacturing_operations",))
        return operation

    def add_work_instruction(self, instruction, *, change_summary="Added work instruction"):
        change_summary = _required(change_summary, "change_summary")
        if not isinstance(instruction, WorkInstruction):
            raise TypeError("instruction must be a WorkInstruction")
        if any(x.instruction_id == instruction.instruction_id for x in self.work_instructions):
            raise ValueError("work instruction ID already exists")
        if not any(x.operation_id == instruction.operation_id for x in self.manufacturing_operations):
            raise ValueError("work instruction references an unknown operation")
        if any(x.operation_id == instruction.operation_id and x.revision == instruction.revision
               for x in self.work_instructions):
            raise ValueError("work instruction revision already exists for operation")
        self.work_instructions.append(instruction)
        self._revise(change_summary, ("work_instructions",))
        return instruction

    def add_tooling_record(self, tooling, *, change_summary="Recorded manufacturing tooling"):
        change_summary = _required(change_summary, "change_summary")
        if not isinstance(tooling, ToolingRecord):
            raise TypeError("tooling must be a ToolingRecord")
        if any(x.tooling_id == tooling.tooling_id or x.identifier == tooling.identifier
               for x in self.tooling_records):
            raise ValueError("tooling ID or identifier already exists")
        self.tooling_records.append(tooling)
        self._revise(change_summary, ("tooling_records",))
        return tooling

    def add_pilot_lot(self, lot, *, change_summary="Recorded pilot lot"):
        change_summary = _required(change_summary, "change_summary")
        if not isinstance(lot, PilotLot):
            raise TypeError("lot must be a PilotLot")
        if any(x.lot_id == lot.lot_id or x.lot_number == lot.lot_number for x in self.pilot_lots):
            raise ValueError("pilot lot ID or lot number already exists")
        if lot.bom_revision not in {x.revision for x in self.bom_revisions}:
            raise ValueError("pilot lot references an unknown BOM revision")
        if lot.product_revision not in {x.revision for x in self.revisions}:
            raise ValueError("pilot lot references an unknown product revision")
        self.pilot_lots.append(lot)
        self._revise(change_summary, ("pilot_lots",))
        return lot

    def add_production_readiness_review(self, review, *, change_summary="Recorded production readiness review"):
        change_summary = _required(change_summary, "change_summary")
        if not isinstance(review, ProductionReadinessReview):
            raise TypeError("review must be a ProductionReadinessReview")
        if any(x.review_id == review.review_id for x in self.production_readiness_reviews):
            raise ValueError("production readiness review ID already exists")
        if not set(review.assessment_ids).issubset({x.assessment_id for x in self.manufacturing_assessments}):
            raise ValueError("readiness review references an unknown assessment")
        if not set(review.pilot_lot_ids).issubset({x.lot_id for x in self.pilot_lots}):
            raise ValueError("readiness review references an unknown pilot lot")
        if not set(review.tooling_ids).issubset({x.tooling_id for x in self.tooling_records}):
            raise ValueError("readiness review references unknown tooling")
        criteria = {x.criterion_id for x in review.criteria}
        if not set(review.met_criterion_ids).issubset(criteria):
            raise ValueError("readiness review references an unknown criterion")
        if review.decision == "approved":
            if not review.criteria:
                raise ValueError("production readiness approval requires at least one criterion")
            required = {x.criterion_id for x in review.criteria if x.required}
            if not required.issubset(review.met_criterion_ids):
                raise ValueError("production readiness cannot be approved with unmet required criteria")
            if any(x.severity == "critical" and x.disposition == "open"
                   for x in self.manufacturing_assessments):
                raise ValueError("production readiness cannot approve while critical findings remain open")
        self.production_readiness_reviews.append(review)
        self._revise(change_summary, ("production_readiness_reviews",))
        return review

    def reviews_for_production_readiness(self):
        return tuple(self.production_readiness_reviews)


    def _validate_quality_and_change_control(self):
        requirement_ids = {x.requirement_id for x in self.requirements}
        component_ids = {x.component_id for x in self.architecture_components}
        bom_ids = {x.bom_item_id for x in self.bom_items}
        case_ids = {x.verification_case_id for x in self.verification_cases}
        operation_ids = {x.operation_id for x in self.manufacturing_operations}
        run_ids = {x.run_id for x in self.verification_runs}
        ncr_ids = [x.ncr_id for x in self.nonconformance_reports]
        capa_ids = [x.capa_id for x in self.capa_records]
        request_ids = [x.request_id for x in self.change_requests]
        order_ids = [x.change_order_id for x in self.change_orders]
        if any(len(values) != len(set(values)) for values in (ncr_ids, capa_ids, request_ids, order_ids)):
            raise ValueError("duplicate quality or change-control record ID")
        ncr_set = set(ncr_ids)
        for ncr in self.nonconformance_reports:
            if not set(ncr.requirement_ids).issubset(requirement_ids):
                raise ValueError("NCR references an unknown requirement")
            if not set(ncr.component_ids).issubset(component_ids):
                raise ValueError("NCR references an unknown architecture component")
            if not set(ncr.bom_item_ids).issubset(bom_ids):
                raise ValueError("NCR references an unknown BOM item")
        for capa in self.capa_records:
            if not set(capa.ncr_ids).issubset(ncr_set):
                raise ValueError("CAPA references an unknown NCR")
        for request in self.change_requests:
            if not set(request.requirement_ids).issubset(requirement_ids):
                raise ValueError("change request references an unknown requirement")
            if not set(request.component_ids).issubset(component_ids):
                raise ValueError("change request references an unknown component")
            if not set(request.bom_item_ids).issubset(bom_ids):
                raise ValueError("change request references an unknown BOM item")
            if not set(request.verification_case_ids).issubset(case_ids):
                raise ValueError("change request references an unknown verification case")
            if not set(request.manufacturing_operation_ids).issubset(operation_ids):
                raise ValueError("change request references an unknown manufacturing operation")
        order_requests = set()
        for order in self.change_orders:
            if order.request_id not in request_ids:
                raise ValueError("change order references an unknown change request")
            request = next(x for x in self.change_requests if x.request_id == order.request_id)
            if request.status != "approved":
                raise ValueError("change orders require an approved change request")
            if order.request_id in order_requests:
                raise ValueError("a change request may have only one change order")
            order_requests.add(order.request_id)
            if not set(order.verification_run_ids).issubset(run_ids):
                raise ValueError("change order references an unknown verification run")
            if order.status == "implemented" and order.implemented_product_revision > self.current_revision:
                raise ValueError("change order references a future product revision")

    def add_nonconformance_report(self, report, *, change_summary="Recorded nonconformance"):
        change_summary = _required(change_summary, "change_summary")
        if not isinstance(report, NonconformanceReport):
            raise TypeError("report must be a NonconformanceReport")
        if any(x.ncr_id == report.ncr_id for x in self.nonconformance_reports):
            raise ValueError("NCR ID already exists")
        if not set(report.requirement_ids).issubset({x.requirement_id for x in self.requirements}):
            raise ValueError("NCR references an unknown requirement")
        if not set(report.component_ids).issubset({x.component_id for x in self.architecture_components}):
            raise ValueError("NCR references an unknown component")
        if not set(report.bom_item_ids).issubset({x.bom_item_id for x in self.bom_items}):
            raise ValueError("NCR references an unknown BOM item")
        self.nonconformance_reports.append(report)
        self._revise(change_summary, ("nonconformance_reports",))
        return report

    def add_capa_record(self, capa, *, change_summary="Recorded corrective and preventive action"):
        change_summary = _required(change_summary, "change_summary")
        if not isinstance(capa, CAPARecord):
            raise TypeError("capa must be a CAPARecord")
        if any(x.capa_id == capa.capa_id for x in self.capa_records):
            raise ValueError("CAPA ID already exists")
        if not set(capa.ncr_ids).issubset({x.ncr_id for x in self.nonconformance_reports}):
            raise ValueError("CAPA references an unknown NCR")
        self.capa_records.append(capa)
        self._revise(change_summary, ("capa_records",))
        return capa

    def add_change_request(self, request, *, change_summary="Recorded engineering change request"):
        change_summary = _required(change_summary, "change_summary")
        if not isinstance(request, EngineeringChangeRequest):
            raise TypeError("request must be an EngineeringChangeRequest")
        if request.status not in {"draft", "submitted"}:
            raise ValueError("new change requests must be draft or submitted before review")
        if any(x.request_id == request.request_id for x in self.change_requests):
            raise ValueError("change request ID already exists")
        self.change_requests.append(request)
        try:
            self._validate_quality_and_change_control()
        except Exception:
            self.change_requests.pop()
            raise
        self._revise(change_summary, ("change_requests",))
        return request

    def decide_change_request(self, request_id, decision, decided_by, rationale, *,
                              change_summary="Recorded engineering change decision"):
        change_summary = _required(change_summary, "change_summary")
        request_id = _valid_id(request_id, "change request_id")
        if decision not in {"approved", "rejected"}:
            raise ValueError("change decision must be approved or rejected")
        decided_by = _required(decided_by, "change decision maker")
        rationale = _required(rationale, "change decision rationale")
        index = next((i for i, item in enumerate(self.change_requests)
                      if item.request_id == request_id), None)
        if index is None:
            raise ValueError("change request was not found")
        current = self.change_requests[index]
        if current.status != "submitted":
            raise ValueError("only submitted change requests can receive a decision")
        decided = EngineeringChangeRequest(
            title=current.title, reason=current.reason, requested_by=current.requested_by,
            impact_analysis=current.impact_analysis, requirement_ids=current.requirement_ids,
            component_ids=current.component_ids, bom_item_ids=current.bom_item_ids,
            verification_case_ids=current.verification_case_ids,
            manufacturing_operation_ids=current.manufacturing_operation_ids,
            status=decision, decision_by=decided_by, decision_rationale=rationale,
            request_id=current.request_id, created_at=current.created_at,
        )
        self.change_requests[index] = decided
        try:
            self._validate_quality_and_change_control()
        except Exception:
            self.change_requests[index] = current
            raise
        self._revise(change_summary, ("change_requests",))
        return decided

    def add_change_order(self, order, *, change_summary="Recorded engineering change order"):
        change_summary = _required(change_summary, "change_summary")
        if not isinstance(order, EngineeringChangeOrder):
            raise TypeError("order must be an EngineeringChangeOrder")
        if any(x.change_order_id == order.change_order_id for x in self.change_orders):
            raise ValueError("change order ID already exists")
        if any(x.request_id == order.request_id for x in self.change_orders):
            raise ValueError("a change request may have only one change order")
        request = next((x for x in self.change_requests if x.request_id == order.request_id), None)
        if request is None or request.status != "approved":
            raise ValueError("change orders require an approved change request")
        if not set(order.verification_run_ids).issubset({x.run_id for x in self.verification_runs}):
            raise ValueError("change order references an unknown verification run")
        if order.status == "implemented" and order.implemented_product_revision > self.current_revision:
            raise ValueError("change order references a future product revision")
        self.change_orders.append(order)
        self._revise(change_summary, ("change_orders",))
        return order


    def _validate_lifecycle_gates(self):
        gate_ids = [gate.gate_id for gate in self.lifecycle_gates]
        stages = [gate.stage for gate in self.lifecycle_gates]
        review_ids = [review.review_id for review in self.lifecycle_gate_reviews]
        if len(gate_ids) != len(set(gate_ids)) or len(stages) != len(set(stages)):
            raise ValueError("duplicate lifecycle gate ID or stage")
        if len(review_ids) != len(set(review_ids)):
            raise ValueError("duplicate lifecycle gate review ID")
        gates = {gate.gate_id: gate for gate in self.lifecycle_gates}
        runs = {run.run_id for run in self.verification_runs}
        evidence = {item.evidence_id for run in self.verification_runs for item in run.evidence}
        latest = {}
        for review in self.lifecycle_gate_reviews:
            gate = gates.get(review.gate_id)
            if gate is None:
                raise ValueError("lifecycle review references an unknown gate")
            if latest.get(review.gate_id) == "approved":
                raise ValueError("an approved lifecycle gate cannot be reviewed again")
            criteria = {item.criterion_id: item for item in gate.entry_criteria + gate.exit_criteria}
            if not set(review.met_criterion_ids).issubset(criteria):
                raise ValueError("lifecycle review references an unknown criterion")
            if not set(review.verification_run_ids).issubset(runs):
                raise ValueError("lifecycle review references an unknown verification run")
            if not set(review.evidence_ids).issubset(evidence):
                raise ValueError("lifecycle review references unknown verification evidence")
            if review.decision == "approved":
                required_ids = {item.criterion_id for item in criteria.values() if item.required}
                if not required_ids.issubset(review.met_criterion_ids):
                    raise ValueError("lifecycle gate cannot be approved with unmet required criteria")
                stage_index = LifecycleGate.STAGES.index(gate.stage)
                if stage_index:
                    previous_stage = LifecycleGate.STAGES[stage_index - 1]
                    previous_gate = next((item for item in self.lifecycle_gates if item.stage == previous_stage), None)
                    if previous_gate is None or latest.get(previous_gate.gate_id) != "approved":
                        raise ValueError("previous lifecycle gate must be approved first")
            latest[gate.gate_id] = review.decision

    def add_lifecycle_gate(self, gate, *, change_summary="Defined lifecycle gate"):
        change_summary = _required(change_summary, "change_summary")
        if not isinstance(gate, LifecycleGate):
            raise TypeError("gate must be a LifecycleGate")
        if any(item.gate_id == gate.gate_id for item in self.lifecycle_gates):
            raise ValueError("lifecycle gate ID already exists")
        if any(item.stage == gate.stage for item in self.lifecycle_gates):
            raise ValueError("lifecycle gate stage already exists")
        self.lifecycle_gates.append(gate)
        self._revise(change_summary, ("lifecycle_gates",))
        return gate

    def add_lifecycle_gate_review(self, review, *, change_summary="Recorded lifecycle gate review"):
        change_summary = _required(change_summary, "change_summary")
        if not isinstance(review, LifecycleGateReview):
            raise TypeError("review must be a LifecycleGateReview")
        if any(item.review_id == review.review_id for item in self.lifecycle_gate_reviews):
            raise ValueError("lifecycle gate review ID already exists")
        previous_decision = next((item.decision for item in reversed(self.lifecycle_gate_reviews)
            if item.gate_id == review.gate_id), None)
        if previous_decision == "approved":
            raise ValueError("an approved lifecycle gate cannot be reviewed again")
        gate = next((item for item in self.lifecycle_gates if item.gate_id == review.gate_id), None)
        if gate is None:
            raise ValueError("lifecycle review references an unknown gate")
        criteria = {item.criterion_id: item for item in gate.entry_criteria + gate.exit_criteria}
        if not set(review.met_criterion_ids).issubset(criteria):
            raise ValueError("lifecycle review references an unknown criterion")
        run_ids = {item.run_id for item in self.verification_runs}
        if not set(review.verification_run_ids).issubset(run_ids):
            raise ValueError("lifecycle review references an unknown verification run")
        evidence_ids = {item.evidence_id for run in self.verification_runs for item in run.evidence}
        if not set(review.evidence_ids).issubset(evidence_ids):
            raise ValueError("lifecycle review references unknown verification evidence")
        if review.decision == "approved":
            required_ids = {item.criterion_id for item in criteria.values() if item.required}
            if not required_ids.issubset(review.met_criterion_ids):
                raise ValueError("lifecycle gate cannot be approved with unmet required criteria")
            stage_index = LifecycleGate.STAGES.index(gate.stage)
            if stage_index:
                previous_stage = LifecycleGate.STAGES[stage_index - 1]
                previous_gate = next((item for item in self.lifecycle_gates if item.stage == previous_stage), None)
                latest = next((item.decision for item in reversed(self.lifecycle_gate_reviews)
                    if previous_gate is not None and item.gate_id == previous_gate.gate_id), None)
                if previous_gate is None or latest != "approved":
                    raise ValueError("previous lifecycle gate must be approved first")
        self.lifecycle_gate_reviews.append(review)
        self._revise(change_summary, ("lifecycle_gate_reviews",))
        return review

    def reviews_for_gate(self, gate_id):
        gate_id = _valid_id(gate_id, "gate_id")
        return tuple(item for item in self.lifecycle_gate_reviews if item.gate_id == gate_id)

    def add_bom_items(self, items, *, change_summary="Added BOM items"):
        change_summary = _required(change_summary, "change_summary")
        if isinstance(items, (str, bytes)):
            raise TypeError("items must be an iterable of BOMItem records")
        candidates = list(items)
        if not candidates:
            raise ValueError("at least one BOM item is required")
        if any(not isinstance(item, BOMItem) for item in candidates):
            raise TypeError("all items must be BOMItem records")
        existing_ids = {item.bom_item_id for item in self.bom_items}
        candidate_ids = [item.bom_item_id for item in candidates]
        if len(candidate_ids) != len(set(candidate_ids)) or existing_ids.intersection(candidate_ids):
            raise ValueError("duplicate BOM item ID")
        architecture_ids = {item.component_id for item in self.architecture_components}
        if any(item.component_id not in architecture_ids for item in candidates):
            raise ValueError("BOM item references an unknown architecture component")
        all_items = self.bom_items + candidates
        all_ids = {item.bom_item_id for item in all_items}
        if any(item.bom_item_id in item.alternate_item_ids for item in all_items):
            raise ValueError("BOM item cannot be its own alternate")
        if any(not set(item.alternate_item_ids).issubset(all_ids) for item in all_items):
            raise ValueError("BOM item references an unknown alternate item")
        designators = [d for item in all_items for d in item.reference_designators]
        if len(designators) != len(set(designators)):
            raise ValueError("duplicate reference designator across BOM items")
        self.bom_items.extend(candidates)
        revision_number = self.bom_revisions[-1].revision + 1 if self.bom_revisions else 1
        self.bom_revisions.append(BOMRevision(revision_number, change_summary, tuple(candidate_ids)))
        self._revise(change_summary, ("bom_items",))
        return tuple(candidates)

    def add_bom_item(self, item, *, change_summary="Added BOM item"):
        return self.add_bom_items((item,), change_summary=change_summary)[0]

    @property
    def current_bom_revision(self):
        return self.bom_revisions[-1].revision if self.bom_revisions else 0

    def _revise(self, summary, fields):
        number = self.revisions[-1].revision + 1 if self.revisions else 1
        self.revisions.append(ProductRevision(number, summary, tuple(fields)))
        self.updated_at = _now()

    @property
    def current_revision(self):
        return self.revisions[-1].revision if self.revisions else 0

    def add_requirement(self, requirement, *, change_summary="Added product requirement"):
        change_summary = _required(change_summary, "change_summary")
        if not isinstance(requirement, ProductRequirement):
            raise TypeError("requirement must be a ProductRequirement")
        if any(x.requirement_id == requirement.requirement_id for x in self.requirements):
            raise ValueError("requirement ID already exists")
        self.requirements.append(requirement)
        self._revise(change_summary, ("requirements",))
        return requirement

    def add_specification(self, specification, *, change_summary="Added product specification"):
        change_summary = _required(change_summary, "change_summary")
        if not isinstance(specification, ProductSpecification):
            raise TypeError("specification must be a ProductSpecification")
        if any(x.specification_id == specification.specification_id for x in self.specifications):
            raise ValueError("specification ID already exists")
        self.specifications.append(specification)
        self._revise(change_summary, ("specifications",))
        return specification

    def update_details(self, *, change_summary, name=None, description=None, family=None, status=None):
        change_summary = _required(change_summary, "change_summary")
        updates = {}
        for key, value in (("name", name), ("description", description), ("family", family), ("status", status)):
            if value is None:
                continue
            if key == "status" and value not in {"concept", "feasibility", "development", "archived"}:
                raise ValueError("unsupported product status")
            updates[key] = _required(value, key, key != "name")
        changed = [key for key, value in updates.items() if getattr(self, key) != value]
        if changed:
            for key in changed:
                setattr(self, key, updates[key])
            self._revise(change_summary, changed)
        return self

    def to_dict(self):
        self._validate_architecture()
        self._validate_bom()
        self._validate_verification()
        self._validate_lifecycle_gates()
        self._validate_manufacturing()
        self._validate_quality_and_change_control()
        return {"schema_version": 1, "product_id": self.product_id, "name": self.name,
                "product_type": self.product_type, "description": self.description,
                "family": self.family, "status": self.status, "created_at": self.created_at,
                "updated_at": self.updated_at,
                "requirements": [x.to_dict() for x in self.requirements],
                "specifications": [x.to_dict() for x in self.specifications],
                "revisions": [x.to_dict() for x in self.revisions],
                "subsystems": [x.to_dict() for x in self.subsystems],
                "architecture_components": [x.to_dict() for x in self.architecture_components],
                "bom_items": [x.to_dict() for x in self.bom_items],
                "bom_revisions": [x.to_dict() for x in self.bom_revisions],
                "verification_cases": [x.to_dict() for x in self.verification_cases],
                "verification_revisions": [x.to_dict() for x in self.verification_revisions],
                "verification_runs": [x.to_dict() for x in self.verification_runs],
                "lifecycle_gates": [x.to_dict() for x in self.lifecycle_gates],
                "lifecycle_gate_reviews": [x.to_dict() for x in self.lifecycle_gate_reviews],
                "manufacturing_assessments": [x.to_dict() for x in self.manufacturing_assessments],
                "manufacturing_operations": [x.to_dict() for x in self.manufacturing_operations],
                "work_instructions": [x.to_dict() for x in self.work_instructions],
                "tooling_records": [x.to_dict() for x in self.tooling_records],
                "pilot_lots": [x.to_dict() for x in self.pilot_lots],
                "production_readiness_reviews": [x.to_dict() for x in self.production_readiness_reviews],
                "nonconformance_reports": [x.to_dict() for x in self.nonconformance_reports],
                "capa_records": [x.to_dict() for x in self.capa_records],
                "change_requests": [x.to_dict() for x in self.change_requests],
                "change_orders": [x.to_dict() for x in self.change_orders]}

    @classmethod
    def from_dict(cls, data):
        values = dict(data)
        version = values.pop("schema_version", 1)
        if type(version) is not int or version != 1:
            raise ValueError("unsupported TACTO product schema version")
        return cls(**values)
