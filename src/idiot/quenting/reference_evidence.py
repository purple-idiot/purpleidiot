"""Q12.5 immutable end-to-end evidence and reproducibility bundle.

The bundle links the exact Q12.1 baseline, Q12.2 compile workflow, Q12.3
physical handoff and Q12.4 characterization result. It stores canonical
JSON artifacts and caller-declared tool/environment metadata. It is a
software evidence package, not physical qualification or source authentication.
"""
import hashlib
import json
from dataclasses import dataclass
from datetime import datetime

from .calibration_lifecycle import CalibrationLifecycle
from .reference_design_baseline import ReferenceDesignBaseline, validate_reference_design_baseline
from .reference_workflow import ReferenceDesignWorkflowResult
from .reference_physical_handoff import ReferencePhysicalHandoffResult
from .reference_characterization import (
    ReferenceCharacterizationDataset, ReferenceCharacterizationWorkflowResult,
)

REFERENCE_EVIDENCE_BUNDLE_SCHEMA_VERSION = "1.0"
_SHA256 = frozenset("0123456789abcdef")


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False)


def _digest(value):
    return hashlib.sha256(_canonical(value).encode("utf-8")).hexdigest()


def _text(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("{} must be a non-empty string".format(label))
    return value.strip()


def _timestamp(value, label):
    try:
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (AttributeError, TypeError, ValueError) as exc:
        raise ValueError("{} must be ISO 8601".format(label)) from exc
    if result.tzinfo is None or result.utcoffset() is None:
        raise ValueError("{} must include a timezone".format(label))
    return result


def _json_snapshot(value, label):
    try:
        normalized = json.loads(_canonical(value))
    except (TypeError, ValueError) as exc:
        raise ValueError("{} must be finite JSON-compatible data".format(label)) from exc
    if not isinstance(normalized, dict) or not normalized:
        raise ValueError("{} must be a non-empty JSON object".format(label))
    return normalized


class _FrozenDict(dict):
    def _immutable(self, *args, **kwargs):
        raise TypeError("evidence bundle snapshots are immutable")

    __setitem__ = __delitem__ = clear = pop = popitem = setdefault = update = _immutable


def _freeze(value):
    if isinstance(value, dict):
        return _FrozenDict((key, _freeze(item)) for key, item in value.items())
    if isinstance(value, list):
        return tuple(_freeze(item) for item in value)
    return value


@dataclass(frozen=True)
class ReferenceEvidenceArtifact:
    artifact_id: str
    media_type: str
    content: object
    sha256: str

    def as_dict(self):
        return {
            "artifact_id": self.artifact_id,
            "media_type": self.media_type,
            "content": self.content,
            "sha256": self.sha256,
        }


@dataclass(frozen=True)
class ReferenceEvidenceStage:
    name: str
    status: str
    evidence_classification: str
    input_digest: str
    output_digest: str
    artifact_ids: tuple
    limitations: tuple

    def as_dict(self):
        return {
            "name": self.name,
            "status": self.status,
            "evidence_classification": self.evidence_classification,
            "input_digest": self.input_digest,
            "output_digest": self.output_digest,
            "artifact_ids": list(self.artifact_ids),
            "limitations": list(self.limitations),
        }


@dataclass(frozen=True)
class ReferenceEvidenceBundle:
    design_id: str
    design_revision: str
    baseline_digest: str
    reference_workflow_digest: str
    physical_handoff_digest: str
    characterization_workflow_digest: str
    characterization_dataset_digest: str
    calibration_revision_id: str
    calibration_revision_digest: str
    evidence_classification: str
    tool_versions: dict
    environment: dict
    artifacts: tuple
    stages: tuple
    blocked_dependencies: dict
    scope: str
    bundle_digest: str

    def as_dict(self):
        return {
            "schema_version": REFERENCE_EVIDENCE_BUNDLE_SCHEMA_VERSION,
            "design_id": self.design_id,
            "design_revision": self.design_revision,
            "baseline_digest": self.baseline_digest,
            "reference_workflow_digest": self.reference_workflow_digest,
            "physical_handoff_digest": self.physical_handoff_digest,
            "characterization_workflow_digest": self.characterization_workflow_digest,
            "characterization_dataset_digest": self.characterization_dataset_digest,
            "calibration_revision_id": self.calibration_revision_id,
            "calibration_revision_digest": self.calibration_revision_digest,
            "evidence_classification": self.evidence_classification,
            "tool_versions": self.tool_versions,
            "environment": self.environment,
            "artifacts": [item.as_dict() for item in self.artifacts],
            "stages": [item.as_dict() for item in self.stages],
            "blocked_dependencies": self.blocked_dependencies,
            "scope": self.scope,
            "bundle_digest": self.bundle_digest,
        }

    def canonical_json(self):
        return _canonical(self.as_dict())


@dataclass(frozen=True)
class ReferenceEvidenceVerificationReport:
    passed: bool
    bundle_digest: str
    artifact_count: int
    errors: tuple
    warnings: tuple

    def as_dict(self):
        return {
            "passed": self.passed,
            "bundle_digest": self.bundle_digest,
            "artifact_count": self.artifact_count,
            "errors": list(self.errors),
            "warnings": list(self.warnings),
            "scope": "local_content_integrity_and_declared_provenance_only",
        }


def _validate_inputs(baseline, workflow, handoff, dataset, characterization,
                     calibration_lifecycle):
    if not isinstance(baseline, ReferenceDesignBaseline):
        raise TypeError("baseline must be a ReferenceDesignBaseline")
    if not isinstance(workflow, ReferenceDesignWorkflowResult):
        raise TypeError("workflow must be a ReferenceDesignWorkflowResult")
    if not isinstance(handoff, ReferencePhysicalHandoffResult):
        raise TypeError("handoff must be a ReferencePhysicalHandoffResult")
    if not isinstance(dataset, ReferenceCharacterizationDataset):
        raise TypeError("dataset must be a ReferenceCharacterizationDataset")
    if not isinstance(characterization, ReferenceCharacterizationWorkflowResult):
        raise TypeError("characterization must be a ReferenceCharacterizationWorkflowResult")
    if not isinstance(calibration_lifecycle, CalibrationLifecycle):
        raise TypeError("calibration_lifecycle must be a CalibrationLifecycle")

    report = validate_reference_design_baseline(baseline)
    if not report.passed:
        raise ValueError("reference baseline validation failed: {}".format("; ".join(report.errors)))
    if workflow.baseline_digest != baseline.digest():
        raise ValueError("Q12.2 workflow is not bound to the exact Q12.1 baseline")
    workflow_doc = workflow.as_dict()
    workflow_declared = workflow_doc.pop("workflow_digest", None)
    if workflow_declared != workflow.workflow_digest or _digest(workflow_doc) != workflow.workflow_digest:
        raise ValueError("Q12.2 workflow digest integrity check failed")

    if (handoff.design_id != baseline.design_id
            or handoff.design_revision != baseline.revision
            or handoff.baseline_digest != baseline.digest()
            or handoff.workflow_digest != workflow.workflow_digest):
        raise ValueError("Q12.3 handoff identity/digests do not match Q12.1/Q12.2")
    handoff_doc = {
        "schema_version": "1.0",
        "design_id": handoff.design_id,
        "design_revision": handoff.design_revision,
        "baseline_digest": handoff.baseline_digest,
        "workflow_digest": handoff.workflow_digest,
        "netlist_digest": handoff.netlist_digest,
        "layout_digest": handoff.layout_digest,
        "placement_report": handoff.placement_report,
        "layout_json_digest": handoff.layout_json_digest,
        "layout_svg_digest": handoff.layout_svg_digest,
        "tool_requirements": handoff.tool_requirements,
        "stages": [item.as_dict() for item in handoff.stages],
        "evidence_classification": handoff.evidence_classification,
        "scope": handoff.scope,
    }
    if _digest(handoff.layout_json) != handoff.layout_json_digest:
        raise ValueError("Q12.3 layout JSON artifact digest mismatch")
    if hashlib.sha256(handoff.layout_svg.encode("utf-8")).hexdigest() != handoff.layout_svg_digest:
        raise ValueError("Q12.3 layout SVG artifact digest mismatch")
    if _digest(handoff_doc) != handoff.handoff_digest:
        raise ValueError("Q12.3 handoff digest integrity check failed")

    if (dataset.design_id != baseline.design_id
            or dataset.design_revision != baseline.revision
            or dataset.baseline_digest != baseline.digest()
            or dataset.workflow_digest != workflow.workflow_digest):
        raise ValueError("Q12.4 dataset does not match the exact Q12.1/Q12.2 inputs")
    if characterization.dataset_digest != dataset.digest():
        raise ValueError("Q12.4 characterization result does not match the supplied dataset")
    if characterization.baseline_digest != baseline.digest():
        raise ValueError("Q12.4 characterization baseline digest mismatch")
    if characterization.reference_workflow_digest != workflow.workflow_digest:
        raise ValueError("Q12.4 characterization workflow digest mismatch")
    characterization_doc = characterization.as_dict()
    characterization_declared = characterization_doc.pop("workflow_digest", None)
    if (characterization_declared != characterization.workflow_digest
            or _digest(characterization_doc) != characterization.workflow_digest):
        raise ValueError("Q12.4 characterization workflow digest integrity check failed")
    if characterization.evidence_classification != dataset.evidence_classification:
        raise ValueError("Q12.4 evidence classification changed unexpectedly")
    if characterization.calibration_revision_id != dataset.calibration_revision_id:
        raise ValueError("Q12.4 calibration revision identity mismatch")

    calibration = calibration_lifecycle.get_revision(dataset.calibration_revision_id)
    calibration_doc = calibration.as_dict()
    calibration_digest = _digest(calibration_doc)
    if calibration_digest != characterization.calibration_revision_digest:
        raise ValueError("Q12.4 calibration revision digest does not match lifecycle snapshot")
    decisions = [item for item in calibration_lifecycle.approvals()
                 if item.revision_id == calibration.revision_id]
    if not decisions or decisions[-1].decision != "approved":
        raise ValueError("Q12.4 calibration revision has no latest approved decision")
    acquired = _timestamp(dataset.acquired_at_utc, "dataset acquired_at_utc")
    if _timestamp(calibration.created_at_utc, "calibration created_at_utc") > acquired:
        raise ValueError("calibration revision was created after characterization acquisition")
    if _timestamp(decisions[-1].timestamp_utc, "calibration approval timestamp") > acquired:
        raise ValueError("calibration approval occurred after characterization acquisition")
    return calibration, decisions


def build_reference_evidence_bundle(
    baseline, reference_workflow, physical_handoff, characterization_dataset,
    characterization_workflow, calibration_lifecycle, tool_versions, environment,
):
    """Assemble deterministic Q12.1–Q12.4 evidence from exact immutable inputs.

    Tool versions and environment are caller-declared and never guessed from
    the host process. Bundle creation time is intentionally omitted so identical
    declared inputs produce identical bytes and digest.
    """
    calibration, decisions = _validate_inputs(
        baseline, reference_workflow, physical_handoff, characterization_dataset,
        characterization_workflow, calibration_lifecycle,
    )
    versions = _json_snapshot(tool_versions, "tool_versions")
    for name, version in versions.items():
        _text(name, "tool_versions key")
        _text(version, "tool_versions.{}".format(name))
    runtime = _json_snapshot(environment, "environment")
    for name, value in runtime.items():
        _text(name, "environment key")
        if isinstance(value, str):
            _text(value, "environment.{}".format(name))

    calibration_doc = calibration.as_dict()
    approvals_doc = [item.as_dict() for item in decisions]
    baseline_doc = baseline.as_dict()
    workflow_doc = reference_workflow.as_dict()
    handoff_doc = physical_handoff.as_dict()
    dataset_doc = characterization_dataset.as_dict()
    characterization_doc = characterization_workflow.as_dict()

    artifact_payloads = (
        ("q12.1-baseline", "application/json", baseline_doc),
        ("q12.2-design-workflow", "application/json", workflow_doc),
        ("q12.3-layout-handoff", "application/json", handoff_doc),
        ("q12.3-layout-svg", "image/svg+xml", physical_handoff.layout_svg),
        ("q12.4-characterization-dataset", "application/json", dataset_doc),
        ("q12.4-characterization-analysis", "application/json", characterization_doc),
        ("q12.4-calibration-revision", "application/json", calibration_doc),
        ("q12.4-calibration-approvals", "application/json", approvals_doc),
    )
    artifacts = tuple(
        ReferenceEvidenceArtifact(name, media, _freeze(payload),
                                  hashlib.sha256(
                                      (payload if isinstance(payload, str) else _canonical(payload)).encode("utf-8")
                                  ).hexdigest())
        for name, media, payload in artifact_payloads
    )
    artifact_map = {item.artifact_id: item.sha256 for item in artifacts}

    stages = (
        ReferenceEvidenceStage(
            "q12.1_reference_baseline", "verified", baseline.evidence_classification,
            baseline.digest(), artifact_map["q12.1-baseline"],
            ("q12.1-baseline",),
            ("Synthetic reference parameters; not device measurements.",
             "No vendor, foundry, PDK, instrument or physical qualification selected."),
        ),
        ReferenceEvidenceStage(
            "q12.2_design_compile_workflow", "verified", reference_workflow.evidence_classification,
            reference_workflow.baseline_digest, artifact_map["q12.2-design-workflow"],
            ("q12.2-design-workflow",),
            ("Ideal software simulation only; no physical device execution.",
             "Device-model values remain metadata and are not converted into noise."),
        ),
        ReferenceEvidenceStage(
            "q12.3_layout_physical_handoff", "verified", physical_handoff.evidence_classification,
            physical_handoff.workflow_digest, artifact_map["q12.3-layout-handoff"],
            ("q12.3-layout-handoff", "q12.3-layout-svg"),
            ("Technology-neutral JSON/SVG planning artifacts only.",
             "PDK mapping, rule evaluation, GDSII/OASIS, physical DRC/LVS and foundry sign-off remain blocked."),
        ),
        ReferenceEvidenceStage(
            "q12.4_characterization_analysis", "verified",
            characterization_dataset.evidence_classification,
            characterization_dataset.digest(), artifact_map["q12.4-characterization-analysis"],
            ("q12.4-characterization-dataset", "q12.4-characterization-analysis",
             "q12.4-calibration-revision", "q12.4-calibration-approvals"),
            ("Caller-supplied observations only; no instrument acquisition or calibration execution.",
             "Evidence classification is preserved and is not independently authenticated."),
        ),
    )
    blocked = {
        "baseline_external_dependencies": [dict(item) for item in baseline.external_dependencies
                                            if item.get("status") != "selected"],
        "physical_handoff_tools": physical_handoff.tool_requirements,
        "instrument_acquisition": {"status": "not_run", "reason": "No instrument adapter was invoked."},
        "physical_qualification": {"status": "not_established",
                                   "reason": "Software evidence integrity does not establish physical qualification."},
        "foundry_signoff": {"status": "blocked", "reason": "No foundry or authorized sign-off path is selected."},
    }
    body = {
        "schema_version": REFERENCE_EVIDENCE_BUNDLE_SCHEMA_VERSION,
        "design_id": baseline.design_id,
        "design_revision": baseline.revision,
        "baseline_digest": baseline.digest(),
        "reference_workflow_digest": reference_workflow.workflow_digest,
        "physical_handoff_digest": physical_handoff.handoff_digest,
        "characterization_workflow_digest": characterization_workflow.workflow_digest,
        "characterization_dataset_digest": characterization_dataset.digest(),
        "calibration_revision_id": calibration.revision_id,
        "calibration_revision_digest": _digest(calibration_doc),
        "evidence_classification": characterization_dataset.evidence_classification,
        "tool_versions": versions,
        "environment": runtime,
        "artifacts": [item.as_dict() for item in artifacts],
        "stages": [item.as_dict() for item in stages],
        "blocked_dependencies": blocked,
        "scope": "deterministic_software_evidence_bundle_not_physical_qualification",
    }
    return ReferenceEvidenceBundle(
        baseline.design_id, baseline.revision, baseline.digest(),
        reference_workflow.workflow_digest, physical_handoff.handoff_digest,
        characterization_workflow.workflow_digest, characterization_dataset.digest(),
        calibration.revision_id, _digest(calibration_doc),
        characterization_dataset.evidence_classification, _freeze(versions),
        _freeze(runtime), artifacts, stages, _freeze(blocked), body["scope"], _digest(body),
    )


def _physical_handoff_digest(document):
    return _digest({
        "schema_version": document["schema_version"],
        "design_id": document["design_id"],
        "design_revision": document["design_revision"],
        "baseline_digest": document["baseline_digest"],
        "workflow_digest": document["workflow_digest"],
        "netlist_digest": document["netlist_digest"],
        "layout_digest": document["layout_digest"],
        "placement_report": document["placement_report"],
        "layout_json_digest": document["artifacts"]["layout_json"]["sha256"],
        "layout_svg_digest": document["artifacts"]["layout_svg"]["sha256"],
        "tool_requirements": document["tool_requirements"],
        "stages": document["stages"],
        "evidence_classification": document["evidence_classification"],
        "scope": document["scope"],
    })


def verify_reference_evidence_bundle(bundle):
    """Verify bundle digest, artifact bytes, unique IDs and stage artifact links."""
    if not isinstance(bundle, ReferenceEvidenceBundle):
        raise TypeError("bundle must be a ReferenceEvidenceBundle")
    errors = []
    seen = set()
    artifact_digests = {}
    for artifact in bundle.artifacts:
        if artifact.artifact_id in seen:
            errors.append("duplicate_artifact_id: {}".format(artifact.artifact_id))
            continue
        seen.add(artifact.artifact_id)
        content = artifact.content
        actual = hashlib.sha256(
            (content if isinstance(content, str) else _canonical(content)).encode("utf-8")
        ).hexdigest()
        artifact_digests[artifact.artifact_id] = actual
        if actual != artifact.sha256:
            errors.append("artifact_digest_mismatch: {}".format(artifact.artifact_id))
    for stage in bundle.stages:
        if stage.evidence_classification != bundle.evidence_classification and stage.name == "q12.4_characterization_analysis":
            errors.append("characterization_evidence_classification_mismatch")
        for artifact_id in stage.artifact_ids:
            if artifact_id not in artifact_digests:
                errors.append("stage_artifact_missing: {}".format(artifact_id))
        if (stage.name != "q12.4_characterization_analysis" and stage.artifact_ids
                and stage.artifact_ids[0] in artifact_digests):
            if stage.output_digest != artifact_digests[stage.artifact_ids[0]]:
                errors.append("stage_output_digest_mismatch: {}".format(stage.name))

    by_id = {item.artifact_id: item.content for item in bundle.artifacts}
    required_ids = (
        "q12.1-baseline", "q12.2-design-workflow", "q12.3-layout-handoff",
        "q12.4-characterization-dataset", "q12.4-characterization-analysis",
        "q12.4-calibration-revision", "q12.4-calibration-approvals",
    )
    for artifact_id in required_ids:
        if artifact_id not in by_id:
            errors.append("required_artifact_missing: {}".format(artifact_id))
    if all(item in by_id for item in required_ids):
        if _digest(by_id["q12.1-baseline"]) != bundle.baseline_digest:
            errors.append("baseline_artifact_binding_mismatch")
        workflow_doc = dict(by_id["q12.2-design-workflow"])
        workflow_digest = workflow_doc.pop("workflow_digest", None)
        if workflow_digest != bundle.reference_workflow_digest or _digest(workflow_doc) != bundle.reference_workflow_digest:
            errors.append("reference_workflow_artifact_binding_mismatch")
        handoff_doc = by_id["q12.3-layout-handoff"]
        if handoff_doc.get("handoff_digest") != bundle.physical_handoff_digest:
            errors.append("physical_handoff_artifact_binding_mismatch")
        else:
            try:
                if _physical_handoff_digest(handoff_doc) != bundle.physical_handoff_digest:
                    errors.append("physical_handoff_artifact_integrity_mismatch")
            except (KeyError, TypeError, ValueError):
                errors.append("physical_handoff_artifact_structure_invalid")
        if _digest(by_id["q12.4-characterization-dataset"]) != bundle.characterization_dataset_digest:
            errors.append("characterization_dataset_artifact_binding_mismatch")
        characterization_doc = dict(by_id["q12.4-characterization-analysis"])
        characterization_digest = characterization_doc.pop("workflow_digest", None)
        if (characterization_digest != bundle.characterization_workflow_digest
                or _digest(characterization_doc) != bundle.characterization_workflow_digest):
            errors.append("characterization_workflow_artifact_binding_mismatch")
        calibration_doc = by_id["q12.4-calibration-revision"]
        if (calibration_doc.get("revision_id") != bundle.calibration_revision_id
                or _digest(calibration_doc) != bundle.calibration_revision_digest):
            errors.append("calibration_revision_artifact_binding_mismatch")
        approval_records = by_id["q12.4-calibration-approvals"]
        if not approval_records or any(item.get("revision_id") != bundle.calibration_revision_id
                                       for item in approval_records):
            errors.append("calibration_approval_artifact_binding_mismatch")
        elif approval_records[-1].get("decision") != "approved":
            errors.append("calibration_approval_artifact_not_approved")
        else:
            try:
                acquired = _timestamp(by_id["q12.4-characterization-dataset"]["acquired_at_utc"],
                                      "dataset acquired_at_utc")
                created = _timestamp(calibration_doc["created_at_utc"], "calibration created_at_utc")
                approved = _timestamp(approval_records[-1]["timestamp_utc"], "calibration approval timestamp")
                if created > acquired:
                    errors.append("calibration_revision_after_dataset_acquisition")
                if approved > acquired:
                    errors.append("calibration_approval_after_dataset_acquisition")
            except (KeyError, TypeError, ValueError):
                errors.append("calibration_timestamp_evidence_invalid")
        dataset_doc = by_id["q12.4-characterization-dataset"]
        analysis_doc = by_id["q12.4-characterization-analysis"]
        if dataset_doc.get("calibration_revision_id") != bundle.calibration_revision_id:
            errors.append("dataset_calibration_revision_binding_mismatch")
        if dataset_doc.get("evidence_classification") != bundle.evidence_classification:
            errors.append("dataset_evidence_classification_mismatch")
        if analysis_doc.get("evidence_classification") != bundle.evidence_classification:
            errors.append("analysis_evidence_classification_mismatch")
        if _digest(analysis_doc.get("analysis_result")) != next(
                stage.output_digest for stage in bundle.stages
                if stage.name == "q12.4_characterization_analysis"):
            errors.append("characterization_analysis_output_digest_mismatch")
        if by_id["q12.1-baseline"].get("evidence_classification") != "synthetic":
            errors.append("reference_baseline_classification_invalid")
        if by_id["q12.2-design-workflow"].get("evidence_classification") != "synthetic":
            errors.append("reference_workflow_classification_invalid")
    svg = by_id.get("q12.3-layout-svg")
    if svg is not None and "q12.3-layout-handoff" in by_id:
        handoff_artifacts = by_id["q12.3-layout-handoff"].get("artifacts", {})
        declared_svg = handoff_artifacts.get("layout_svg", {}).get("sha256")
        declared_layout_json = handoff_artifacts.get("layout_json", {})
        if hashlib.sha256(svg.encode("utf-8")).hexdigest() != declared_svg:
            errors.append("layout_svg_artifact_binding_mismatch")
        if _digest(declared_layout_json.get("content")) != declared_layout_json.get("sha256"):
            errors.append("layout_json_nested_artifact_digest_mismatch")
        if hashlib.sha256(handoff_artifacts.get("layout_svg", {}).get("content", "").encode("utf-8")).hexdigest() != declared_svg:
            errors.append("layout_svg_nested_artifact_digest_mismatch")
        if svg != handoff_artifacts.get("layout_svg", {}).get("content"):
            errors.append("layout_svg_content_disagreement")

    document = bundle.as_dict()
    declared = document.pop("bundle_digest", None)
    actual_bundle_digest = _digest(document)
    if declared != bundle.bundle_digest or actual_bundle_digest != bundle.bundle_digest:
        errors.append("bundle_digest_mismatch")
    warnings = (
        "Digest verification detects content changes; it does not authenticate the source or signer.",
        "A verified software evidence bundle is not physical qualification, foundry sign-off or production authorization.",
    )
    return ReferenceEvidenceVerificationReport(
        not errors, bundle.bundle_digest, len(bundle.artifacts), tuple(errors), warnings,
    )
