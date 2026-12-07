"""Explicit bindings between logical netlist instances and parametric layout objects.

The bridge maps netlist references to existing qubit/coupler geometry by caller
declaration. It does not infer placement from component kinds or apply PDK rules.
"""
from dataclasses import dataclass

from .layout import QuantumChipLayout
from .netlist import Netlist


@dataclass(frozen=True)
class NetlistLayoutBinding:
    """Caller-declared link from one logical component to one layout object."""

    component_reference: str
    geometry_kind: str
    geometry_identifier: str

    def __post_init__(self):
        for name in ("component_reference", "geometry_identifier"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError("{} must be a non-empty string".format(name))
            object.__setattr__(self, name, value.strip())
        if self.geometry_kind not in ("qubit", "coupler"):
            raise ValueError("geometry_kind must be qubit or coupler")

    def as_dict(self):
        return {
            "component_reference": self.component_reference,
            "geometry_kind": self.geometry_kind,
            "geometry_identifier": self.geometry_identifier,
        }


@dataclass(frozen=True)
class NetlistPlacementIssue:
    code: str
    message: str
    objects: tuple = ()

    def as_dict(self):
        return {"code": self.code, "message": self.message, "objects": list(self.objects)}


@dataclass(frozen=True)
class NetlistPlacementReport:
    passed: bool
    netlist_name: str
    layout_width_um: float
    layout_height_um: float
    bindings: tuple
    resolved_geometry: tuple
    errors: tuple
    warnings: tuple

    def as_dict(self):
        return {
            "passed": self.passed,
            "netlist_name": self.netlist_name,
            "layout": {
                "width_um": self.layout_width_um,
                "height_um": self.layout_height_um,
            },
            "bindings": [item.as_dict() for item in self.bindings],
            "resolved_geometry": list(self.resolved_geometry),
            "errors": [item.as_dict() for item in self.errors],
            "warnings": list(self.warnings),
            "scope": "explicit_logical_to_parametric_geometry_binding_only",
        }


def validate_netlist_placement(netlist, layout, bindings):
    """Validate a complete explicit mapping to existing qubit/coupler objects.

    Every logical component must be bound exactly once. Each geometry object
    may be assigned to at most one component. Unused layout objects are allowed
    and reported as warnings. Logical component kinds are not used to infer a
    geometry type; the caller declares that choice in each binding.
    """
    if not isinstance(netlist, Netlist):
        raise TypeError("netlist must be a Netlist")
    if not isinstance(layout, QuantumChipLayout):
        raise TypeError("layout must be a QuantumChipLayout")
    try:
        bindings = tuple(bindings)
    except TypeError:
        raise TypeError("bindings must be an iterable of NetlistLayoutBinding values")
    if any(not isinstance(item, NetlistLayoutBinding) for item in bindings):
        raise TypeError("bindings must contain NetlistLayoutBinding values")

    errors = []
    warnings = []
    logical_report = netlist.validate()
    for issue in logical_report.errors:
        errors.append(NetlistPlacementIssue(
            "invalid_netlist:" + issue.code, issue.message, issue.objects
        ))

    geometry_objects = {
        "qubit": layout.qubits,
        "coupler": layout.couplers,
    }
    component_refs = {item.reference for item in netlist.components}
    seen_components = set()
    seen_geometry = set()
    resolved = []

    for binding in bindings:
        reference = binding.component_reference
        geometry_key = (binding.geometry_kind, binding.geometry_identifier)
        if reference not in component_refs:
            errors.append(NetlistPlacementIssue(
                "unknown_component", "binding references an unknown netlist component",
                (reference,),
            ))
        if reference in seen_components:
            errors.append(NetlistPlacementIssue(
                "duplicate_component_binding", "logical component has multiple geometry bindings",
                (reference,),
            ))
        else:
            seen_components.add(reference)

        if geometry_key in seen_geometry:
            errors.append(NetlistPlacementIssue(
                "duplicate_geometry_binding", "one layout object is assigned to multiple components",
                geometry_key,
            ))
        else:
            seen_geometry.add(geometry_key)

        geometry = geometry_objects[binding.geometry_kind].get(binding.geometry_identifier)
        if geometry is None:
            errors.append(NetlistPlacementIssue(
                "unknown_geometry", "binding references an unknown layout object",
                geometry_key,
            ))
            continue
        if binding.geometry_kind == "qubit":
            resolved.append({
                "component_reference": reference,
                "geometry_kind": "qubit",
                "geometry_identifier": binding.geometry_identifier,
                "x_um": geometry.x_um,
                "y_um": geometry.y_um,
                "diameter_um": geometry.diameter_um,
                "placement_kind": geometry.kind,
            })
        else:
            resolved.append({
                "component_reference": reference,
                "geometry_kind": "coupler",
                "geometry_identifier": binding.geometry_identifier,
                "source": geometry.source,
                "target": geometry.target,
                "width_um": geometry.width_um,
            })

    for reference in sorted(component_refs - seen_components):
        errors.append(NetlistPlacementIssue(
            "missing_component_binding", "logical component has no physical geometry binding",
            (reference,),
        ))

    layout_report = layout.check()
    for violation in layout_report.violations:
        errors.append(NetlistPlacementIssue(
            "layout:" + violation.code, violation.message, violation.objects
        ))

    unused_qubits = set(layout.qubits) - {
        item.geometry_identifier for item in bindings if item.geometry_kind == "qubit"
    }
    unused_couplers = set(layout.couplers) - {
        item.geometry_identifier for item in bindings if item.geometry_kind == "coupler"
    }
    if unused_qubits or unused_couplers:
        warnings.append(
            "Unbound layout objects remain: {} qubits, {} couplers.".format(
                len(unused_qubits), len(unused_couplers)
            )
        )
    warnings.extend(logical_report.warnings)
    warnings.extend(layout_report.warnings)
    warnings.append(
        "Bindings are caller-declared; no placement inference, electrical sign-off or PDK rule evaluation is performed."
    )

    errors = sorted(errors, key=lambda item: (item.code, item.objects, item.message))
    ordered_bindings = tuple(sorted(
        bindings,
        key=lambda item: (
            item.component_reference, item.geometry_kind, item.geometry_identifier
        ),
    ))
    ordered_resolved = tuple(sorted(
        resolved,
        key=lambda item: (
            item["component_reference"], item["geometry_kind"],
            item["geometry_identifier"],
        ),
    ))
    return NetlistPlacementReport(
        not errors,
        netlist.name,
        layout.width_um,
        layout.height_um,
        ordered_bindings,
        ordered_resolved,
        tuple(errors),
        tuple(dict.fromkeys(warnings)),
    )
