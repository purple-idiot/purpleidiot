"""Deterministic manufacturing handoff index for verified Q12 evidence.

This is a traceable software handoff manifest, not a fabrication package. It
indexes the evidence artifacts already produced by Q12 and preserves blocked
foundry/qualification dependencies without contacting external systems.
"""
from dataclasses import dataclass
import hashlib
import json
import re
from types import MappingProxyType

from .reference_evidence import ReferenceEvidenceBundle, verify_reference_evidence_bundle


MANUFACTURING_HANDOFF_SCHEMA_VERSION = "1.0"
_REQUIRED_ARTIFACTS = frozenset((
    "q12.1-baseline", "q12.2-design-workflow", "q12.3-layout-handoff",
    "q12.3-layout-svg", "q12.4-characterization-dataset",
    "q12.4-characterization-analysis", "q12.4-calibration-revision",
    "q12.4-calibration-approvals",
))
_HEX_DIGEST = re.compile(r"^[0-9a-f]{64}$")


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False)


def _digest(value):
    return hashlib.sha256(_canonical(value).encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class ManufacturingHandoffManifest:
    """Immutable index binding a Q12 evidence bundle to manufacturing review.

    The manifest includes references and digests, not fabrication-ready mask
    data or foundry instructions. All external manufacturing gates stay blocked
    until separately supplied qualified evidence exists.
    """

    design_id: str
    design_revision: str
    source_bundle_digest: str
    evidence_classification: str
    artifact_index: tuple
    blocked_dependencies: dict
    scope: str
    manifest_digest: str

    @classmethod
    def create(cls, evidence_bundle):
        if not isinstance(evidence_bundle, ReferenceEvidenceBundle):
            raise TypeError("evidence_bundle must be a ReferenceEvidenceBundle")
        verification = verify_reference_evidence_bundle(evidence_bundle)
        if not verification.passed:
            raise ValueError("Q12 evidence bundle failed verification: {}".format(
                "; ".join(verification.errors)))
        by_id = {item.artifact_id: item for item in evidence_bundle.artifacts}
        missing = _REQUIRED_ARTIFACTS.difference(by_id)
        if missing:
            raise ValueError("Q12 evidence bundle is missing required artifacts: {}".format(
                ", ".join(sorted(missing))))
        index = tuple(sorted((
            item.artifact_id, item.media_type, item.sha256
        ) for item in evidence_bundle.artifacts))
        blocked = {
            "physical_qualification": "not_established",
            "foundry_signoff": "blocked",
            "pdk_selection": "unselected",
            "manufacturing_submission": "not_submitted",
        }
        body = {
            "schema_version": MANUFACTURING_HANDOFF_SCHEMA_VERSION,
            "design_id": evidence_bundle.design_id,
            "design_revision": evidence_bundle.design_revision,
            "source_bundle_digest": evidence_bundle.bundle_digest,
            "evidence_classification": evidence_bundle.evidence_classification,
            "artifact_index": [
                {"artifact_id": name, "media_type": media, "sha256": digest}
                for name, media, digest in index
            ],
            "blocked_dependencies": blocked,
            "scope": "design_evidence_index_not_fabrication_package",
        }
        return cls(
            evidence_bundle.design_id, evidence_bundle.design_revision,
            evidence_bundle.bundle_digest, evidence_bundle.evidence_classification,
            index, MappingProxyType(blocked), body["scope"], _digest(body),
        )

    def as_dict(self):
        return {
            "schema_version": MANUFACTURING_HANDOFF_SCHEMA_VERSION,
            "design_id": self.design_id,
            "design_revision": self.design_revision,
            "source_bundle_digest": self.source_bundle_digest,
            "evidence_classification": self.evidence_classification,
            "artifact_index": [
                {"artifact_id": name, "media_type": media, "sha256": digest}
                for name, media, digest in self.artifact_index
            ],
            "blocked_dependencies": dict(self.blocked_dependencies),
            "scope": self.scope,
            "manifest_digest": self.manifest_digest,
        }

    def to_json(self):
        """Return canonical JSON suitable for review or downstream import."""
        return _canonical(self.as_dict())

    def verify(self):
        """Check manifest references and local digest integrity only."""
        errors = []
        if (not isinstance(self.source_bundle_digest, str)
                or not _HEX_DIGEST.fullmatch(self.source_bundle_digest)):
            errors.append("invalid_source_bundle_digest")
        if not isinstance(self.artifact_index, (tuple, list)):
            errors.append("invalid_artifact_index")
            artifact_index = ()
        else:
            artifact_index = self.artifact_index
        valid_items = [item for item in artifact_index
                       if isinstance(item, (tuple, list)) and len(item) == 3]
        if len(valid_items) != len(artifact_index):
            errors.append("invalid_artifact_index_entry")
        if len(valid_items) != len({item[0] for item in valid_items}):
            errors.append("duplicate_artifact_id")
        artifact_ids = {item[0] for item in valid_items}
        missing = _REQUIRED_ARTIFACTS.difference(artifact_ids)
        if missing:
            errors.append("missing_required_artifacts")
        for artifact_id, media_type, digest in valid_items:
            if not isinstance(artifact_id, str) or not artifact_id.strip():
                errors.append("invalid_artifact_id")
            if not isinstance(media_type, str) or not media_type.strip():
                errors.append("invalid_media_type")
            if not isinstance(digest, str) or not _HEX_DIGEST.fullmatch(digest):
                errors.append("invalid_artifact_digest")
        if self.scope != "design_evidence_index_not_fabrication_package":
            errors.append("invalid_scope")
        if self.blocked_dependencies != {
            "physical_qualification": "not_established",
            "foundry_signoff": "blocked",
            "pdk_selection": "unselected",
            "manufacturing_submission": "not_submitted",
        }:
            errors.append("manufacturing_dependencies_not_fail_closed")
        try:
            expected = _digest({key: value for key, value in self.as_dict().items()
                                if key != "manifest_digest"})
            if expected != self.manifest_digest:
                errors.append("manifest_digest_mismatch")
        except (TypeError, ValueError):
            errors.append("manifest_payload_invalid")
        return not errors, tuple(errors)


def build_manufacturing_handoff_manifest(evidence_bundle):
    """Create a handoff index only from a fully verified Q12 evidence bundle."""
    return ManufacturingHandoffManifest.create(evidence_bundle)
