"""Opt-in bridge from Quenting quantum netlists to UEIF.

The bridge exports identity and digest references only. Quenting continues to
own its netlist, PDK, placement, geometry, DRC/LVS and physical-design models.
"""
from idiot.eda import DesignRef, EDARequest, PayloadRef, ProjectManifest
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
    payload_bytes = serialize_quenting_netlist(netlist)
    import hashlib
    netlist_digest = hashlib.sha256(payload_bytes).hexdigest()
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


__all__ = [
    "QUENTING_UEIF_ADAPTER_VERSION",
    "QUENTING_DOMAIN",
    "serialize_quenting_netlist",
    "build_quenting_project_manifest",
    "build_quenting_eda_request",
]
