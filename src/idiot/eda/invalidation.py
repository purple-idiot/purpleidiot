"""Digest-bound evidence invalidation candidates and human disposition.

This module identifies evidence attached to an exact changed revision or to
declared downstream impact candidates. It never silently marks evidence stale:
a domain owner or authorized host must record the disposition.
"""
from dataclasses import dataclass
from datetime import datetime
from typing import Iterable, Tuple

from .contracts import _canonical_digest, _text
from .revisions import RevisionImpactGraph, RevisionNodeRef


EVIDENCE_INVALIDATION_SCHEMA_VERSION = "1.0"
_EVIDENCE_KINDS = frozenset((
    "verification_execution", "review_decision", "artifact_conversion",
    "native_artifact", "readiness_report", "other",
))
_DECISIONS = frozenset(("confirmed_stale", "not_affected", "revalidated"))
_SHA256 = frozenset("0123456789abcdef")


def _digest(value, label):
    if (
        not isinstance(value, str) or len(value) != 64
        or any(character not in _SHA256 for character in value)
    ):
        raise ValueError("{} must be a lowercase SHA-256 digest".format(label))
    return value


def _timestamp(value, label):
    value = _text(value, label)
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("{} must be an ISO-8601 timestamp".format(label)) from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("{} must include a timezone".format(label))
    return parsed


@dataclass(frozen=True)
class EvidenceDependencyRef:
    """Exact evidence record and the immutable revision on which it depends."""

    evidence_kind: str
    evidence_id: str
    evidence_digest: str
    target_revision: RevisionNodeRef
    recorded_at: str
    schema_version: str = EVIDENCE_INVALIDATION_SCHEMA_VERSION

    def __post_init__(self):
        if self.schema_version != EVIDENCE_INVALIDATION_SCHEMA_VERSION:
            raise ValueError("unsupported evidence invalidation schema version")
        if self.evidence_kind not in _EVIDENCE_KINDS:
            raise ValueError("unsupported evidence_kind")
        for name in ("evidence_id", "recorded_at"):
            object.__setattr__(self, name, _text(getattr(self, name), name))
        object.__setattr__(self, "evidence_digest", _digest(self.evidence_digest, "evidence_digest"))
        _timestamp(self.recorded_at, "recorded_at")
        if not isinstance(self.target_revision, RevisionNodeRef):
            raise TypeError("target_revision must be a RevisionNodeRef")

    def as_dict(self):
        return {
            "schema_version": self.schema_version,
            "evidence_kind": self.evidence_kind,
            "evidence_id": self.evidence_id,
            "evidence_digest": self.evidence_digest,
            "target_revision": self.target_revision.as_dict(),
            "recorded_at": self.recorded_at,
        }

    def digest(self):
        return _canonical_digest(self.as_dict())


@dataclass(frozen=True)
class EvidenceInvalidationCandidate:
    """Potentially affected evidence; this is not a final stale-state decision."""

    dependency: EvidenceDependencyRef
    impact_edge_ids: Tuple[str, ...]
    impact_edge_digests: Tuple[str, ...]
    depth: int
    status: str = "potentially_stale"

    def __post_init__(self):
        if not isinstance(self.dependency, EvidenceDependencyRef):
            raise TypeError("dependency must be an EvidenceDependencyRef")
        edge_ids = tuple(_text(item, "edge_id") for item in self.impact_edge_ids)
        edge_digests = tuple(_digest(item, "impact_edge_digest") for item in self.impact_edge_digests)
        if len(edge_ids) != len(edge_digests):
            raise ValueError("impact edge IDs and digests must have equal lengths")
        if isinstance(self.depth, bool) or not isinstance(self.depth, int) or self.depth < 0:
            raise ValueError("depth must be a non-negative integer")
        if self.depth != len(edge_ids):
            raise ValueError("depth must equal the impact path length")
        if self.status != "potentially_stale":
            raise ValueError("candidate status must be potentially_stale")
        object.__setattr__(self, "impact_edge_ids", edge_ids)
        object.__setattr__(self, "impact_edge_digests", edge_digests)

    def as_dict(self):
        return {
            "dependency": self.dependency.as_dict(),
            "impact_edge_ids": list(self.impact_edge_ids),
            "impact_edge_digests": list(self.impact_edge_digests),
            "depth": self.depth,
            "status": self.status,
        }

    def digest(self):
        return _canonical_digest(self.as_dict())


@dataclass(frozen=True)
class EvidenceInvalidationReport:
    """Deterministic impact assessment for one immutable revision change."""

    change_id: str
    changed_revision: RevisionNodeRef
    replacement_revision: RevisionNodeRef
    recorded_at: str
    candidates: Tuple[EvidenceInvalidationCandidate, ...]
    schema_version: str = EVIDENCE_INVALIDATION_SCHEMA_VERSION

    def __post_init__(self):
        object.__setattr__(self, "change_id", _text(self.change_id, "change_id"))
        object.__setattr__(self, "recorded_at", _text(self.recorded_at, "recorded_at"))
        _timestamp(self.recorded_at, "recorded_at")
        if self.schema_version != EVIDENCE_INVALIDATION_SCHEMA_VERSION:
            raise ValueError("unsupported evidence invalidation schema version")
        if not isinstance(self.changed_revision, RevisionNodeRef) or not isinstance(self.replacement_revision, RevisionNodeRef):
            raise TypeError("change endpoints must be RevisionNodeRef values")
        old, new = self.changed_revision, self.replacement_revision
        if (old.project_id, old.domain, old.object_kind, old.object_id) != (
            new.project_id, new.domain, new.object_kind, new.object_id
        ):
            raise ValueError("replacement revision must identify the same project/domain/object")
        if old.identity == new.identity:
            raise ValueError("replacement revision must have a new immutable revision identity")
        if not old.content_digest or not new.content_digest or old.content_digest == new.content_digest:
            raise ValueError("change requires distinct, non-empty old and new content digests")
        candidates = tuple(self.candidates)
        if any(not isinstance(item, EvidenceInvalidationCandidate) for item in candidates):
            raise TypeError("candidates must contain EvidenceInvalidationCandidate values")
        keys = [(item.dependency.evidence_kind, item.dependency.evidence_id, item.dependency.evidence_digest) for item in candidates]
        if len(keys) != len(set(keys)):
            raise ValueError("duplicate evidence candidate")
        object.__setattr__(self, "candidates", tuple(sorted(
            candidates, key=lambda item: (
                item.dependency.evidence_kind, item.dependency.evidence_id,
                item.dependency.evidence_digest,
            )
        )))

    def as_dict(self):
        return {
            "schema_version": self.schema_version,
            "change_id": self.change_id,
            "changed_revision": self.changed_revision.as_dict(),
            "replacement_revision": self.replacement_revision.as_dict(),
            "recorded_at": self.recorded_at,
            "candidates": [item.as_dict() for item in self.candidates],
        }

    def digest(self):
        return _canonical_digest(self.as_dict())


def assess_evidence_invalidation(
    change_id: str,
    changed_revision: RevisionNodeRef,
    replacement_revision: RevisionNodeRef,
    impact_graph: RevisionImpactGraph,
    dependencies: Iterable[EvidenceDependencyRef],
    recorded_at: str,
) -> EvidenceInvalidationReport:
    """Find evidence bound to the changed revision or declared downstream nodes."""
    if not isinstance(impact_graph, RevisionImpactGraph):
        raise TypeError("impact_graph must be a RevisionImpactGraph")
    if not isinstance(changed_revision, RevisionNodeRef) or not isinstance(replacement_revision, RevisionNodeRef):
        raise TypeError("change endpoints must be RevisionNodeRef values")
    if impact_graph.get_node(changed_revision) != changed_revision:
        raise ValueError("changed_revision must match the exact registered immutable revision")
    paths = {changed_revision.identity: ()}
    for path in impact_graph.impact_closure(changed_revision):
        paths[path.node.identity] = path.edge_ids
    candidates = []
    seen = set()
    for dependency in tuple(dependencies):
        if not isinstance(dependency, EvidenceDependencyRef):
            raise TypeError("dependencies must contain EvidenceDependencyRef values")
        node = dependency.target_revision
        if node.project_id != changed_revision.project_id or node.domain != changed_revision.domain:
            raise ValueError("evidence dependency must belong to the changed project and domain")
        edge_ids = paths.get(node.identity)
        if edge_ids is None:
            continue
        if impact_graph.get_node(node) != node:
            raise ValueError("evidence dependency must match the exact registered immutable revision")
        key = (dependency.evidence_kind, dependency.evidence_id, dependency.evidence_digest)
        if key in seen:
            raise ValueError("duplicate evidence dependency")
        seen.add(key)
        edge_digests = tuple(impact_graph.get_edge(edge_id).digest() for edge_id in edge_ids)
        candidates.append(EvidenceInvalidationCandidate(
            dependency=dependency, impact_edge_ids=edge_ids,
            impact_edge_digests=edge_digests, depth=len(edge_ids),
        ))
    return EvidenceInvalidationReport(
        change_id=change_id, changed_revision=changed_revision,
        replacement_revision=replacement_revision, recorded_at=recorded_at,
        candidates=tuple(candidates),
    )


@dataclass(frozen=True)
class EvidenceInvalidationDecision:
    """Append-only human/host disposition for one exact evidence digest."""

    decision_id: str
    evidence_kind: str
    evidence_id: str
    evidence_digest: str
    change_id: str
    decision: str
    actor_ref: str
    recorded_at: str
    rationale: str
    replacement_evidence_digest: str = ""
    schema_version: str = EVIDENCE_INVALIDATION_SCHEMA_VERSION

    def __post_init__(self):
        if self.schema_version != EVIDENCE_INVALIDATION_SCHEMA_VERSION:
            raise ValueError("unsupported evidence invalidation schema version")
        if self.evidence_kind not in _EVIDENCE_KINDS:
            raise ValueError("unsupported evidence_kind")
        for name in ("decision_id", "evidence_id", "change_id", "actor_ref", "recorded_at"):
            object.__setattr__(self, name, _text(getattr(self, name), name))
        object.__setattr__(self, "evidence_digest", _digest(self.evidence_digest, "evidence_digest"))
        if self.decision not in _DECISIONS:
            raise ValueError("unsupported evidence invalidation decision")
        _timestamp(self.recorded_at, "recorded_at")
        rationale = self.rationale.strip() if isinstance(self.rationale, str) else None
        if rationale is None:
            raise TypeError("rationale must be a string")
        if not rationale:
            raise ValueError("evidence invalidation decisions require a rationale")
        object.__setattr__(self, "rationale", rationale)
        replacement = self.replacement_evidence_digest
        if self.decision == "revalidated":
            replacement = _digest(replacement, "replacement_evidence_digest")
            if replacement == self.evidence_digest:
                raise ValueError("revalidated evidence must have a new digest")
        elif replacement:
            raise ValueError("replacement evidence digest is only valid for revalidated decisions")
        object.__setattr__(self, "replacement_evidence_digest", replacement)

    def as_dict(self):
        return {
            "schema_version": self.schema_version,
            "decision_id": self.decision_id,
            "evidence_kind": self.evidence_kind,
            "evidence_id": self.evidence_id,
            "evidence_digest": self.evidence_digest,
            "change_id": self.change_id,
            "decision": self.decision,
            "actor_ref": self.actor_ref,
            "recorded_at": self.recorded_at,
            "rationale": self.rationale,
            "replacement_evidence_digest": self.replacement_evidence_digest,
        }

    def digest(self):
        return _canonical_digest(self.as_dict())


class EvidenceInvalidationLedger:
    """Append-only in-memory reference ledger; host auth and durable storage remain external."""

    def __init__(self):
        self._decisions = {}

    def record(self, decision):
        if not isinstance(decision, EvidenceInvalidationDecision):
            raise TypeError("decision must be an EvidenceInvalidationDecision")
        if decision.decision_id in self._decisions:
            raise ValueError("decision_id is already recorded")
        key = (decision.evidence_kind, decision.evidence_id, decision.evidence_digest, decision.change_id)
        prior = [
            item for item in self._decisions.values()
            if (item.evidence_kind, item.evidence_id, item.evidence_digest, item.change_id) == key
        ]
        if prior:
            latest = prior[-1]
            if latest.decision != "confirmed_stale" or decision.decision != "revalidated":
                raise ValueError("evidence disposition cannot transition from its current terminal state")
            if _timestamp(decision.recorded_at, "recorded_at") < _timestamp(latest.recorded_at, "recorded_at"):
                raise ValueError("revalidation disposition cannot predate stale confirmation")
        self._decisions[decision.decision_id] = decision
        return decision

    def get(self, decision_id):
        return self._decisions[_text(decision_id, "decision_id")]

    def list_for_evidence(self, evidence_kind, evidence_id, evidence_digest):
        evidence_digest = _digest(evidence_digest, "evidence_digest")
        return tuple(
            item for item in self._decisions.values()
            if item.evidence_kind == evidence_kind and item.evidence_id == evidence_id
            and item.evidence_digest == evidence_digest
        )


__all__ = [
    "EVIDENCE_INVALIDATION_SCHEMA_VERSION", "EvidenceDependencyRef",
    "EvidenceInvalidationCandidate", "EvidenceInvalidationReport",
    "assess_evidence_invalidation", "EvidenceInvalidationDecision",
    "EvidenceInvalidationLedger",
]
