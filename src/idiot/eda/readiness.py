"""Revision-specific engineering readiness aggregation.

The report combines caller-supplied immutable UEIF records into a reproducible
snapshot. It reports gaps and declared states; it does not decide domain
acceptance, execute tools, authenticate actors or infer physical sign-off.
"""
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Iterable, Tuple

from .artifacts import ArtifactConversionRecord, NativeArtifactRecord
from .constraints import AssumptionRecord, ConstraintRecord
from .contracts import _canonical_digest, _text
from .requirements import RequirementRef
from .revisions import RevisionImpactGraph, RevisionNodeRef
from .reviews import ReviewDecisionLedger
from .traceability import RequirementTraceLink
from .verification import (
    RequirementVerificationLink, VerificationExecutionRecord,
)


READINESS_REPORT_SCHEMA_VERSION = "1.0"
_SEVERITIES = frozenset(("info", "warning", "blocker"))


@dataclass(frozen=True)
class ReadinessFinding:
    """One explicit gap or evidence condition in a readiness snapshot."""

    code: str
    severity: str
    subject_ref: str
    message: str
    source_refs: Tuple[str, ...] = ()

    def __post_init__(self):
        object.__setattr__(self, "code", _text(self.code, "code"))
        object.__setattr__(self, "subject_ref", _text(self.subject_ref, "subject_ref"))
        object.__setattr__(self, "message", _text(self.message, "message"))
        if self.severity not in _SEVERITIES:
            raise ValueError("unsupported readiness finding severity")
        refs = tuple(_text(item, "source_ref") for item in self.source_refs)
        object.__setattr__(self, "source_refs", refs)

    def as_dict(self):
        return {
            "code": self.code, "severity": self.severity,
            "subject_ref": self.subject_ref, "message": self.message,
            "source_refs": list(self.source_refs),
        }


@dataclass(frozen=True)
class EngineeringReadinessReport:
    """Immutable aggregate for one exact design revision and explicit as-of time."""

    report_id: str
    target_revision: RevisionNodeRef
    as_of: str
    status: str
    counts: dict
    findings: Tuple[ReadinessFinding, ...]
    source_digests: dict
    impact_candidates: Tuple[dict, ...] = ()
    schema_version: str = READINESS_REPORT_SCHEMA_VERSION

    def __post_init__(self):
        object.__setattr__(self, "report_id", _text(self.report_id, "report_id"))
        object.__setattr__(self, "as_of", _text(self.as_of, "as_of"))
        if not isinstance(self.target_revision, RevisionNodeRef):
            raise TypeError("target_revision must be a RevisionNodeRef")
        if self.schema_version != READINESS_REPORT_SCHEMA_VERSION:
            raise ValueError("unsupported readiness report schema version")
        if self.status not in ("incomplete", "blocked", "evidence_complete_pending_domain_acceptance"):
            raise ValueError("unsupported readiness report status")
        object.__setattr__(self, "findings", tuple(self.findings))
        object.__setattr__(self, "impact_candidates", tuple(self.impact_candidates))
        object.__setattr__(self, "counts", dict(self.counts))
        object.__setattr__(self, "source_digests", dict(self.source_digests))

    def as_dict(self):
        return {
            "schema_version": self.schema_version,
            "report_id": self.report_id,
            "target_revision": self.target_revision.as_dict(),
            "as_of": self.as_of,
            "status": self.status,
            "counts": self.counts,
            "findings": [item.as_dict() for item in self.findings],
            "source_digests": self.source_digests,
            "impact_candidates": list(self.impact_candidates),
        }

    def digest(self):
        return _canonical_digest(self.as_dict())


def _revision_matches_design(target, design_ref, project_id):
    return (
        project_id == target.project_id
        and design_ref.domain == target.domain
        and design_ref.design_id == target.object_id
        and design_ref.revision == target.revision
        and (not target.content_digest or not design_ref.content_digest
             or design_ref.content_digest == target.content_digest)
    )


def build_engineering_readiness_report(
    report_id: str,
    target_revision: RevisionNodeRef,
    as_of: str,
    requirements: Iterable[RequirementRef] = None,
    trace_links: Iterable[RequirementTraceLink] = None,
    artifacts: Iterable[NativeArtifactRecord] = None,
    conversions: Iterable[ArtifactConversionRecord] = None,
    constraints: Iterable[ConstraintRecord] = None,
    assumptions: Iterable[AssumptionRecord] = None,
    verification_mappings: Iterable[RequirementVerificationLink] = None,
    verification_executions: Iterable[VerificationExecutionRecord] = None,
    review_ledger: ReviewDecisionLedger = None,
    impact_graph: RevisionImpactGraph = None,
    max_evidence_age_seconds: int = None,
) -> EngineeringReadinessReport:
    """Build a deterministic, evidence-aware report for one exact revision.

    All inputs are explicit snapshots supplied by the host. The function does
    not query external stores or silently treat missing data as success.
    """
    if not isinstance(target_revision, RevisionNodeRef):
        raise TypeError("target_revision must be a RevisionNodeRef")
    if review_ledger is not None and not isinstance(review_ledger, ReviewDecisionLedger):
        raise TypeError("review_ledger must be a ReviewDecisionLedger or None")
    if impact_graph is not None and not isinstance(impact_graph, RevisionImpactGraph):
        raise TypeError("impact_graph must be a RevisionImpactGraph or None")
    report_id = _text(report_id, "report_id")
    as_of = _text(as_of, "as_of")
    try:
        as_of_instant = datetime.fromisoformat(as_of.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("as_of must be an ISO-8601 timestamp") from exc
    if as_of_instant.tzinfo is None or as_of_instant.utcoffset() is None:
        raise ValueError("as_of must include a timezone")
    as_of_instant = as_of_instant.astimezone(timezone.utc)
    if max_evidence_age_seconds is not None:
        if isinstance(max_evidence_age_seconds, bool) or not isinstance(max_evidence_age_seconds, int) or max_evidence_age_seconds < 0:
            raise ValueError("max_evidence_age_seconds must be a non-negative integer or None")
    missing_sections = []
    snapshot_values = {}
    for name, value in (
        ("requirements", requirements), ("trace_links", trace_links),
        ("artifacts", artifacts), ("conversions", conversions),
        ("constraints", constraints), ("assumptions", assumptions),
        ("verification_mappings", verification_mappings),
        ("verification_executions", verification_executions),
    ):
        if value is None:
            if name != "conversions":
                missing_sections.append(name)
            snapshot_values[name] = ()
        else:
            snapshot_values[name] = tuple(value)
    requirements = snapshot_values["requirements"]
    trace_links = snapshot_values["trace_links"]
    artifacts = snapshot_values["artifacts"]
    conversions = snapshot_values["conversions"]
    constraints = snapshot_values["constraints"]
    assumptions = snapshot_values["assumptions"]
    verification_mappings = snapshot_values["verification_mappings"]
    verification_executions = snapshot_values["verification_executions"]
    for item in requirements:
        if not isinstance(item, RequirementRef):
            raise TypeError("requirements must contain RequirementRef values")
        if item.domain != target_revision.domain:
            raise ValueError("requirements must belong to the target revision domain")
    relevant_requirements = tuple(
        item for item in requirements
        if item.design_ref.design_id == target_revision.object_id
        and item.design_ref.revision == target_revision.revision
        and (not target_revision.content_digest or not item.design_ref.content_digest
             or item.design_ref.content_digest == target_revision.content_digest)
    )
    for item in trace_links:
        if not isinstance(item, RequirementTraceLink):
            raise TypeError("trace_links must contain RequirementTraceLink values")
    for item in artifacts:
        if not isinstance(item, NativeArtifactRecord):
            raise TypeError("artifacts must contain NativeArtifactRecord values")
    for item in conversions:
        if not isinstance(item, ArtifactConversionRecord):
            raise TypeError("conversions must contain ArtifactConversionRecord values")
    for item in constraints:
        if not isinstance(item, ConstraintRecord):
            raise TypeError("constraints must contain ConstraintRecord values")
    for item in assumptions:
        if not isinstance(item, AssumptionRecord):
            raise TypeError("assumptions must contain AssumptionRecord values")
    for item in verification_mappings:
        if not isinstance(item, RequirementVerificationLink):
            raise TypeError("verification_mappings must contain RequirementVerificationLink values")
    for item in verification_executions:
        if not isinstance(item, VerificationExecutionRecord):
            raise TypeError("verification_executions must contain VerificationExecutionRecord values")

    findings = []
    def add(code, severity, subject, message, refs=()):
        findings.append(ReadinessFinding(code, severity, subject, message, tuple(refs)))

    target_key = target_revision.digest()
    for section in missing_sections:
        add("snapshot_section_unavailable", "blocker", section,
            "Host did not supply an explicit snapshot for this readiness section.")
    relevant_traces = tuple(
        item for item in trace_links
        if item.requirement_domain == target_revision.domain
        and item.design_object_ref.object_id == target_revision.object_id
        and item.design_object_ref.revision == target_revision.revision
        and (not target_revision.content_digest or not item.design_object_ref.content_digest
             or item.design_object_ref.content_digest == target_revision.content_digest)
    )
    relevant_artifacts = tuple(
        item for item in artifacts
        if _revision_matches_design(target_revision, item.design_ref, item.project_id)
    )
    relevant_constraints = tuple(
        item for item in constraints
        if _revision_matches_design(target_revision, item.design_ref, item.project_id)
    )
    relevant_assumptions = tuple(
        item for item in assumptions
        if _revision_matches_design(target_revision, item.design_ref, item.project_id)
    )
    relevant_mappings = tuple(
        item for item in verification_mappings
        if item.target_revision == target_revision
    )
    relevant_executions = tuple(
        item for item in verification_executions
        if item.target_revision == target_revision
    )

    for req in relevant_requirements:
        links = tuple(
            item for item in relevant_traces
            if item.requirement_ref_id == req.requirement_ref_id
            and item.requirement_digest == req.digest()
        )
        if not links:
            add("requirement_trace_missing", "blocker", req.requirement_ref_id,
                "No trace link binds this exact requirement payload to the target design revision.")
        for link in links:
            if link.coverage_state in ("uncovered", "unknown", "partial", "not_applicable"):
                severity = "blocker" if link.coverage_state == "uncovered" else "warning"
                add("requirement_coverage_" + link.coverage_state, severity,
                    req.requirement_ref_id, "Requirement trace coverage is declared as " + link.coverage_state + ".",
                    (link.trace_link_id,))

        mappings = tuple(
            item for item in relevant_mappings
            if item.requirement_ref_id == req.requirement_ref_id
            and item.requirement_digest == req.digest()
            and item.requirement_domain == req.domain
        )
        if not mappings:
            add("verification_mapping_missing", "blocker", req.requirement_ref_id,
                "No verification check or justified exception is mapped to this exact requirement digest and revision.")
        for mapping in mappings:
            if mapping.mapping_state == "waived":
                add("verification_waived", "warning", req.requirement_ref_id,
                    "Verification is explicitly waived; domain acceptance remains required.", (mapping.mapping_id,))
            elif mapping.mapping_state == "not_applicable":
                add("verification_not_applicable", "info", req.requirement_ref_id,
                    "Verification is declared not applicable with rationale.", (mapping.mapping_id,))
            else:
                runs = tuple(
                    run for run in relevant_executions
                    if run.check_ref == mapping.check_ref
                )
                if not runs:
                    add("verification_not_executed", "blocker", req.requirement_ref_id,
                        "Mapped verification has no execution record for this exact revision.", (mapping.mapping_id,))
                else:
                    def execution_time(run):
                        try:
                            parsed = datetime.fromisoformat(run.recorded_at.replace("Z", "+00:00"))
                        except ValueError as exc:
                            raise ValueError("verification execution recorded_at must be ISO-8601") from exc
                        if parsed.tzinfo is None or parsed.utcoffset() is None:
                            raise ValueError("verification execution recorded_at must include a timezone")
                        return parsed.astimezone(timezone.utc)
                    latest = max(runs, key=execution_time)
                    if latest.status in ("planned", "configured", "executed"):
                        add("verification_incomplete", "blocker", req.requirement_ref_id,
                            "Latest verification state is " + latest.status + ", not passed.", (mapping.mapping_id, latest.execution_id))
                    elif latest.status == "failed":
                        add("verification_failed", "blocker", req.requirement_ref_id,
                            "Latest verification execution is recorded as failed.", (mapping.mapping_id, latest.execution_id))
                    elif latest.status == "blocked":
                        add("verification_blocked", "blocker", req.requirement_ref_id,
                            "Latest verification execution is blocked.", (mapping.mapping_id, latest.execution_id))
                    elif latest.status == "passed":
                        completed = datetime.fromisoformat(latest.completed_at.replace("Z", "+00:00")).astimezone(timezone.utc)
                        if max_evidence_age_seconds is None:
                            add("evidence_freshness_unassessed", "warning", req.requirement_ref_id,
                                "No host freshness threshold was supplied; evidence age is not inferred.",
                                (mapping.mapping_id, latest.execution_id))
                        elif (as_of_instant - completed).total_seconds() < 0:
                            add("verification_evidence_future_dated", "blocker", req.requirement_ref_id,
                                "Latest passing verification completion is later than the report as-of instant.",
                                (mapping.mapping_id, latest.execution_id))
                        elif (as_of_instant - completed).total_seconds() > max_evidence_age_seconds:
                            add("verification_evidence_stale", "blocker", req.requirement_ref_id,
                                "Latest passing verification evidence exceeds the host-supplied freshness threshold.",
                                (mapping.mapping_id, latest.execution_id))

    for record in relevant_constraints:
        if record.status in ("proposed", "active"):
            add("constraint_unresolved", "warning", record.record_id,
                "Constraint remains " + record.status + "; domain-specific disposition is not inferred.",
                (record.record_id,))
    for record in relevant_assumptions:
        if record.status in ("proposed", "rejected"):
            add("assumption_unresolved", "blocker" if record.status == "rejected" else "warning",
                record.record_id, "Assumption is " + record.status + ".", (record.record_id,))

    if not relevant_artifacts:
        add("native_artifact_missing", "warning", target_key,
            "No native artifact record was supplied for this exact project/design revision.")
    for artifact in relevant_artifacts:
        if artifact.origin_kind == "converted":
            conversion = next((
                item for item in conversions
                if item.conversion_id == artifact.conversion_id
                and item.output_artifact_id == artifact.artifact_ref.artifact_id
            ), None)
            if conversion is None:
                add("conversion_record_missing", "blocker", artifact.artifact_ref.artifact_id,
                    "Converted artifact has no matching conversion record in this snapshot.",
                    (artifact.conversion_id,))
            elif conversion.review_status == "pending":
                add("conversion_review_pending", "blocker", artifact.artifact_ref.artifact_id,
                    "Converted artifact has not passed its required review gate.",
                    (conversion.conversion_id,))
            elif conversion.review_status == "rejected":
                add("conversion_review_rejected", "blocker", artifact.artifact_ref.artifact_id,
                    "Converted artifact conversion was rejected.",
                    (conversion.conversion_id,))
            else:
                add("converted_artifact_approved", "info", artifact.artifact_ref.artifact_id,
                    "Converted artifact has an approved conversion record.",
                    (conversion.conversion_id,))

    review_states = []
    review_digests = []
    if review_ledger is None:
        add("review_evidence_unavailable", "blocker", target_key,
            "No review decision ledger snapshot was supplied.")
    else:
        decisions = []
        for decision in review_ledger.list_for_revision(target_revision):
            decision_id = decision.decision_id
            state = review_ledger.status_at(decision_id, as_of)
            review_states.append(state)
            review_digests.append(decision.digest())
            review_digests.extend(event.digest() for event in review_ledger.get_events(decision_id))
            decisions.append((decision_id, state))
        if not decisions:
            add("review_missing", "blocker", target_key,
                "No human review decision is recorded for this exact revision.")
        elif not any(state == "approved" for _, state in decisions):
            add("review_not_approved", "blocker", target_key,
                "No review decision is currently approved for this exact revision.",
                tuple(item[0] for item in decisions))
        for decision_id, state in decisions:
            if state in ("rejected", "changes_requested", "revoked", "expired"):
                add("review_" + state, "blocker", decision_id,
                    "Review decision is currently " + state + ".", (decision_id,))

    impact_candidates = ()
    if impact_graph is not None:
        impact_candidates = tuple(
            item.as_dict() for item in impact_graph.impact_closure(target_revision)
        )
        for candidate in impact_candidates:
            add("declared_impact_candidate", "warning",
                candidate["node"]["object_id"],
                "Revision graph declares a downstream impact candidate; domain review must confirm effect.",
                tuple(candidate["edge_ids"]))

    findings.sort(key=lambda item: (
        item.code, item.severity, item.subject_ref, item.source_refs,
    ))
    counts = {
        "requirements": len(relevant_requirements),
        "trace_links": len(relevant_traces),
        "native_artifacts": len(relevant_artifacts),
        "constraints": len(relevant_constraints),
        "assumptions": len(relevant_assumptions),
        "verification_mappings": len(relevant_mappings),
        "verification_executions": len(relevant_executions),
        "review_decisions": len(review_states),
        "findings": len(findings),
        "blockers": sum(item.severity == "blocker" for item in findings),
        "warnings": sum(item.severity == "warning" for item in findings),
    }
    blockers = counts["blockers"]
    if blockers:
        status = "blocked"
    elif counts["warnings"]:
        status = "incomplete"
    else:
        status = "evidence_complete_pending_domain_acceptance"

    source_digests = {
        "requirements": sorted(item.digest() for item in relevant_requirements),
        "trace_links": sorted(item.digest() for item in relevant_traces),
        "artifacts": sorted(item.digest() for item in relevant_artifacts),
        "conversions": sorted(item.digest() for item in conversions if any(a.conversion_id == item.conversion_id for a in relevant_artifacts)),
        "constraints": sorted(item.digest() for item in relevant_constraints),
        "assumptions": sorted(item.digest() for item in relevant_assumptions),
        "verification_mappings": sorted(item.digest() for item in relevant_mappings),
        "verification_executions": sorted(item.digest() for item in relevant_executions),
        "review_decisions_and_events": sorted(review_digests),
    }
    return EngineeringReadinessReport(
        report_id=report_id, target_revision=target_revision, as_of=as_of,
        status=status, counts=counts, findings=tuple(findings),
        source_digests=source_digests, impact_candidates=impact_candidates,
    )


__all__ = [
    "READINESS_REPORT_SCHEMA_VERSION", "ReadinessFinding",
    "EngineeringReadinessReport", "build_engineering_readiness_report",
]
