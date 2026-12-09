"""Evidence-bundle-bound human verification review gates.

This composes the Q3.6 human review ledger with Q4.6 integrity-checked
evidence bundles. UEIF records declared decisions; hosts authenticate actors,
authorize actions and provide durable append-only storage.
"""
from dataclasses import dataclass
from datetime import datetime
from typing import Tuple

from .contracts import _canonical_digest, _digest, _text
from .evidence_bundle import EvidenceBundleManifest
from .reviews import ReviewDecisionLedger
from .revisions import RevisionNodeRef


VERIFICATION_REVIEW_GATE_SCHEMA_VERSION = "1.0"


def _aware_timestamp(value, label):
    value = _text(value, label)
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("{} must be an ISO-8601 timestamp".format(label)) from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("{} must include a timezone".format(label))
    return parsed


@dataclass(frozen=True)
class VerificationReviewGate:
    """Review requirements bound to one exact revision and evidence bundle."""

    gate_id: str
    target_revision: RevisionNodeRef
    evidence_bundle_id: str
    evidence_bundle_digest: str
    required_reviewer_refs: Tuple[str, ...]
    created_at: str
    schema_version: str = VERIFICATION_REVIEW_GATE_SCHEMA_VERSION

    def __post_init__(self):
        object.__setattr__(self, "gate_id", _text(self.gate_id, "gate_id"))
        object.__setattr__(self, "evidence_bundle_id", _text(self.evidence_bundle_id, "evidence_bundle_id"))
        if not isinstance(self.target_revision, RevisionNodeRef):
            raise TypeError("target_revision must be a RevisionNodeRef")
        if self.schema_version != VERIFICATION_REVIEW_GATE_SCHEMA_VERSION:
            raise ValueError("unsupported verification review gate schema version")
        _digest(self.evidence_bundle_digest, "evidence_bundle_digest")
        reviewers = tuple(sorted({_text(item, "reviewer_ref") for item in self.required_reviewer_refs}))
        if not reviewers or len(reviewers) != len(tuple(self.required_reviewer_refs)):
            raise ValueError("required_reviewer_refs must be non-empty and unique")
        object.__setattr__(self, "required_reviewer_refs", reviewers)
        _aware_timestamp(self.created_at, "created_at")

    @classmethod
    def from_bundle(cls, gate_id, bundle, required_reviewer_refs, created_at):
        if not isinstance(bundle, EvidenceBundleManifest):
            raise TypeError("bundle must be an EvidenceBundleManifest")
        return cls(
            gate_id=gate_id,
            target_revision=bundle.target_revision,
            evidence_bundle_id=bundle.bundle_id,
            evidence_bundle_digest=bundle.digest(),
            required_reviewer_refs=tuple(required_reviewer_refs),
            created_at=created_at,
        )

    def as_dict(self):
        return {
            "schema_version": self.schema_version,
            "gate_id": self.gate_id,
            "target_revision": self.target_revision.as_dict(),
            "target_revision_digest": self.target_revision.digest(),
            "evidence_bundle_id": self.evidence_bundle_id,
            "evidence_bundle_digest": self.evidence_bundle_digest,
            "required_reviewer_refs": list(self.required_reviewer_refs),
            "created_at": self.created_at,
        }

    def digest(self):
        return _canonical_digest(self.as_dict())


@dataclass(frozen=True)
class VerificationReviewException:
    """A human-requested exception; rationale never silently waives a check."""

    exception_id: str
    gate_id: str
    target_revision: RevisionNodeRef
    evidence_bundle_digest: str
    subject_ref: str
    rationale: str
    requested_by: str
    requested_at: str
    schema_version: str = VERIFICATION_REVIEW_GATE_SCHEMA_VERSION

    def __post_init__(self):
        for name in ("exception_id", "gate_id", "subject_ref", "requested_by"):
            object.__setattr__(self, name, _text(getattr(self, name), name))
        if not isinstance(self.target_revision, RevisionNodeRef):
            raise TypeError("target_revision must be a RevisionNodeRef")
        if self.schema_version != VERIFICATION_REVIEW_GATE_SCHEMA_VERSION:
            raise ValueError("unsupported verification review gate schema version")
        _digest(self.evidence_bundle_digest, "evidence_bundle_digest")
        rationale = self.rationale.strip() if isinstance(self.rationale, str) else None
        if rationale is None:
            raise TypeError("rationale must be a string")
        if not rationale:
            raise ValueError("exception rationale is required")
        object.__setattr__(self, "rationale", rationale)
        _aware_timestamp(self.requested_at, "requested_at")

    def as_dict(self):
        return {
            "schema_version": self.schema_version,
            "exception_id": self.exception_id,
            "gate_id": self.gate_id,
            "target_revision": self.target_revision.as_dict(),
            "target_revision_digest": self.target_revision.digest(),
            "evidence_bundle_digest": self.evidence_bundle_digest,
            "subject_ref": self.subject_ref,
            "rationale": self.rationale,
            "requested_by": self.requested_by,
            "requested_at": self.requested_at,
        }

    def digest(self):
        return _canonical_digest(self.as_dict())


@dataclass(frozen=True)
class VerificationReviewGateReport:
    """Deterministic gate evaluation with decision and event audit digests."""

    gate: VerificationReviewGate
    as_of: str
    status: str
    reviewer_statuses: Tuple[dict, ...]
    exception_statuses: Tuple[dict, ...]
    decision_digests: Tuple[str, ...]
    event_digests: Tuple[str, ...]

    def as_dict(self):
        return {
            "gate": self.gate.as_dict(),
            "gate_digest": self.gate.digest(),
            "as_of": self.as_of,
            "status": self.status,
            "reviewer_statuses": list(self.reviewer_statuses),
            "exception_statuses": list(self.exception_statuses),
            "decision_digests": list(self.decision_digests),
            "event_digests": list(self.event_digests),
        }

    def digest(self):
        return _canonical_digest(self.as_dict())


def evaluate_verification_review_gate(gate, ledger, as_of, exceptions=()):
    """Resolve human sign-off for the exact gate, bundle and revision.

    General sign-off decisions use review_scope='verification_gate' and metadata
    keys verification_review_gate_id/evidence_bundle_digest. Exception approvals
    use review_scope='verification_gate_exception' and additionally bind
    exception_id. Every required reviewer must approve the gate and each
    exception. Rejection, change requests, expiry or revocation never count as
    approval. The function does not authenticate reviewers or persist records.
    """
    if not isinstance(gate, VerificationReviewGate):
        raise TypeError("gate must be a VerificationReviewGate")
    if not isinstance(ledger, ReviewDecisionLedger):
        raise TypeError("ledger must be a ReviewDecisionLedger")
    instant = _aware_timestamp(as_of, "as_of")
    if instant < _aware_timestamp(gate.created_at, "created_at"):
        raise ValueError("as_of cannot predate gate creation")
    exceptions = tuple(exceptions)
    if any(not isinstance(item, VerificationReviewException) for item in exceptions):
        raise TypeError("exceptions must contain VerificationReviewException values")
    exception_ids = [item.exception_id for item in exceptions]
    if len(exception_ids) != len(set(exception_ids)):
        raise ValueError("exception IDs must be unique")
    for item in exceptions:
        if item.gate_id != gate.gate_id or item.target_revision != gate.target_revision:
            raise ValueError("exception must bind to the exact review gate and revision")
        if item.evidence_bundle_digest != gate.evidence_bundle_digest:
            raise ValueError("exception evidence bundle digest does not match the gate")
        if _aware_timestamp(item.requested_at, "requested_at") > instant:
            raise ValueError("as_of cannot predate an exception request")

    decisions = []
    events = []
    for decision in ledger.list_for_revision(gate.target_revision):
        metadata = decision.metadata
        if (
            metadata.get("verification_review_gate_id") == gate.gate_id
            and metadata.get("evidence_bundle_digest") == gate.evidence_bundle_digest
            and decision.review_scope in ("verification_gate", "verification_gate_exception")
        ):
            if decision.reviewer_ref not in gate.required_reviewer_refs:
                continue
            exception_id = metadata.get("exception_id", "")
            if decision.review_scope == "verification_gate" and exception_id:
                continue
            if decision.review_scope == "verification_gate_exception" and exception_id not in exception_ids:
                continue
            decisions.append(decision)
            events.extend(ledger.get_events(decision.decision_id))

    def resolve(scope, exception_id=""):
        matching = [
            item for item in decisions
            if item.review_scope == scope
            and item.metadata.get("exception_id", "") == exception_id
        ]
        by_reviewer = {}
        for item in matching:
            if item.reviewer_ref in by_reviewer:
                raise ValueError("multiple decisions found for one reviewer and review scope")
            by_reviewer[item.reviewer_ref] = item
        statuses = []
        for reviewer in gate.required_reviewer_refs:
            decision = by_reviewer.get(reviewer)
            status = ledger.status_at(decision.decision_id, as_of) if decision else "pending"
            statuses.append({
                "reviewer_ref": reviewer,
                "decision_id": decision.decision_id if decision else "",
                "status": status,
                "decision_digest": decision.digest() if decision else "",
            })
        values = [item["status"] for item in statuses]
        if any(value in ("rejected", "changes_requested", "revoked", "expired") for value in values):
            result = "rejected" if "rejected" in values else "changes_requested" if "changes_requested" in values else "invalidated"
        elif all(value == "approved" for value in values):
            result = "approved"
        else:
            result = "pending"
        return result, tuple(statuses)

    gate_status, reviewer_statuses = resolve("verification_gate")
    exception_statuses = []
    exception_results = []
    for exception in sorted(exceptions, key=lambda item: item.exception_id):
        status, approvals = resolve("verification_gate_exception", exception.exception_id)
        exception_results.append(status)
        exception_statuses.append({
            "exception_id": exception.exception_id,
            "exception_digest": exception.digest(),
            "subject_ref": exception.subject_ref,
            "rationale": exception.rationale,
            "status": status,
            "reviewers": list(approvals),
        })

    if gate_status != "approved":
        final_status = gate_status
    elif any(status != "approved" for status in exception_results):
        final_status = "exception_review_pending" if all(status == "pending" for status in exception_results) else "exception_review_incomplete"
    else:
        final_status = "approved"

    return VerificationReviewGateReport(
        gate=gate,
        as_of=as_of,
        status=final_status,
        reviewer_statuses=reviewer_statuses,
        exception_statuses=tuple(exception_statuses),
        decision_digests=tuple(sorted(item.digest() for item in decisions)),
        event_digests=tuple(sorted(item.digest() for item in events)),
    )


__all__ = [
    "VERIFICATION_REVIEW_GATE_SCHEMA_VERSION",
    "VerificationReviewGate",
    "VerificationReviewException",
    "VerificationReviewGateReport",
    "evaluate_verification_review_gate",
]
