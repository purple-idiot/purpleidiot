"""Opt-in bridge from Quenting quantum netlists to UEIF.

The bridge exports identity and digest references only. Quenting continues to
own its netlist, PDK, placement, geometry, DRC/LVS and physical-design models.
"""
import hashlib

from idiot.eda import DesignRef, EDARequest, PayloadRef, ProjectManifest, RequirementRef
from .requirements import QuantumRequirement
from .netlist import Netlist


QUENTING_UEIF_ADAPTER_VERSION = "1.0"
QUENTING_DOMAIN = "quenting.quantum"


def serialize_quenting_netlist(netlist):
    """Return canonical UTF-8 JSON bytes for host-controlled payload storage."""
    if not isinstance(netlist, Netlist):
        raise TypeError("netlist must be a Quenting Netlist")
    report = netlist.validate()
    if not report.passed:
        raise ValueError("Quenting netlist must pass logical connectivity validation")
    return netlist.canonical_json().encode("utf-8")


def build_quenting_project_manifest(
    netlist, project_id, design_id, design_revision, payload_ref,
    artifacts=(), metadata=None,
):
    """Translate a validated Quenting logical netlist into a UEIF project.

    The host supplies stable project/design identity and the payload URI. This
    function does not create a PDK, infer physical geometry, or run DRC/LVS.
    """
    if not isinstance(netlist, Netlist):
        raise TypeError("netlist must be a Quenting Netlist")
    if not isinstance(payload_ref, PayloadRef):
        raise TypeError("payload_ref must be a UEIF PayloadRef")
    if metadata is not None and not isinstance(metadata, dict):
        raise TypeError("metadata must be a dictionary or None")
    report = netlist.validate()
    if not report.passed:
        raise ValueError("Quenting netlist must pass logical connectivity validation")
    netlist_digest = netlist.digest()
    return ProjectManifest(
        project_id=project_id,
        name=netlist.name,
        design_ref=DesignRef(
            domain=QUENTING_DOMAIN,
            design_id=design_id,
            revision=design_revision,
            content_digest=netlist_digest,
        ),
        payload_ref=payload_ref,
        artifacts=tuple(artifacts),
        metadata={
            "domain_adapter": {
                "id": "quenting.ueif",
                "version": QUENTING_UEIF_ADAPTER_VERSION,
            },
            "quenting": {
                "netlist_schema_version": netlist.schema_version,
                "logical_validation_scope": "logical_connectivity_only",
                "component_count": report.component_count,
                "net_count": report.net_count,
                "port_count": report.port_count,
            },
            "host": {} if metadata is None else metadata,
        },
    )


def build_quenting_eda_request(
    manifest, request_id, operation, input_artifacts=(),
    options=None, idempotency_key=None,
):
    """Create a UEIF request only from a Quenting quantum project manifest."""
    if not isinstance(manifest, ProjectManifest):
        raise TypeError("manifest must be a UEIF ProjectManifest")
    if manifest.design_ref.domain != QUENTING_DOMAIN:
        raise ValueError("project manifest is not a Quenting quantum project")
    return EDARequest(
        request_id=request_id,
        project_id=manifest.project_id,
        design_ref=manifest.design_ref,
        operation=operation,
        input_artifacts=tuple(input_artifacts),
        options={} if options is None else options,
        idempotency_key=idempotency_key,
    )



def attach_quenting_geometry_export(
    workspace, project_id, export_request, export_report, artifact_reader,
    artifact_id=None,
):
    """Attach a verified Quenting GDSII/OASIS export to its UEIF project.

    `artifact_reader` is trusted host code that reads bytes from the export
    adapter's own output store. It is never a client-provided path or URL.
    The original Quenting export report remains the authority for PDK and
    validation provenance; UEIF stores the exact digest-bound artifact bytes.
    """
    from .geometry_export import (
        GeometryExportArtifact, GeometryExportReport, GeometryExportRequest,
    )

    if not isinstance(export_request, GeometryExportRequest):
        raise TypeError("export_request must be a GeometryExportRequest")
    if not isinstance(export_report, GeometryExportReport):
        raise TypeError("export_report must be a GeometryExportReport")
    if not callable(artifact_reader):
        raise TypeError("artifact_reader must be a trusted callable")
    if not export_report.accepted or not export_report.exported:
        raise ValueError("Quenting geometry export report must be accepted and exported")
    if export_report.status != "exported" or not isinstance(
        export_report.artifact, GeometryExportArtifact
    ):
        raise ValueError("Quenting geometry export report has no exported artifact")
    if export_report.request_digest != export_request.digest():
        raise ValueError("Quenting geometry export report does not match its request")
    if export_request.output_format not in ("gdsii", "oasis"):
        raise ValueError("unsupported Quenting geometry export format")

    if not callable(getattr(workspace, "get_project", None)) or not callable(
        getattr(workspace, "attach_native_artifact", None)
    ):
        raise TypeError("workspace must provide trusted UEIF project and artifact methods")
    project = workspace.get_project(project_id)
    design_ref = project.get("manifest", {}).get("design_ref", {})
    validation = export_request.validation_report
    if (
        project.get("domain") != QUENTING_DOMAIN
        or design_ref.get("domain") != QUENTING_DOMAIN
        or design_ref.get("design_id") != validation.design_id
        or design_ref.get("revision") != validation.design_revision
    ):
        raise ValueError("Quenting export design identity does not match the UEIF project")

    artifact = export_report.artifact
    if artifact.media_type != "application/octet-stream":
        raise ValueError("Quenting GDSII/OASIS export media type is unexpected")
    expected_suffixes = (".gds", ".gdsii") if export_request.output_format == "gdsii" else (".oas", ".oasis")
    if not artifact.name.lower().endswith(expected_suffixes):
        raise ValueError("Quenting export artifact name does not match its declared format")
    content = artifact_reader(artifact)
    if not isinstance(content, bytes) or not content:
        raise TypeError("trusted artifact_reader must return non-empty bytes")
    if hashlib.sha256(content).hexdigest() != artifact.sha256:
        raise ValueError("Quenting export artifact bytes do not match the reported SHA-256 digest")

    suffix = "gds" if export_request.output_format == "gdsii" else "oas"
    if artifact_id is None:
        export_key = hashlib.sha256(export_request.export_id.encode("utf-8")).hexdigest()[:16]
        artifact_id = "quenting-geometry-" + export_key
    return workspace.attach_native_artifact(
        project_id, artifact_id, artifact.media_type, content, suffix,
    )


def serialize_quenting_requirement_document(requirement):
    """Return canonical UTF-8 bytes for one Quenting-owned quantum requirement."""
    if not isinstance(requirement, QuantumRequirement):
        raise TypeError("requirement must be a Quenting QuantumRequirement")
    import json
    rendered = json.dumps(
        requirement.to_dict(), sort_keys=True, separators=(",", ":"),
        ensure_ascii=True, allow_nan=False,
    )
    return rendered.encode("utf-8")


def build_quenting_requirement_ref(
    requirement, design_ref, payload_ref, recorded_at, requirement_ref_id=None,
):
    """Create a digest-bound UEIF reference to a Quenting-owned requirement."""
    if not isinstance(requirement, QuantumRequirement):
        raise TypeError("requirement must be a Quenting QuantumRequirement")
    if not isinstance(design_ref, DesignRef):
        raise TypeError("design_ref must be a UEIF DesignRef")
    if design_ref.domain != QUENTING_DOMAIN:
        raise ValueError("design_ref must identify a Quenting quantum design")
    if not isinstance(payload_ref, PayloadRef):
        raise TypeError("payload_ref must be a UEIF PayloadRef")
    return RequirementRef.from_payload(
        requirement_ref_id=requirement_ref_id or "quenting-" + requirement.requirement_id,
        domain_requirement_id=requirement.requirement_id,
        design_ref=design_ref,
        source_ref=requirement.source_ref,
        owner_ref=requirement.owner_ref,
        payload_ref=payload_ref,
        payload_bytes=serialize_quenting_requirement_document(requirement),
        recorded_at=recorded_at,
    )


__all__ = [
    "QUENTING_UEIF_ADAPTER_VERSION",
    "QUENTING_DOMAIN",
    "serialize_quenting_netlist",
    "serialize_quenting_requirement_document",
    "build_quenting_requirement_ref",
    "build_quenting_project_manifest",
    "build_quenting_eda_request",
    "attach_quenting_geometry_export",
]
