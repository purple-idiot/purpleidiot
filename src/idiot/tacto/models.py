"""TACTO product-definition records."""
import math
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

    def __post_init__(self):
        self.requirement_id = _valid_id(self.requirement_id, "requirement_id")
        self.title = _required(self.title, "title")
        self.statement = _required(self.statement, "statement")
        self.source = _required(self.source, "source", True)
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
        for records, attr in ((self.requirements, "requirement_id"), (self.specifications, "specification_id"), (self.revisions, "revision_id")):
            ids = [getattr(x, attr) for x in records]
            if len(ids) != len(set(ids)):
                raise ValueError("duplicate record ID")
        if [item.revision for item in self.revisions] != list(range(1, len(self.revisions) + 1)):
            raise ValueError("product revision history must be sequential starting at 1")

    def _revise(self, summary, fields):
        number = self.revisions[-1].revision + 1 if self.revisions else 1
        self.revisions.append(ProductRevision(number, summary, tuple(fields)))
        self.updated_at = _now()

    @property
    def current_revision(self):
        return self.revisions[-1].revision if self.revisions else 0

    def add_requirement(self, requirement, *, change_summary="Added product requirement"):
        if not isinstance(requirement, ProductRequirement):
            raise TypeError("requirement must be a ProductRequirement")
        if any(x.requirement_id == requirement.requirement_id for x in self.requirements):
            raise ValueError("requirement ID already exists")
        self.requirements.append(requirement)
        self._revise(change_summary, ("requirements",))
        return requirement

    def add_specification(self, specification, *, change_summary="Added product specification"):
        if not isinstance(specification, ProductSpecification):
            raise TypeError("specification must be a ProductSpecification")
        if any(x.specification_id == specification.specification_id for x in self.specifications):
            raise ValueError("specification ID already exists")
        self.specifications.append(specification)
        self._revise(change_summary, ("specifications",))
        return specification

    def update_details(self, *, change_summary, name=None, description=None, family=None, status=None):
        changed = []
        for key, value in (("name", name), ("description", description), ("family", family), ("status", status)):
            if value is None:
                continue
            if key == "status" and value not in {"concept", "feasibility", "development", "archived"}:
                raise ValueError("unsupported product status")
            value = _required(value, key, key != "name")
            if getattr(self, key) != value:
                setattr(self, key, value)
                changed.append(key)
        if changed:
            self._revise(change_summary, changed)
        return self

    def to_dict(self):
        return {"schema_version": 1, "product_id": self.product_id, "name": self.name,
                "product_type": self.product_type, "description": self.description,
                "family": self.family, "status": self.status, "created_at": self.created_at,
                "updated_at": self.updated_at,
                "requirements": [x.to_dict() for x in self.requirements],
                "specifications": [x.to_dict() for x in self.specifications],
                "revisions": [x.to_dict() for x in self.revisions]}

    @classmethod
    def from_dict(cls, data):
        values = dict(data)
        version = values.pop("schema_version", 1)
        if type(version) is not int or version != 1:
            raise ValueError("unsupported TACTO product schema version")
        return cls(**values)
