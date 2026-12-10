"""Q12.3 technology-neutral layout and physical-verification handoff.

Binds an explicit Q12.2 compiled workflow to the Q12.1 netlist and layout.
Packages JSON/SVG planning artifacts and blocks unselected PDK/EDA steps.
Does not generate GDSII/OASIS, execute DRC/LVS, or grant sign-off.
"""
import hashlib
import json
import re
from dataclasses import dataclass

from .layout import QuantumChipLayout
from .netlist_placement import NetlistLayoutBinding, validate_netlist_placement
from .reference_design_baseline import ReferenceDesignBaseline, validate_reference_design_baseline
from .reference_workflow import ReferenceDesignWorkflowResult

REFERENCE_PHYSICAL_HANDOFF_SCHEMA_VERSION = "1.0"
_SHA256 = re.compile(r"^[0-9a-f]{64}$")


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)


def _digest(value):
    return hashlib.sha256(_canonical(value).encode("utf-8")).hexdigest()


def _artifact_digest(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class ReferencePhysicalHandoffStage:
    name: str
    status: str
    evidence_classification: str
    input_digest: str
    output_digest: str
    details: dict

    def as_dict(self):
        return {"name": self.name, "status": self.status,
                "evidence_classification": self.evidence_classification,
                "input_digest": self.input_digest, "output_digest": self.output_digest,
                "details": dict(self.details)}


@dataclass(frozen=True)
class ReferencePhysicalHandoffResult:
    design_id: str
    design_revision: str
    baseline_digest: str
    workflow_digest: str
    netlist_digest: str
    layout_digest: str
    placement_report: dict
    layout_json: dict
    layout_json_digest: str
    layout_svg: str
    layout_svg_digest: str
    tool_requirements: dict
    stages: tuple
    evidence_classification: str
    scope: str
    handoff_digest: str

    def as_dict(self):
        return {
            "schema_version": REFERENCE_PHYSICAL_HANDOFF_SCHEMA_VERSION,
            "design_id": self.design_id, "design_revision": self.design_revision,
            "baseline_digest": self.baseline_digest, "workflow_digest": self.workflow_digest,
            "netlist_digest": self.netlist_digest, "layout_digest": self.layout_digest,
            "placement_report": self.placement_report,
            "artifacts": {
                "layout_json": {"file_name": "reference-layout.json",
                                "media_type": "application/json",
                                "sha256": self.layout_json_digest, "content": self.layout_json},
                "layout_svg": {"file_name": "reference-layout.svg",
                               "media_type": "image/svg+xml",
                               "sha256": self.layout_svg_digest, "content": self.layout_svg},
            },
            "tool_requirements": self.tool_requirements,
            "stages": [stage.as_dict() for stage in self.stages],
            "evidence_classification": self.evidence_classification,
            "scope": self.scope, "handoff_digest": self.handoff_digest,
        }


def build_reference_physical_handoff(baseline, workflow, bindings):
    """Build a deterministic handoff from exact Q12.1/Q12.2 software inputs.

    Every logical component must have one explicit NetlistLayoutBinding.
    Generic geometry checks may pass, but PDK mapping, rule evaluation,
    GDSII/OASIS export, DRC, LVS and foundry sign-off remain blocked unless
    real external dependencies are selected and executed elsewhere.
    """
    if not isinstance(baseline, ReferenceDesignBaseline):
        raise TypeError("baseline must be a ReferenceDesignBaseline")
    if not isinstance(workflow, ReferenceDesignWorkflowResult):
        raise TypeError("workflow must be a ReferenceDesignWorkflowResult")
    if (workflow.design_id != baseline.design_id or
            workflow.design_revision != baseline.revision or
            workflow.baseline_digest != baseline.digest()):
        raise ValueError("Q12.2 workflow identity/digest must match the supplied baseline")
    if not isinstance(workflow.workflow_digest, str) or not _SHA256.fullmatch(workflow.workflow_digest):
        raise ValueError("workflow must contain a valid SHA-256 digest")
    if not workflow.compiled_ir_digest or not workflow.source_ir_digest:
        raise ValueError("workflow must contain source and compiled IR digests")
    workflow_document = workflow.as_dict()
    declared_workflow_digest = workflow_document.pop("workflow_digest", None)
    if _digest(workflow_document) != declared_workflow_digest:
        raise ValueError("Q12.2 workflow digest integrity check failed")
    baseline_report = validate_reference_design_baseline(baseline)
    if not baseline_report.passed:
        raise ValueError("reference baseline validation failed: {}".format("; ".join(baseline_report.errors)))
    try:
        bindings = tuple(bindings)
    except TypeError as exc:
        raise TypeError("bindings must be an iterable of NetlistLayoutBinding values") from exc
    if any(not isinstance(item, NetlistLayoutBinding) for item in bindings):
        raise TypeError("bindings must contain NetlistLayoutBinding values")

    placement = validate_netlist_placement(baseline.netlist, baseline.layout, bindings)
    if not placement.passed:
        raise ValueError("logical-to-layout binding failed: {}".format(
            "; ".join(item.code for item in placement.errors)))
    layout_report = baseline.layout.check()
    if not layout_report.passed:
        raise ValueError("generic layout geometry check failed")

    layout_json = baseline.layout.as_dict()
    layout_json["qubits"] = sorted(layout_json["qubits"], key=lambda item: item["identifier"])
    layout_json["couplers"] = sorted(layout_json["couplers"], key=lambda item: item["identifier"])
    layout_json_digest = _digest(layout_json)
    canonical_layout = QuantumChipLayout(
        baseline.layout.width_um, baseline.layout.height_um,
        min_spacing_um=baseline.layout.min_spacing_um)
    for item in sorted(baseline.layout.qubits.values(), key=lambda item: item.identifier):
        canonical_layout.place_qubit(item.identifier, item.x_um, item.y_um,
                                     diameter_um=item.diameter_um, kind=item.kind)
    for item in sorted(baseline.layout.couplers.values(), key=lambda item: item.identifier):
        canonical_layout.connect(item.identifier, item.source, item.target, width_um=item.width_um)
    layout_svg = canonical_layout.export_svg()
    layout_svg_digest = _artifact_digest(layout_svg)
    placement_document = placement.as_dict()
    placement_digest = _digest(placement_document)
    layout_digest = _digest({"layout_json_digest": layout_json_digest,
                             "layout_svg_digest": layout_svg_digest})
    tool_requirements = {
        "pdk_manifest": {"status": "blocked", "reason": "PDK is unselected"},
        "layer_mapping": {"status": "blocked", "reason": "PDK layer map is unavailable"},
        "design_rule_deck": {"status": "blocked", "reason": "PDK-bound rule deck is unselected"},
        "gdsii_oasis_writer": {"status": "blocked", "reason": "No geometry writer is selected or bundled"},
        "drc_engine": {"status": "blocked", "reason": "DRC engine is unselected; no run was attempted"},
        "lvs_engine": {"status": "blocked", "reason": "LVS engine is unselected; no run was attempted"},
        "foundry_signoff": {"status": "blocked", "reason": "Foundry and authorized sign-off path are unselected"},
    }
    stages = (
        ReferencePhysicalHandoffStage("baseline_validation", "passed", baseline.evidence_classification,
            baseline.digest(), baseline_report.baseline_digest,
            {"scope": "software_reference_baseline_validation_only"}),
        ReferencePhysicalHandoffStage("compiled_workflow_link", "passed", "software_compilation",
            workflow.source_ir_digest, workflow.compiled_ir_digest,
            {"workflow_digest": workflow.workflow_digest}),
        ReferencePhysicalHandoffStage("logical_to_layout_binding", "passed", baseline.evidence_classification,
            baseline.netlist.digest(), placement_digest,
            {"binding_count": len(bindings), "scope": "explicit_component_to_geometry_mapping"}),
        ReferencePhysicalHandoffStage("generic_layout_geometry", "passed", baseline.evidence_classification,
            placement_digest, layout_json_digest,
            {"checks": [
                {"id": "qubit_footprint_bounds", "description": "qubit circular footprints remain within the chip outline"},
                {"id": "minimum_circular_footprint_spacing", "description": "qubit circular footprints satisfy the declared minimum spacing"},
                {"id": "unrelated_straight_coupler_centerline_crossings", "description": "interior crossings between unrelated straight coupler centerlines are rejected; shared logical endpoints are treated as intentional junctions"},
            ], "pdk_rules_evaluated": False}),
        ReferencePhysicalHandoffStage("pdk_layer_mapping", "blocked", "not_available",
            layout_json_digest, "", tool_requirements["layer_mapping"]),
        ReferencePhysicalHandoffStage("design_rule_evaluation", "blocked", "not_available",
            layout_json_digest, "", tool_requirements["design_rule_deck"]),
        ReferencePhysicalHandoffStage("gdsii_oasis_export", "blocked", "not_available",
            layout_json_digest, "", tool_requirements["gdsii_oasis_writer"]),
        ReferencePhysicalHandoffStage("physical_drc", "blocked", "not_available",
            layout_json_digest, "", tool_requirements["drc_engine"]),
        ReferencePhysicalHandoffStage("physical_lvs", "blocked", "not_available",
            baseline.netlist.digest(), "", tool_requirements["lvs_engine"]),
        ReferencePhysicalHandoffStage("foundry_signoff", "blocked", "not_available",
            layout_digest, "", tool_requirements["foundry_signoff"]),
    )
    document = {
        "schema_version": REFERENCE_PHYSICAL_HANDOFF_SCHEMA_VERSION,
        "design_id": baseline.design_id, "design_revision": baseline.revision,
        "baseline_digest": baseline.digest(), "workflow_digest": workflow.workflow_digest,
        "netlist_digest": baseline.netlist.digest(), "layout_digest": layout_digest,
        "placement_report": placement_document, "layout_json_digest": layout_json_digest,
        "layout_svg_digest": layout_svg_digest, "tool_requirements": tool_requirements,
        "stages": [item.as_dict() for item in stages],
        "evidence_classification": "synthetic",
        "scope": "technology_neutral_layout_handoff_not_pdk_drc_lvs_or_foundry_signoff",
    }
    handoff_digest = _digest(document)
    return ReferencePhysicalHandoffResult(
        baseline.design_id, baseline.revision, baseline.digest(), workflow.workflow_digest,
        baseline.netlist.digest(), layout_digest, placement_document, layout_json,
        layout_json_digest, layout_svg, layout_svg_digest, tool_requirements, stages,
        "synthetic", "technology_neutral_layout_handoff_not_pdk_drc_lvs_or_foundry_signoff",
        handoff_digest)
