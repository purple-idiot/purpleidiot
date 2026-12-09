"""Opt-in bridge from TACTO product engineering records to UEIF.

Import this module explicitly when a host wants to submit TACTO product data to
UEIF. The normal TACTO package and its existing workflows remain independent.
"""
import hashlib
import json

from idiot.eda import (
    ArtifactRef, DesignRef, EDARequest, PayloadRef, ProjectManifest,
    RequirementRef, NativeArtifactRecord, ArtifactRegistry, intake_artifact_bytes,
)
from .models import ProductRequirement
from .models import Product


TACTO_UEIF_ADAPTER_VERSION = "1.0"
TACTO_DOMAIN = "tacto.product"


def serialize_tacto_product_document(product):
    """Return canonical UTF-8 JSON bytes for host-controlled payload storage."""
    if not isinstance(product, Product):
        raise TypeError("product must be a TACTO Product")
    rendered = json.dumps(
        product.to_dict(), sort_keys=True, separators=(",", ":"),
        ensure_ascii=True, allow_nan=False,
    )
    return rendered.encode("utf-8")


def _product_digest(product):
    return hashlib.sha256(serialize_tacto_product_document(product)).hexdigest()


def build_tacto_project_manifest(
    product, payload_ref, artifacts=(), metadata=None,
):
    """Translate a validated TACTO Product into a neutral UEIF project envelope.

    The payload URI is supplied by the host; this function neither writes the
    product document nor invents a workspace path.
    """
    if not isinstance(product, Product):
        raise TypeError("product must be a TACTO Product")
    if not isinstance(payload_ref, PayloadRef):
        raise TypeError("payload_ref must be a UEIF PayloadRef")
    if metadata is not None and not isinstance(metadata, dict):
        raise TypeError("metadata must be a dictionary or None")
    document_digest = _product_digest(product)
    latest_revision = (
        str(product.revisions[-1].revision) if product.revisions else "unrevised"
    )
    return ProjectManifest(
        project_id=product.product_id,
        name=product.name,
        design_ref=DesignRef(
            domain=TACTO_DOMAIN,
            design_id=product.product_id,
            revision=latest_revision,
            content_digest=document_digest,
        ),
        payload_ref=payload_ref,
        artifacts=tuple(artifacts),
        metadata={
            "domain_adapter": {
                "id": "tacto.ueif",
                "version": TACTO_UEIF_ADAPTER_VERSION,
            },
            "tacto": {
                "product_type": product.product_type,
                "family": product.family,
                "lifecycle_status": product.status,
                "recorded_revision_count": len(product.revisions),
            },
            "host": {} if metadata is None else metadata,
        },
    )


def build_tacto_eda_request(
    manifest, request_id, operation, input_artifacts=(),
    options=None, idempotency_key=None,
):
    """Create a UEIF request only from a TACTO-owned project manifest."""
    if not isinstance(manifest, ProjectManifest):
        raise TypeError("manifest must be a UEIF ProjectManifest")
    if manifest.design_ref.domain != TACTO_DOMAIN:
        raise ValueError("project manifest is not a TACTO product project")
    return EDARequest(
        request_id=request_id,
        project_id=manifest.project_id,
        design_ref=manifest.design_ref,
        operation=operation,
        input_artifacts=tuple(input_artifacts),
        options={} if options is None else options,
        idempotency_key=idempotency_key,
    )



def attach_tacto_native_artifact(
    workspace, project_id, product, artifact_id, media_type, content, suffix,
    source_tool, source_tool_version, format_name, format_version, recorded_at,
    artifact_registry,
):
    """Attach authoritative TACTO-owned native bytes to the exact UEIF revision.

    Source-store access remains in trusted host code. This function accepts
    bytes, never a client path or URL, verifies the immutable TACTO product
    snapshot identity, stores bytes through the UEIF host workspace, and
    registers digest-bound source provenance in the host artifact registry.
    """
    import re

    if not isinstance(product, Product):
        raise TypeError("product must be a TACTO Product")
    if not isinstance(content, bytes):
        raise TypeError("native artifact content must be bytes")
    if not content:
        raise ValueError("native artifact content must not be empty")
    if not isinstance(suffix, str) or not re.fullmatch(r"[a-z0-9_]{1,16}", suffix):
        raise ValueError("suffix must be a safe lowercase extension")
    if not callable(getattr(workspace, "get_project", None)) or not callable(
        getattr(workspace, "attach_native_artifact", None)
    ):
        raise TypeError("workspace must provide trusted UEIF project and artifact methods")
    if not isinstance(artifact_registry, ArtifactRegistry):
        raise TypeError("artifact_registry must implement ArtifactRegistry")

    project = workspace.get_project(project_id)
    manifest = ProjectManifest.from_dict(project.get("manifest"))
    expected_manifest = build_tacto_project_manifest(product, manifest.payload_ref)
    if (
        project.get("domain") != TACTO_DOMAIN
        or manifest.design_ref.domain != TACTO_DOMAIN
        or manifest.project_id != project_id
        or manifest.project_id != product.product_id
        or manifest.design_ref != expected_manifest.design_ref
    ):
        raise ValueError(
            "TACTO product identity or immutable revision does not match the UEIF project"
        )

    digest = hashlib.sha256(content).hexdigest()
    location = "workspace://eda/artifacts/{}.{}".format(digest, suffix)
    artifact_ref = ArtifactRef(
        artifact_id, "input", media_type, location, digest, len(content),
    )
    record = NativeArtifactRecord(
        artifact_ref=artifact_ref,
        project_id=project_id,
        design_ref=manifest.design_ref,
        source_tool=source_tool,
        source_tool_version=source_tool_version,
        format_name=format_name,
        format_version=format_version,
        recorded_at=recorded_at,
        origin_kind="native",
    )
    attached = workspace.attach_native_artifact(
        project_id, artifact_id, media_type, content, suffix,
    )
    if ArtifactRef(**attached) != artifact_ref:
        raise ValueError(
            "UEIF workspace returned an artifact reference that differs from the verified source"
        )
    intake_artifact_bytes(artifact_registry, record, content)
    return record

def serialize_tacto_requirement_document(requirement):
    """Return canonical UTF-8 bytes for one TACTO-owned requirement."""
    if not isinstance(requirement, ProductRequirement):
        raise TypeError("requirement must be a TACTO ProductRequirement")
    rendered = json.dumps(
        requirement.to_dict(), sort_keys=True, separators=(",", ":"),
        ensure_ascii=True, allow_nan=False,
    )
    return rendered.encode("utf-8")


def build_tacto_requirement_ref(
    product, requirement, payload_ref, recorded_at,
    owner_ref=None, requirement_ref_id=None,
):
    """Create a digest-bound UEIF reference to a requirement owned by TACTO."""
    from .models import Product

    if not isinstance(product, Product):
        raise TypeError("product must be a TACTO Product")
    if not isinstance(requirement, ProductRequirement):
        raise TypeError("requirement must be a TACTO ProductRequirement")
    if requirement.requirement_id not in {
        item.requirement_id for item in product.requirements
    }:
        raise ValueError("requirement does not belong to the supplied TACTO product")
    if not isinstance(payload_ref, PayloadRef):
        raise TypeError("payload_ref must be a UEIF PayloadRef")
    manifest = build_tacto_project_manifest(product, payload_ref)
    return RequirementRef.from_payload(
        requirement_ref_id=requirement_ref_id or "tacto-" + requirement.requirement_id,
        domain_requirement_id=requirement.requirement_id,
        design_ref=manifest.design_ref,
        source_ref=requirement.source or "unknown",
        owner_ref=owner_ref or requirement.owner_ref,
        payload_ref=payload_ref,
        payload_bytes=serialize_tacto_requirement_document(requirement),
        recorded_at=recorded_at,
    )


__all__ = [
    "TACTO_UEIF_ADAPTER_VERSION",
    "TACTO_DOMAIN",
    "serialize_tacto_product_document",
    "build_tacto_project_manifest",
    "build_tacto_eda_request",
    "serialize_tacto_requirement_document",
    "build_tacto_requirement_ref",
    "attach_tacto_native_artifact",
]
