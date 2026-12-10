"""Versioned, process-neutral physical chip specification for Quenting Q13.

This model captures engineering intent and physical geometry independently of a
specific foundry PDK. It validates structure and die bounds; it does not infer
process rules, perform DRC/LVS, solve electromagnetic fields, or certify a mask.
"""
import hashlib
import json
import math
from dataclasses import dataclass, field


CHIP_SPEC_SCHEMA_VERSION = "1.0"
_COMPONENT_KINDS = frozenset({
    "transmon", "capacitor", "junction", "resonator", "coupler",
    "feedline", "bond_pad", "ground", "keepout", "alignment_mark",
    "port", "other",
})
_PRIMITIVE_KINDS = frozenset({"polygon", "path", "circle", "rectangle"})
_LAYER_ROLES = frozenset({
    "metal", "junction", "dielectric", "ground", "keepout", "annotation",
    "substrate", "via", "other",
})


def _text(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("{} must be a non-empty string".format(label))
    return value.strip()


def _number(value, label, positive=False, nonnegative=False):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError("{} must be a finite number".format(label))
    value = float(value)
    if positive and value <= 0:
        raise ValueError("{} must be positive".format(label))
    if nonnegative and value < 0:
        raise ValueError("{} must be non-negative".format(label))
    return value


def _json_object(value, label):
    if not isinstance(value, dict):
        raise TypeError("{} must be a dictionary".format(label))
    try:
        normalized = json.loads(json.dumps(value, sort_keys=True, allow_nan=False))
    except (TypeError, ValueError) as exc:
        raise ValueError("{} must contain finite JSON-compatible values".format(label)) from exc
    return normalized


def _points(value, label, minimum):
    try:
        points = tuple(tuple(point) for point in value)
    except (TypeError, ValueError) as exc:
        raise TypeError("{} must be an iterable of coordinate pairs".format(label)) from exc
    if len(points) < minimum:
        raise ValueError("{} requires at least {} points".format(label, minimum))
    normalized = []
    for point in points:
        if len(point) != 2:
            raise ValueError("{} coordinates must be pairs".format(label))
        normalized.append((
            _number(point[0], label + " x"),
            _number(point[1], label + " y"),
        ))
    return tuple(normalized)


@dataclass(frozen=True)
class PhysicalPrimitive:
    """One physical shape with an explicit process-neutral layer role.

    polygon: three or more vertices; path: two or more centreline points and width;
    circle: one centre point and radius; rectangle: two opposite corners.
    """
    primitive_id: str
    kind: str
    layer_role: str
    points: tuple
    width_um: float = 0.0
    radius_um: float = 0.0
    metadata: dict = field(default_factory=dict)

    def __post_init__(self):
        object.__setattr__(self, "primitive_id", _text(self.primitive_id, "primitive_id"))
        if self.kind not in _PRIMITIVE_KINDS:
            raise ValueError("unsupported physical primitive kind")
        if self.layer_role not in _LAYER_ROLES:
            raise ValueError("unsupported process-neutral layer_role")
        minimum = {"polygon": 3, "path": 2, "circle": 1, "rectangle": 2}[self.kind]
        points = _points(self.points, "primitive points", minimum)
        if self.kind == "circle" and len(points) != 1:
            raise ValueError("circle requires exactly one centre point")
        if self.kind == "rectangle" and len(points) != 2:
            raise ValueError("rectangle requires exactly two opposite corners")
        if self.kind == "path":
            object.__setattr__(self, "width_um", _number(self.width_um, "path width", positive=True))
        elif self.width_um not in (0, 0.0):
            raise ValueError("width_um is only valid for path primitives")
        if self.kind == "circle":
            object.__setattr__(self, "radius_um", _number(self.radius_um, "circle radius", positive=True))
        elif self.radius_um not in (0, 0.0):
            raise ValueError("radius_um is only valid for circle primitives")
        if self.kind == "rectangle":
            (x1, y1), (x2, y2) = points
            if x1 == x2 or y1 == y2:
                raise ValueError("rectangle must have non-zero width and height")
        object.__setattr__(self, "points", points)
        object.__setattr__(self, "metadata", _json_object(self.metadata, "primitive metadata"))

    def bounds(self):
        if self.kind == "circle":
            (x, y), = self.points
            return (x - self.radius_um, y - self.radius_um,
                    x + self.radius_um, y + self.radius_um)
        xs = [point[0] for point in self.points]
        ys = [point[1] for point in self.points]
        pad = self.width_um / 2.0 if self.kind == "path" else 0.0
        return (min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad)

    def as_dict(self):
        return {
            "primitive_id": self.primitive_id, "kind": self.kind,
            "layer_role": self.layer_role,
            "points": [list(point) for point in self.points],
            "width_um": self.width_um, "radius_um": self.radius_um,
            "metadata": self.metadata,
        }


@dataclass(frozen=True)
class ChipComponent:
    """A named physical device/component and its geometric representation."""
    component_id: str
    kind: str
    primitives: tuple
    terminals: tuple = ()
    parameters: dict = field(default_factory=dict)

    def __post_init__(self):
        object.__setattr__(self, "component_id", _text(self.component_id, "component_id"))
        if self.kind not in _COMPONENT_KINDS:
            raise ValueError("unsupported chip component kind")
        primitives = tuple(self.primitives)
        if not primitives or any(not isinstance(item, PhysicalPrimitive) for item in primitives):
            raise ValueError("component requires one or more PhysicalPrimitive values")
        if len({item.primitive_id for item in primitives}) != len(primitives):
            raise ValueError("primitive identifiers must be unique within a component")
        terminals = tuple(_text(item, "terminal") for item in self.terminals)
        if len(set(terminals)) != len(terminals):
            raise ValueError("component terminals must be unique")
        object.__setattr__(self, "primitives", primitives)
        object.__setattr__(self, "terminals", terminals)
        object.__setattr__(self, "parameters", _json_object(self.parameters, "component parameters"))

    def as_dict(self):
        return {
            "component_id": self.component_id, "kind": self.kind,
            "primitives": [item.as_dict() for item in self.primitives],
            "terminals": list(self.terminals), "parameters": self.parameters,
        }


@dataclass(frozen=True)
class ChipNet:
    """Explicit electrical connectivity between component terminals."""
    net_id: str
    terminals: tuple

    def __post_init__(self):
        object.__setattr__(self, "net_id", _text(self.net_id, "net_id"))
        terminals = tuple(_text(item, "net terminal reference") for item in self.terminals)
        if len(terminals) < 2:
            raise ValueError("a chip net must connect at least two terminals")
        if len(set(terminals)) != len(terminals):
            raise ValueError("a chip net must not repeat a terminal")
        for item in terminals:
            if "." not in item:
                raise ValueError("terminal references must use component_id.terminal_id")
        object.__setattr__(self, "terminals", terminals)

    def as_dict(self):
        return {"net_id": self.net_id, "terminals": list(self.terminals)}


@dataclass(frozen=True)
class ChipSpecification:
    """Complete, versioned process-neutral chip design intent."""
    design_id: str
    revision: str
    name: str
    die_width_um: float
    die_height_um: float
    components: tuple
    nets: tuple
    process_assumptions: dict = field(default_factory=dict)
    provenance: dict = field(default_factory=dict)
    schema_version: str = CHIP_SPEC_SCHEMA_VERSION
    units: str = "um"

    def __post_init__(self):
        for name in ("design_id", "revision", "name"):
            object.__setattr__(self, name, _text(getattr(self, name), name))
        if self.schema_version != CHIP_SPEC_SCHEMA_VERSION:
            raise ValueError("unsupported chip specification schema version")
        if self.units != "um":
            raise ValueError("chip specification coordinates must use um")
        object.__setattr__(self, "die_width_um", _number(
            self.die_width_um, "die_width_um", positive=True))
        object.__setattr__(self, "die_height_um", _number(
            self.die_height_um, "die_height_um", positive=True))
        components = tuple(self.components)
        nets = tuple(self.nets)
        if not components or any(not isinstance(item, ChipComponent) for item in components):
            raise ValueError("chip specification requires ChipComponent values")
        if any(not isinstance(item, ChipNet) for item in nets):
            raise TypeError("nets must contain ChipNet values")
        component_ids = [item.component_id for item in components]
        if len(set(component_ids)) != len(component_ids):
            raise ValueError("component identifiers must be unique")
        net_ids = [item.net_id for item in nets]
        if len(set(net_ids)) != len(net_ids):
            raise ValueError("net identifiers must be unique")
        primitive_ids = set()
        terminals = set()
        for component in components:
            for primitive in component.primitives:
                key = (component.component_id, primitive.primitive_id)
                if key in primitive_ids:
                    raise ValueError("primitive identifiers must be unique per component")
                primitive_ids.add(key)
                x0, y0, x1, y1 = primitive.bounds()
                if x0 < 0 or y0 < 0 or x1 > self.die_width_um or y1 > self.die_height_um:
                    raise ValueError("primitive {}.{} exceeds die outline".format(
                        component.component_id, primitive.primitive_id))
            terminals.update("{}.{}".format(component.component_id, terminal)
                             for terminal in component.terminals)
        used = set()
        for net in nets:
            for terminal in net.terminals:
                if terminal not in terminals:
                    raise ValueError("net {} references unknown terminal {}".format(
                        net.net_id, terminal))
                if terminal in used:
                    raise ValueError("terminal {} is assigned to more than one net".format(terminal))
                used.add(terminal)
        object.__setattr__(self, "components", components)
        object.__setattr__(self, "nets", nets)
        object.__setattr__(self, "process_assumptions", _json_object(
            self.process_assumptions, "process_assumptions"))
        object.__setattr__(self, "provenance", _json_object(self.provenance, "provenance"))

    def as_dict(self):
        return {
            "schema_version": self.schema_version, "design_id": self.design_id,
            "revision": self.revision, "name": self.name, "units": self.units,
            "die_width_um": self.die_width_um, "die_height_um": self.die_height_um,
            "components": [item.as_dict() for item in self.components],
            "nets": [item.as_dict() for item in self.nets],
            "process_assumptions": self.process_assumptions,
            "provenance": self.provenance,
            "scope": "process_neutral_chip_design_intent_not_fabrication_signoff",
        }

    def canonical_json(self):
        return json.dumps(self.as_dict(), sort_keys=True, separators=(",", ":"),
                          ensure_ascii=True, allow_nan=False)

    def digest(self):
        return hashlib.sha256(self.canonical_json().encode("utf-8")).hexdigest()

    @classmethod
    def from_dict(cls, value):
        if not isinstance(value, dict):
            raise TypeError("chip specification document must be a mapping")
        if value.get("schema_version") != CHIP_SPEC_SCHEMA_VERSION:
            raise ValueError("unsupported chip specification schema version")
        components = []
        for component in value.get("components", []):
            primitives = tuple(PhysicalPrimitive(
                item["primitive_id"], item["kind"], item["layer_role"],
                tuple(tuple(point) for point in item["points"]),
                item.get("width_um", 0.0), item.get("radius_um", 0.0),
                item.get("metadata", {}),
            ) for item in component["primitives"])
            components.append(ChipComponent(
                component["component_id"], component["kind"], primitives,
                tuple(component.get("terminals", ())), component.get("parameters", {}),
            ))
        nets = tuple(ChipNet(item["net_id"], tuple(item["terminals"]))
                     for item in value.get("nets", []))
        return cls(
            value["design_id"], value["revision"], value["name"],
            value["die_width_um"], value["die_height_um"],
            tuple(components), nets, value.get("process_assumptions", {}),
            value.get("provenance", {}), value["schema_version"], value.get("units", "um"),
        )
