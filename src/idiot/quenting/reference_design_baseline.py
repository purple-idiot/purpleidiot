"""Explicit, provider-neutral reference design baseline for Q12.1.

Synthetic inputs are classified explicitly. No vendor, foundry, PDK, instrument,
physical verification or qualification is inferred.
"""
import hashlib
import json
from dataclasses import dataclass

from .models import SUPPORTED_PLATFORMS
from .netlist import Netlist
from .platforms import platform_parameters
from .layout import QuantumChipLayout

REFERENCE_DESIGN_BASELINE_SCHEMA_VERSION = "1.0"
_REQUIRED_EXTERNAL_DEPENDENCIES = ("vendor", "foundry", "pdk", "instrument", "drc_lvs_engine")
_ALLOWED_DEPENDENCY_STATES = frozenset(("selected", "unselected", "unavailable"))


def _text(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("{} must be a non-empty string".format(label))
    return value.strip()


def _json_mapping(value, label):
    if not isinstance(value, dict):
        raise TypeError("{} must be a dictionary".format(label))
    try:
        return json.loads(json.dumps(value, sort_keys=True, allow_nan=False))
    except (TypeError, ValueError) as exc:
        raise ValueError("{} must contain finite JSON-compatible data".format(label)) from exc


def _layout_dict(layout):
    return {
        "units": "um", "width_um": layout.width_um,
        "height_um": layout.height_um, "min_spacing_um": layout.min_spacing_um,
        "qubits": [
            {"identifier": item.identifier, "x_um": item.x_um, "y_um": item.y_um,
             "diameter_um": item.diameter_um, "kind": item.kind}
            for item in sorted(layout.qubits.values(), key=lambda item: item.identifier)
        ],
        "couplers": [
            {"identifier": item.identifier, "source": item.source,
             "target": item.target, "width_um": item.width_um}
            for item in sorted(layout.couplers.values(), key=lambda item: item.identifier)
        ],
        "scope": "technology_neutral_parametric_planning_only",
    }


@dataclass(frozen=True)
class ReferenceDesignBaseline:
    """Versioned reference case binding platform, logical netlist and layout."""

    design_id: str
    revision: str
    platform_id: str
    qubit_count: int
    connectivity: tuple
    platform_parameters: dict
    parameter_units: dict
    netlist: Netlist
    layout: QuantumChipLayout
    toolchain: dict
    design_constraints: dict
    workflow_stages: tuple
    external_dependencies: tuple
    evidence_classification: str = "synthetic"
    schema_version: str = REFERENCE_DESIGN_BASELINE_SCHEMA_VERSION

    def __post_init__(self):
        for name in ("design_id", "revision", "platform_id", "evidence_classification"):
            object.__setattr__(self, name, _text(getattr(self, name), name))
        if self.schema_version != REFERENCE_DESIGN_BASELINE_SCHEMA_VERSION:
            raise ValueError("unsupported reference design baseline schema version")
        if isinstance(self.qubit_count, bool) or not isinstance(self.qubit_count, int) or self.qubit_count < 1:
            raise ValueError("qubit_count must be a positive integer")
        edges = []
        try:
            raw_edges = tuple(self.connectivity)
        except TypeError as exc:
            raise TypeError("connectivity must be iterable") from exc
        for edge in raw_edges:
            if not isinstance(edge, (tuple, list)) or len(edge) != 2:
                raise ValueError("connectivity entries must be pairs")
            a, b = edge
            if (isinstance(a, bool) or isinstance(b, bool) or
                    not isinstance(a, int) or not isinstance(b, int)):
                raise TypeError("connectivity indices must be integers")
            if a == b or min(a, b) < 0 or max(a, b) >= self.qubit_count:
                raise ValueError("connectivity references invalid qubits")
            edges.append((min(a, b), max(a, b)))
        if len(edges) != len(set(edges)):
            raise ValueError("connectivity contains duplicate edges")
        object.__setattr__(self, "connectivity", tuple(sorted(edges)))
        object.__setattr__(self, "platform_parameters",
                           _json_mapping(self.platform_parameters, "platform_parameters"))
        object.__setattr__(self, "parameter_units",
                           _json_mapping(self.parameter_units, "parameter_units"))
        object.__setattr__(self, "toolchain", _json_mapping(self.toolchain, "toolchain"))
        object.__setattr__(self, "design_constraints", _json_mapping(self.design_constraints, "design_constraints"))
        stages = tuple(_json_mapping(item, "workflow stage") for item in self.workflow_stages)
        object.__setattr__(self, "workflow_stages", tuple(sorted(stages, key=lambda item: str(item.get("name", "")))))
        dependencies = tuple(_json_mapping(item, "external dependency")
                             for item in self.external_dependencies)
        object.__setattr__(self, "external_dependencies", tuple(sorted(dependencies, key=lambda item: str(item.get("kind", "")))))
        if not isinstance(self.netlist, Netlist):
            raise TypeError("netlist must be a Quenting Netlist")
        if not isinstance(self.layout, QuantumChipLayout):
            raise TypeError("layout must be a Quenting QuantumChipLayout")

    def as_dict(self):
        return {
            "schema_version": self.schema_version,
            "design_id": self.design_id, "revision": self.revision,
            "platform_id": self.platform_id, "qubit_count": self.qubit_count,
            "connectivity": [list(edge) for edge in self.connectivity],
            "platform_parameters": self.platform_parameters,
            "parameter_units": self.parameter_units,
            "netlist": self.netlist.as_dict(),
            "netlist_digest": self.netlist.digest(),
            "layout": _layout_dict(self.layout),
            "toolchain": self.toolchain,
            "design_constraints": self.design_constraints,
            "workflow_stages": list(self.workflow_stages),
            "external_dependencies": list(self.external_dependencies),
            "evidence_classification": self.evidence_classification,
            "scope": "software_reference_baseline_not_physical_qualification",
        }

    def canonical_json(self):
        return json.dumps(self.as_dict(), sort_keys=True, separators=(",", ":"),
                          ensure_ascii=True, allow_nan=False)

    def digest(self):
        return hashlib.sha256(self.canonical_json().encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class ReferenceDesignValidationReport:
    passed: bool
    design_id: str
    revision: str
    baseline_digest: str
    errors: tuple
    warnings: tuple

    def as_dict(self):
        return {
            "passed": self.passed, "design_id": self.design_id,
            "revision": self.revision, "baseline_digest": self.baseline_digest,
            "errors": list(self.errors), "warnings": list(self.warnings),
            "scope": "reference_baseline_contract_validation_only",
        }


def validate_reference_design_baseline(baseline):
    """Validate a declared baseline without selecting or contacting providers."""
    if not isinstance(baseline, ReferenceDesignBaseline):
        raise TypeError("baseline must be a ReferenceDesignBaseline")
    errors = []
    warnings = []
    if baseline.platform_id not in SUPPORTED_PLATFORMS:
        errors.append("unsupported_platform")
    else:
        try:
            platform_parameters(baseline.platform_id, **baseline.platform_parameters)
        except (TypeError, ValueError) as exc:
            errors.append("invalid_platform_parameters: {}".format(exc))

    numeric_fields = {
        key for key, value in baseline.platform_parameters.items()
        if isinstance(value, (int, float)) and not isinstance(value, bool)
    }
    if set(baseline.parameter_units) != numeric_fields:
        errors.append("parameter_units_must_exactly_cover_numeric_parameters")
    for key, unit in baseline.parameter_units.items():
        if not isinstance(unit, str) or not unit.strip():
            errors.append("parameter_unit_missing: {}".format(key))

    for key in ("quenting_version", "python_requires"):
        if not isinstance(baseline.toolchain.get(key), str) or not baseline.toolchain[key].strip():
            errors.append("toolchain_field_missing: {}".format(key))

    required_constraints = ("qubit_count", "layout_units", "layout_width_um",
                            "layout_height_um", "min_spacing_um")
    for key in required_constraints:
        if key not in baseline.design_constraints:
            errors.append("design_constraint_missing: {}".format(key))
    if baseline.design_constraints.get("qubit_count") != baseline.qubit_count:
        errors.append("design_constraint_qubit_count_mismatch")
    if baseline.design_constraints.get("layout_units") != "um":
        errors.append("design_constraint_layout_units_mismatch")
    for key, actual in (("layout_width_um", baseline.layout.width_um),
                        ("layout_height_um", baseline.layout.height_um),
                        ("min_spacing_um", baseline.layout.min_spacing_um)):
        declared = baseline.design_constraints.get(key)
        if isinstance(declared, bool) or not isinstance(declared, (int, float)) or declared != actual:
            errors.append("design_constraint_mismatch: {}".format(key))

    stage_names = {}
    allowed_stage_states = frozenset(("available", "planned", "blocked"))
    for stage in baseline.workflow_stages:
        if not isinstance(stage, dict):
            errors.append("workflow_stage_must_be_a_mapping")
            continue
        name, state = stage.get("name"), stage.get("status")
        if not isinstance(name, str) or not name.strip():
            errors.append("workflow_stage_name_missing")
            continue
        if name in stage_names:
            errors.append("duplicate_workflow_stage: {}".format(name))
        stage_names[name] = state
        if not isinstance(state, str) or state not in allowed_stage_states:
            errors.append("invalid_workflow_stage_status: {}".format(name))
    required_stages = ("platform_contract_validation", "logical_netlist_validation",
                       "parametric_layout_validation", "design_to_compile_integration",
                       "physical_drc_lvs", "lab_characterization")
    for name in required_stages:
        if name not in stage_names:
            errors.append("workflow_stage_not_declared: {}".format(name))
    required_stage_states = {
        "platform_contract_validation": "available",
        "logical_netlist_validation": "available",
        "parametric_layout_validation": "available",
        "design_to_compile_integration": "planned",
        "physical_drc_lvs": "blocked",
        "lab_characterization": "blocked",
    }
    for name, expected_state in required_stage_states.items():
        if name in stage_names and stage_names[name] != expected_state:
            errors.append("workflow_stage_status_mismatch: {}".format(name))

    dependencies = {}
    for item in baseline.external_dependencies:
        if not isinstance(item, dict):
            errors.append("external_dependency_must_be_a_mapping")
            continue
        kind, state = item.get("kind"), item.get("status")
        if kind not in _REQUIRED_EXTERNAL_DEPENDENCIES:
            errors.append("unknown_external_dependency_kind")
            continue
        if kind in dependencies:
            errors.append("duplicate_external_dependency: {}".format(kind))
        dependencies[kind] = state
        if not isinstance(state, str) or state not in _ALLOWED_DEPENDENCY_STATES:
            errors.append("invalid_external_dependency_status: {}".format(kind))
        elif state == "selected" and (not isinstance(item.get("identifier"), str) or not item["identifier"].strip()):
            errors.append("selected_external_dependency_requires_identifier: {}".format(kind))
    for kind in _REQUIRED_EXTERNAL_DEPENDENCIES:
        if kind not in dependencies:
            errors.append("external_dependency_not_declared: {}".format(kind))
    if (stage_names.get("physical_drc_lvs") == "available" and
            (dependencies.get("pdk") != "selected" or dependencies.get("drc_lvs_engine") != "selected")):
        errors.append("physical_verification_available_without_selected_dependencies")
    if stage_names.get("lab_characterization") == "available" and dependencies.get("instrument") != "selected":
        errors.append("lab_characterization_available_without_selected_instrument")

    if not baseline.netlist.validate().passed:
        errors.append("logical_netlist_invalid")
    if len(baseline.layout.qubits) != baseline.qubit_count:
        errors.append("layout_qubit_count_mismatch")
    expected_ids = {"q{}".format(index) for index in range(baseline.qubit_count)}
    if set(baseline.layout.qubits) != expected_ids:
        errors.append("layout_qubit_identifiers_must_match_declared_qubit_count")
    if not baseline.layout.check().passed:
        errors.append("parametric_layout_invalid")

    layout_edges = set()
    for coupler in baseline.layout.couplers.values():
        try:
            a, b = int(coupler.source[1:]), int(coupler.target[1:])
            layout_edges.add((min(a, b), max(a, b)))
        except (ValueError, TypeError):
            errors.append("layout_coupler_endpoint_not_a_qubit_identifier")
    if len(layout_edges) != len(baseline.layout.couplers):
        errors.append("duplicate_layout_coupler_edge")
    if layout_edges != set(baseline.connectivity):
        errors.append("layout_connectivity_mismatch")

    if baseline.evidence_classification != "synthetic":
        errors.append("q12_1_reference_parameters_must_be_classified_synthetic")
    warnings.extend((
        "Platform values are synthetic acceptance inputs, not device measurements.",
        "No vendor, foundry, PDK or instrument is inferred from the selected platform.",
        "Netlist and layout checks are software/structural checks; no DRC/LVS or physical sign-off is performed.",
    ))
    try:
        digest = baseline.digest()
    except (TypeError, ValueError, OverflowError):
        digest = ""
        errors.append("baseline_serialization_failed")
    return ReferenceDesignValidationReport(
        not errors, baseline.design_id, baseline.revision, digest,
        tuple(errors), tuple(warnings),
    )
