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
        self._validate_architecture()
        self._validate_bom()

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
                "bom_revisions": [x.to_dict() for x in self.bom_revisions]}

    @classmethod
    def from_dict(cls, data):
        values = dict(data)
        version = values.pop("schema_version", 1)
        if type(version) is not int or version != 1:
            raise ValueError("unsupported TACTO product schema version")
        return cls(**values)
