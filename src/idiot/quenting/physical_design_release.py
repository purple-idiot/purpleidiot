"""Deterministic Q7 physical-design evidence bundle and release gate.

This module validates the completeness and identity of caller-supplied evidence.
It does not execute EDA tools, authenticate evidence issuers, inspect artifact
bytes, certify a foundry flow, or grant manufacturing authorization.
"""
import hashlib
import json
import re
from dataclasses import dataclass, field

PHYSICAL_RELEASE_SCHEMA_VERSION = "1.0"
_SHA256 = re.compile(r"^[0-9a-f]{64}$")

CORE_REQUIRED_EVIDENCE = (
    "logical_netlist",
    "placement",
    "pdk_manifest",
    "design_rule_deck",
    "geometry",
    "drc",
    "lvs",
    "layout_export",
    "packaging",
    "regression",
    "package_audit",
    "independent_review",
    "foundry_signoff",
)
SUPPORTED_EVIDENCE_KINDS = frozenset(
    CORE_REQUIRED_EVIDENCE + ("electromagnetic", "optical", "thermal")
)
_EVIDENCE_STATUSES = frozenset(("passed", "failed", "not_run"))


def _text(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("{} must be a non-empty string".format(label))
    return value.strip()


def _digest(value, label):
    if not isinstance(value, str) or not _SHA256.fullmatch(value):
        raise ValueError("{} must be a lowercase SHA-256 digest".format(label))
    return value


def _json_value(value, label):
    if not isinstance(value, dict):
        raise TypeError("{} must be a dictionary".format(label))
    try:
        return json.loads(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     allow_nan=False))
    except (TypeError, ValueError) as exc:
        raise ValueError("{} must be finite JSON-compatible data".format(label)) from exc


def _canonical_digest(value):
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"),
                         ensure_ascii=True, allow_nan=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class PhysicalDesignEvidence:
    """One caller-supplied evidence assertion bound to a design and exact PDK."""

    evidence_id: str
    evidence_kind: str
    status: str
    design_id: str
    design_revision: str
    pdk_id: str
    pdk_revision: str
    pdk_manifest_digest: str
    source: str
    artifact_name: str
    artifact_location: str
    artifact_sha256: str
    provenance: dict = field(default_factory=dict)
    independent: bool = False
    schema_version: str = PHYSICAL_RELEASE_SCHEMA_VERSION

    def __post_init__(self):
        for key in ("evidence_id", "design_id", "design_revision", "pdk_id",
                    "pdk_revision", "source", "artifact_name", "artifact_location"):
            object.__setattr__(self, key, _text(getattr(self, key), key))
        if self.schema_version != PHYSICAL_RELEASE_SCHEMA_VERSION:
            raise ValueError("unsupported physical release evidence schema")
        if self.evidence_kind not in SUPPORTED_EVIDENCE_KINDS:
            raise ValueError("unsupported evidence_kind")
        if self.status not in _EVIDENCE_STATUSES:
            raise ValueError("unsupported evidence status")
        if not isinstance(self.independent, bool):
            raise TypeError("independent must be a boolean declaration")
        _digest(self.pdk_manifest_digest, "pdk_manifest_digest")
        _digest(self.artifact_sha256, "artifact_sha256")
        object.__setattr__(self, "provenance", _json_value(self.provenance, "provenance"))
        if not self.provenance:
            raise ValueError("evidence provenance must not be empty")
        if self.evidence_kind in ("independent_review", "foundry_signoff") and not self.independent:
            raise ValueError("{} evidence must declare independent=True".format(self.evidence_kind))

    def as_dict(self):
        return {
            "schema_version": self.schema_version,
            "evidence_id": self.evidence_id,
            "evidence_kind": self.evidence_kind,
            "status": self.status,
            "design_id": self.design_id,
            "design_revision": self.design_revision,
            "pdk_id": self.pdk_id,
            "pdk_revision": self.pdk_revision,
            "pdk_manifest_digest": self.pdk_manifest_digest,
            "source": self.source,
            "artifact_name": self.artifact_name,
            "artifact_location": self.artifact_location,
            "artifact_sha256": self.artifact_sha256,
            "provenance": self.provenance,
            "independent": self.independent,
        }


@dataclass(frozen=True)
class PhysicalDesignReleaseRequest:
    """Release-gate request with explicit design/PDK identity and evidence scope."""

    release_id: str
    design_id: str
    design_revision: str
    pdk_id: str
    pdk_revision: str
    pdk_manifest_digest: str
    required_evidence_kinds: tuple = CORE_REQUIRED_EVIDENCE
    schema_version: str = PHYSICAL_RELEASE_SCHEMA_VERSION
    metadata: dict = field(default_factory=dict)

    def __post_init__(self):
        for key in ("release_id", "design_id", "design_revision", "pdk_id", "pdk_revision"):
            object.__setattr__(self, key, _text(getattr(self, key), key))
        if self.schema_version != PHYSICAL_RELEASE_SCHEMA_VERSION:
            raise ValueError("unsupported physical release schema version")
        _digest(self.pdk_manifest_digest, "pdk_manifest_digest")
        kinds = tuple(self.required_evidence_kinds)
        if not set(CORE_REQUIRED_EVIDENCE).issubset(kinds):
            raise ValueError("required evidence must include the complete Q7 core gate")
        if len(set(kinds)) != len(kinds) or any(k not in SUPPORTED_EVIDENCE_KINDS for k in kinds):
            raise ValueError("required_evidence_kinds must be unique supported evidence kinds")
        object.__setattr__(self, "required_evidence_kinds", kinds)
        object.__setattr__(self, "metadata", _json_value(self.metadata, "metadata"))

    def as_dict(self):
        return {
            "schema_version": self.schema_version,
            "release_id": self.release_id,
            "design_id": self.design_id,
            "design_revision": self.design_revision,
            "pdk_id": self.pdk_id,
            "pdk_revision": self.pdk_revision,
            "pdk_manifest_digest": self.pdk_manifest_digest,
            "required_evidence_kinds": sorted(self.required_evidence_kinds),
            "metadata": self.metadata,
        }

    def digest(self):
        return _canonical_digest(self.as_dict())


@dataclass(frozen=True)
class PhysicalDesignReleaseReport:
    accepted: bool
    passed: bool
    decision: str
    release_id: str
    request_digest: str
    evidence_bundle_digest: str
    evidence_count: int
    covered_evidence_kinds: tuple
    missing_evidence_kinds: tuple
    failed_evidence_ids: tuple
    identity_mismatch_ids: tuple
    duplicate_evidence_ids: tuple
    warnings: tuple

    def as_dict(self):
        return {
            "schema_version": PHYSICAL_RELEASE_SCHEMA_VERSION,
            "accepted": self.accepted,
            "passed": self.passed,
            "decision": self.decision,
            "release_id": self.release_id,
            "request_digest": self.request_digest,
            "evidence_bundle_digest": self.evidence_bundle_digest,
            "evidence_count": self.evidence_count,
            "covered_evidence_kinds": list(self.covered_evidence_kinds),
            "missing_evidence_kinds": list(self.missing_evidence_kinds),
            "failed_evidence_ids": list(self.failed_evidence_ids),
            "identity_mismatch_ids": list(self.identity_mismatch_ids),
            "duplicate_evidence_ids": list(self.duplicate_evidence_ids),
            "warnings": list(self.warnings),
            "scope": "evidence_completeness_gate_not_independent_physical_validation_or_manufacturing_authorization",
        }


@dataclass(frozen=True)
class PhysicalDesignEvidenceBundle:
    """Stable evidence manifest; source artifacts remain external references."""

    request: PhysicalDesignReleaseRequest
    evidence: tuple
    report: PhysicalDesignReleaseReport
    schema_version: str = PHYSICAL_RELEASE_SCHEMA_VERSION

    def as_dict(self):
        return {
            "schema_version": self.schema_version,
            "request": self.request.as_dict(),
            "evidence": [item.as_dict() for item in sorted(
                self.evidence, key=lambda item: (item.evidence_kind, item.evidence_id)
            )],
            "report": self.report.as_dict(),
            "scope": "deterministic_manifest_of_caller_supplied_evidence_references",
        }

    def digest(self):
        return _canonical_digest(self.as_dict())


class PhysicalDesignReleaseGate:
    """Evaluate required evidence completeness without executing external tools."""

    def evaluate(self, request, evidence):
        if not isinstance(request, PhysicalDesignReleaseRequest):
            raise TypeError("request must be a PhysicalDesignReleaseRequest")
        try:
            records = tuple(evidence)
        except TypeError as exc:
            raise TypeError("evidence must be iterable") from exc
        if any(not isinstance(item, PhysicalDesignEvidence) for item in records):
            raise TypeError("evidence must contain PhysicalDesignEvidence values")

        ids = [item.evidence_id for item in records]
        duplicate_ids = tuple(sorted({item for item in ids if ids.count(item) > 1}))
        mismatches = []
        failed = []
        covered = set()
        for item in records:
            if (item.design_id, item.design_revision, item.pdk_id, item.pdk_revision,
                    item.pdk_manifest_digest) != (
                    request.design_id, request.design_revision, request.pdk_id,
                    request.pdk_revision, request.pdk_manifest_digest):
                mismatches.append(item.evidence_id)
            if item.status == "failed":
                failed.append(item.evidence_id)
            if item.status == "passed":
                covered.add(item.evidence_kind)

        missing = tuple(sorted(set(request.required_evidence_kinds) - covered))
        warnings = (
            "Evidence source identity, reviewer independence, PDK provenance and foundry authority are caller-declared and not authenticated.",
            "Artifact locations and SHA-256 values are recorded but artifact bytes are not fetched or independently verified.",
            "A complete evidence checklist is not a DRC/LVS engine result, physical validation, foundry acceptance or manufacturing authorization.",
            "This gate does not create a real PDK fixture; production use requires a technology-specific fixture and independent engineering/foundry review.",
        )
        bundle_payload = {
            "request": request.as_dict(),
            "evidence": [item.as_dict() for item in sorted(
                records, key=lambda item: (item.evidence_kind, item.evidence_id)
            )],
        }
        bundle_digest = _canonical_digest(bundle_payload)
        accepted = not duplicate_ids and not mismatches
        passed = (accepted and not missing and not failed)
        decision = "evidence_complete_external_review_required" if passed else "blocked_missing_or_invalid_evidence"
        return PhysicalDesignReleaseReport(
            accepted=accepted,
            passed=passed,
            decision=decision,
            release_id=request.release_id,
            request_digest=request.digest(),
            evidence_bundle_digest=bundle_digest,
            evidence_count=len(records),
            covered_evidence_kinds=tuple(sorted(covered)),
            missing_evidence_kinds=missing,
            failed_evidence_ids=tuple(sorted(failed)),
            identity_mismatch_ids=tuple(sorted(mismatches)),
            duplicate_evidence_ids=duplicate_ids,
            warnings=warnings,
        )

    def build_bundle(self, request, evidence):
        records = tuple(evidence)
        report = self.evaluate(request, records)
        return PhysicalDesignEvidenceBundle(request, records, report)
