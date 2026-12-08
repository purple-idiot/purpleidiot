"""Q12.6 independent review and qualification boundary gate.

This module records an independent, digest-bound review of a Q12.5 evidence
bundle. It does not perform or imply physical qualification, foundry sign-off,
or production authorization.
"""
import hashlib
import json
from dataclasses import dataclass
from datetime import datetime

from .reference_evidence import (
    ReferenceEvidenceBundle,
    verify_reference_evidence_bundle,
)

REFERENCE_REVIEW_SCHEMA_VERSION = "1.0"
REQUIRED_REVIEW_CHECKS = (
    "bundle_integrity",
    "upstream_traceability",
    "reproducibility_metadata",
    "evidence_classification",
    "calibration_provenance",
    "physical_handoff_limitations",
    "external_dependencies",
    "risk_and_findings",
)
_CHECK_VALUES = frozenset(("pass", "fail", "not_applicable"))
_FINDING_SEVERITIES = frozenset(("info", "minor", "major", "blocking"))
_FINDING_STATUSES = frozenset(("open", "resolved", "accepted"))


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False)


def _digest(value):
    return hashlib.sha256(_canonical(value).encode("utf-8")).hexdigest()


def _required_text(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("{} must be a non-empty string".format(label))
    return value.strip()


def _timestamp(value):
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (AttributeError, TypeError, ValueError) as exc:
        raise ValueError("reviewed_at_utc must be ISO 8601") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("reviewed_at_utc must include a timezone")
    return parsed


def _snapshot(value, label):
    try:
        result = json.loads(_canonical(value))
    except (TypeError, ValueError) as exc:
        raise ValueError("{} must be finite JSON-compatible data".format(label)) from exc
    if not isinstance(result, dict):
        raise ValueError("{} must be a JSON object".format(label))
    return result


class _FrozenDict(dict):
    def _immutable(self, *args, **kwargs):
        raise TypeError("review record snapshots are immutable")

    __setitem__ = __delitem__ = clear = pop = popitem = setdefault = update = _immutable


def _freeze(value):
    if isinstance(value, dict):
        return _FrozenDict((key, _freeze(item)) for key, item in value.items())
    if isinstance(value, list):
        return tuple(_freeze(item) for item in value)
    return value


@dataclass(frozen=True)
class ReviewFinding:
    finding_id: str
    severity: str
    status: str
    description: str
    resolution_rationale: str = ""

    def as_dict(self):
        return {
            "finding_id": self.finding_id,
            "severity": self.severity,
            "status": self.status,
            "description": self.description,
            "resolution_rationale": self.resolution_rationale,
        }


@dataclass(frozen=True)
class ReferenceIndependentReview:
    design_id: str
    design_revision: str
    bundle_digest: str
    reviewer_identity: str
    reviewer_role: str
    submitter_identity: str
    reviewed_at_utc: str
    review_scope: str
    checklist: dict
    findings: tuple
    external_evidence_references: tuple
    decision: str
    qualification_status: dict
    limitations: tuple
    review_digest: str

    def as_dict(self):
        return {
            "schema_version": REFERENCE_REVIEW_SCHEMA_VERSION,
            "design_id": self.design_id,
            "design_revision": self.design_revision,
            "bundle_digest": self.bundle_digest,
            "reviewer_identity": self.reviewer_identity,
            "reviewer_role": self.reviewer_role,
            "submitter_identity": self.submitter_identity,
            "reviewed_at_utc": self.reviewed_at_utc,
            "review_scope": self.review_scope,
            "checklist": self.checklist,
            "findings": [item.as_dict() for item in self.findings],
            "external_evidence_references": list(self.external_evidence_references),
            "decision": self.decision,
            "qualification_status": self.qualification_status,
            "limitations": list(self.limitations),
            "review_digest": self.review_digest,
        }

    def canonical_json(self):
        return _canonical(self.as_dict())


@dataclass(frozen=True)
class ReferenceIndependentReviewReport:
    passed: bool
    decision: str
    review_digest: str
    bundle_digest: str
    errors: tuple
    warnings: tuple

    def as_dict(self):
        return {
            "passed": self.passed,
            "decision": self.decision,
            "review_digest": self.review_digest,
            "bundle_digest": self.bundle_digest,
            "errors": list(self.errors),
            "warnings": list(self.warnings),
            "qualification_status": {
                "software_evidence_review": self.decision,
                "physical_qualification": "not_established",
                "foundry_signoff": "not_established",
                "production_authorization": "not_established",
            },
        }


def _normalize_checklist(checklist):
    if not isinstance(checklist, dict):
        raise TypeError("checklist must be a mapping")
    missing = sorted(set(REQUIRED_REVIEW_CHECKS) - set(checklist))
    extra = sorted(set(checklist) - set(REQUIRED_REVIEW_CHECKS))
    if missing:
        raise ValueError("required checklist responses missing: {}".format(", ".join(missing)))
    if extra:
        raise ValueError("unknown checklist responses: {}".format(", ".join(extra)))
    normalized = {}
    for key in REQUIRED_REVIEW_CHECKS:
        response = checklist[key]
        if isinstance(response, str):
            response = {"response": response, "rationale": ""}
        if not isinstance(response, dict):
            raise ValueError("checklist.{} must be a response object".format(key))
        answer = _required_text(response.get("response"), "checklist.{}.response".format(key)).lower()
        if answer not in _CHECK_VALUES:
            raise ValueError("checklist.{} response must be pass, fail or not_applicable".format(key))
        rationale = response.get("rationale", "")
        if not isinstance(rationale, str):
            raise ValueError("checklist.{}.rationale must be text".format(key))
        if answer == "not_applicable" and not rationale.strip():
            raise ValueError("checklist.{} not_applicable requires rationale".format(key))
        normalized[key] = {"response": answer, "rationale": rationale.strip()}
    return normalized


def _normalize_findings(findings):
    result = []
    seen = set()
    for item in findings or ():
        if isinstance(item, ReviewFinding):
            finding = item
        elif isinstance(item, dict):
            finding = ReviewFinding(
                _required_text(item.get("finding_id"), "finding_id"),
                _required_text(item.get("severity"), "finding severity").lower(),
                _required_text(item.get("status"), "finding status").lower(),
                _required_text(item.get("description"), "finding description"),
                item.get("resolution_rationale", ""),
            )
        else:
            raise TypeError("findings must contain ReviewFinding or mapping values")
        if finding.finding_id in seen:
            raise ValueError("finding_id values must be unique")
        seen.add(finding.finding_id)
        if finding.severity not in _FINDING_SEVERITIES:
            raise ValueError("unsupported finding severity: {}".format(finding.severity))
        if finding.status not in _FINDING_STATUSES:
            raise ValueError("unsupported finding status: {}".format(finding.status))
        if not isinstance(finding.resolution_rationale, str):
            raise ValueError("finding resolution_rationale must be text")
        if finding.status in ("resolved", "accepted") and not finding.resolution_rationale.strip():
            raise ValueError("resolved or accepted findings require resolution_rationale")
        result.append(finding)
    return tuple(result)


def _normalize_external_references(references):
    result = []
    for item in references or ():
        if not isinstance(item, dict):
            raise TypeError("external evidence references must be mappings")
        result.append({
            "kind": _required_text(item.get("kind"), "external evidence kind"),
            "reference": _required_text(item.get("reference"), "external evidence reference"),
            "description": _required_text(item.get("description"), "external evidence description"),
        })
    return tuple(_freeze(item) for item in result)


def build_reference_independent_review(
    bundle, reviewer_identity, reviewer_role, submitter_identity,
    reviewed_at_utc, review_scope, checklist, findings=(),
    external_evidence_references=(),
):
    """Create a deterministic independent review record bound to one Q12.5 digest."""
    if not isinstance(bundle, ReferenceEvidenceBundle):
        raise TypeError("bundle must be a ReferenceEvidenceBundle")
    verification = verify_reference_evidence_bundle(bundle)
    if not verification.passed:
        raise ValueError("Q12.5 evidence bundle verification failed: {}".format(
            "; ".join(verification.errors)))
    reviewer = _required_text(reviewer_identity, "reviewer_identity")
    submitter = _required_text(submitter_identity, "submitter_identity")
    if reviewer.casefold() == submitter.casefold():
        raise ValueError("independent reviewer must differ from submitter_identity")
    role = _required_text(reviewer_role, "reviewer_role")
    reviewed = _required_text(reviewed_at_utc, "reviewed_at_utc")
    _timestamp(reviewed)
    scope = _required_text(review_scope, "review_scope")
    checks = _normalize_checklist(checklist)
    normalized_findings = _normalize_findings(findings)
    external = _normalize_external_references(external_evidence_references)

    blocking_findings = [
        item for item in normalized_findings
        if item.severity in ("major", "blocking") and item.status == "open"
    ]
    failed_checks = [key for key, value in checks.items() if value["response"] == "fail"]
    decision = "accepted" if not blocking_findings and not failed_checks else "blocked"
    qualification = {
        "software_evidence_review": decision,
        "physical_qualification": "not_established",
        "foundry_signoff": "not_established",
        "production_authorization": "not_established",
        "external_evidence_references": "provided_not_independently_validated" if external else "none_provided",
    }
    limitations = (
        "Review independence is based on distinct declared identity strings; identity is not authenticated.",
        "External references are recorded as supplied and are not independently validated by this gate.",
        "Software evidence acceptance does not establish physical qualification, foundry sign-off or production authorization.",
        "No instrument acquisition, physical DRC/LVS, foundry review or production release is performed.",
    )
    body = {
        "schema_version": REFERENCE_REVIEW_SCHEMA_VERSION,
        "design_id": bundle.design_id,
        "design_revision": bundle.design_revision,
        "bundle_digest": bundle.bundle_digest,
        "reviewer_identity": reviewer,
        "reviewer_role": role,
        "submitter_identity": submitter,
        "reviewed_at_utc": reviewed,
        "review_scope": scope,
        "checklist": checks,
        "findings": [item.as_dict() for item in normalized_findings],
        "external_evidence_references": [dict(item) for item in external],
        "decision": decision,
        "qualification_status": qualification,
        "limitations": list(limitations),
    }
    review_digest = _digest(body)
    return ReferenceIndependentReview(
        bundle.design_id, bundle.design_revision, bundle.bundle_digest,
        reviewer, role, submitter, reviewed, scope, _freeze(checks),
        normalized_findings, external, decision, _freeze(qualification),
        limitations, review_digest,
    )


def verify_reference_independent_review(review, bundle):
    """Verify review integrity, bundle binding and fail-closed decision logic."""
    if not isinstance(review, ReferenceIndependentReview):
        raise TypeError("review must be a ReferenceIndependentReview")
    if not isinstance(bundle, ReferenceEvidenceBundle):
        raise TypeError("bundle must be a ReferenceEvidenceBundle")
    errors = []
    bundle_report = verify_reference_evidence_bundle(bundle)
    if not bundle_report.passed:
        errors.append("bound_evidence_bundle_invalid")
    if review.bundle_digest != bundle.bundle_digest:
        errors.append("review_bundle_digest_mismatch")
    if review.design_id != bundle.design_id or review.design_revision != bundle.design_revision:
        errors.append("review_design_identity_mismatch")
    try:
        _timestamp(review.reviewed_at_utc)
    except ValueError:
        errors.append("review_timestamp_invalid")
    if review.reviewer_identity.casefold() == review.submitter_identity.casefold():
        errors.append("reviewer_not_independent")
    try:
        normalized = _normalize_checklist(dict(review.checklist))
    except (TypeError, ValueError):
        normalized = {}
        errors.append("review_checklist_invalid")
    failed_checks = [key for key, value in normalized.items() if value["response"] == "fail"]
    blocking_findings = [
        item for item in review.findings
        if item.severity in ("major", "blocking") and item.status == "open"
    ]
    expected_decision = "accepted" if not failed_checks and not blocking_findings else "blocked"
    if review.decision != expected_decision:
        errors.append("review_decision_inconsistent")
    document = review.as_dict()
    declared = document.pop("review_digest", None)
    if declared != review.review_digest or _digest(document) != review.review_digest:
        errors.append("review_digest_mismatch")
    expected_qualification = {
        "software_evidence_review": expected_decision,
        "physical_qualification": "not_established",
        "foundry_signoff": "not_established",
        "production_authorization": "not_established",
        "external_evidence_references": (
            "provided_not_independently_validated"
            if review.external_evidence_references else "none_provided"
        ),
    }
    if dict(review.qualification_status) != expected_qualification:
        errors.append("qualification_boundary_status_mismatch")
    warnings = (
        "Reviewer identity is declared, not authenticated by this software gate.",
        "External evidence references are not independently validated.",
        "Software evidence acceptance is not physical qualification, foundry sign-off or production authorization.",
    )
    return ReferenceIndependentReviewReport(
        not errors, review.decision, review.review_digest, bundle.bundle_digest,
        tuple(errors), warnings,
    )
