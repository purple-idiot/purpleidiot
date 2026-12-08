"""Bounded, revision-aware AI design/verify/correct orchestration for UEIF.

This coordinator is deliberately deterministic: an AI host supplies typed EDA
requests and structured assessments, while this module enforces revision lineage,
approval, provider dispatch, evidence binding and iteration budgets. It never
invokes an EDA provider directly and never edits domain-native design data.
"""
import hashlib
import json
import re
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from typing import Protocol, Tuple

from .engineering import EngineeringActionRegistry
from ..eda.contracts import EDARequest, EDAResult
from ..eda.jobs import EDAJob, EDAService


_LOOP_STATES = frozenset((
    "pending_approval", "approved", "running", "awaiting_assessment",
    "awaiting_correction", "completed", "rejected", "stopped",
))
_STEP_STATES = frozenset((
    "pending_approval", "approved", "submitted", "awaiting_assessment",
    "assessed", "rejected", "stopped",
))
_OUTCOMES = frozenset(("pass", "needs_correction", "blocked", "inconclusive"))
_SEVERITIES = frozenset(("info", "warning", "error", "blocker"))
_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
_SENSITIVE = re.compile(
    r"(?i)\\b(?:api[_-]?key|access[_-]?token|refresh[_-]?token|password|secret|authorization)\\b"
)


def _text(value, label, maximum=512):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("{} must be a non-empty string".format(label))
    value = value.strip()
    if len(value) > maximum:
        raise ValueError("{} exceeds {} characters".format(label, maximum))
    if _SENSITIVE.search(value) or re.search(r"(?i)\\bbearer\\s+\\S+", value):
        raise ValueError("{} must not contain credential-like content".format(label))
    return value


def _timestamp():
    return datetime.now(timezone.utc).isoformat()


def _canonical_digest(value):
    rendered = json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
        allow_nan=False,
    )
    return hashlib.sha256(rendered.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class EngineeringLoopPolicy:
    """Trusted host limits for one bounded design/verify/correct run."""

    max_iterations: int = 3
    max_jobs: int = 3
    max_findings_per_assessment: int = 100
    require_immutable_revision_digest: bool = True

    def __post_init__(self):
        for name, maximum in (
            ("max_iterations", 8),
            ("max_jobs", 16),
            ("max_findings_per_assessment", 500),
        ):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= maximum:
                raise ValueError("{} must be between 1 and {}".format(name, maximum))
        if self.require_immutable_revision_digest is not True:
            raise ValueError("immutable revision digest enforcement cannot be disabled")

    def as_dict(self):
        return {
            "max_iterations": self.max_iterations,
            "max_jobs": self.max_jobs,
            "max_findings_per_assessment": self.max_findings_per_assessment,
            "require_immutable_revision_digest": self.require_immutable_revision_digest,
        }

    def digest(self):
        return _canonical_digest(self.as_dict())


@dataclass(frozen=True)
class EngineeringFinding:
    """A bounded normalized finding that retains links to provider evidence."""

    finding_id: str
    code: str
    severity: str
    message: str
    evidence_artifact_ids: Tuple[str, ...] = ()

    def __post_init__(self):
        for name in ("finding_id", "code", "message"):
            object.__setattr__(self, name, _text(getattr(self, name), name))
        if not _ID.fullmatch(self.finding_id):
            raise ValueError("finding_id contains unsupported characters")
        if not _ID.fullmatch(self.code):
            raise ValueError("finding code contains unsupported characters")
        if self.severity not in _SEVERITIES:
            raise ValueError("unsupported finding severity")
        evidence = tuple(_text(item, "evidence artifact ID", 160) for item in self.evidence_artifact_ids)
        if len(evidence) != len(set(evidence)):
            raise ValueError("evidence artifact IDs must be unique")
        object.__setattr__(self, "evidence_artifact_ids", evidence)

    def as_dict(self):
        return {
            "finding_id": self.finding_id,
            "code": self.code,
            "severity": self.severity,
            "message": self.message,
            "evidence_artifact_ids": list(self.evidence_artifact_ids),
        }


@dataclass(frozen=True)
class EngineeringAssessment:
    """AI/host assessment tied to the exact request and provider result digests."""

    assessment_id: str
    request_digest: str
    result_digest: str
    outcome: str
    summary: str
    findings: Tuple[EngineeringFinding, ...] = ()

    def __post_init__(self):
        for name in ("assessment_id", "summary"):
            object.__setattr__(self, name, _text(getattr(self, name), name))
        if not _ID.fullmatch(self.assessment_id):
            raise ValueError("assessment_id contains unsupported characters")
        for name in ("request_digest", "result_digest"):
            value = getattr(self, name)
            if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value):
                raise ValueError("{} must be a lowercase SHA-256 digest".format(name))
        if self.outcome not in _OUTCOMES:
            raise ValueError("unsupported assessment outcome")
        findings = tuple(self.findings)
        if any(not isinstance(item, EngineeringFinding) for item in findings):
            raise TypeError("findings must contain EngineeringFinding values")
        ids = [item.finding_id for item in findings]
        if len(ids) != len(set(ids)):
            raise ValueError("finding IDs must be unique")
        if self.outcome == "pass" and any(
            item.severity in ("error", "blocker") for item in findings
        ):
            raise ValueError("pass assessment cannot contain error or blocker findings")
        if self.outcome == "needs_correction" and not any(
            item.severity in ("error", "blocker") for item in findings
        ):
            raise ValueError("needs_correction requires at least one error or blocker finding")
        if self.outcome == "blocked" and not any(
            item.severity == "blocker" for item in findings
        ):
            raise ValueError("blocked assessment requires a blocker finding")
        object.__setattr__(self, "findings", findings)

    def as_dict(self):
        return {
            "assessment_id": self.assessment_id,
            "request_digest": self.request_digest,
            "result_digest": self.result_digest,
            "outcome": self.outcome,
            "summary": self.summary,
            "findings": [item.as_dict() for item in self.findings],
        }

    def digest(self):
        return _canonical_digest(self.as_dict())


@dataclass(frozen=True)
class EngineeringLoopStep:
    """One immutable-revision iteration and its proposal/job/evidence lineage."""

    iteration: int
    proposal_id: str
    adapter_id: str
    request: EDARequest
    request_digest: str
    action_policy_digest: str = ""
    job_id: str = ""
    state: str = "pending_approval"
    approved_by: str = ""
    result_digest: str = ""
    assessment_digest: str = ""
    assessment_outcome: str = ""
    assessment: EngineeringAssessment = None

    def __post_init__(self):
        if isinstance(self.iteration, bool) or not isinstance(self.iteration, int) or self.iteration < 1:
            raise ValueError("iteration must be a positive integer")
        for name in ("proposal_id", "adapter_id"):
            object.__setattr__(self, name, _text(getattr(self, name), name))
        if not _ID.fullmatch(self.proposal_id):
            raise ValueError("proposal_id contains unsupported characters")
        if not isinstance(self.request, EDARequest):
            raise TypeError("request must be an EDARequest")
        if self.request.digest() != self.request_digest:
            raise ValueError("step request digest does not match request")
        if self.state not in _STEP_STATES:
            raise ValueError("unsupported step state")
        for name in ("job_id", "approved_by"):
            value = getattr(self, name)
            if value:
                object.__setattr__(self, name, _text(value, name))
        if self.action_policy_digest and not re.fullmatch(r"[0-9a-f]{64}", self.action_policy_digest):
            raise ValueError("action_policy_digest must be a lowercase SHA-256 digest")
        for name in ("result_digest", "assessment_digest"):
            value = getattr(self, name)
            if value and not re.fullmatch(r"[0-9a-f]{64}", value):
                raise ValueError("{} must be a lowercase SHA-256 digest".format(name))
        if self.assessment_outcome and self.assessment_outcome not in _OUTCOMES:
            raise ValueError("unsupported assessment outcome")
        if self.state == "assessed" and self.assessment is None:
            raise ValueError("assessed steps must retain their structured assessment")
        if self.assessment is not None:
            if self.state != "assessed":
                raise ValueError("only assessed steps may retain an assessment")
            if not isinstance(self.assessment, EngineeringAssessment):
                raise TypeError("assessment must be an EngineeringAssessment or None")
            if (
                self.assessment.request_digest != self.request_digest
                or self.assessment.result_digest != self.result_digest
                or self.assessment.digest() != self.assessment_digest
                or self.assessment.outcome != self.assessment_outcome
            ):
                raise ValueError("stored assessment does not match step digests and outcome")

    def as_dict(self):
        return {
            "iteration": self.iteration,
            "proposal_id": self.proposal_id,
            "adapter_id": self.adapter_id,
            "request_digest": self.request_digest,
            "action_policy_digest": self.action_policy_digest,
            "request": self.request.as_dict(),
            "design_ref": self.request.design_ref.as_dict(),
            "job_id": self.job_id,
            "state": self.state,
            "approved_by": self.approved_by,
            "result_digest": self.result_digest,
            "assessment_digest": self.assessment_digest,
            "assessment_outcome": self.assessment_outcome,
            "assessment": self.assessment.as_dict() if self.assessment else None,
        }


@dataclass(frozen=True)
class EngineeringLoopRun:
    """Append-only iteration history for one bounded engineering loop."""

    run_id: str
    project_id: str
    domain: str
    policy_digest: str
    state: str
    created_at: str
    updated_at: str
    steps: Tuple[EngineeringLoopStep, ...]
    stop_reason: str = ""

    def __post_init__(self):
        for name in ("run_id", "project_id", "domain", "created_at", "updated_at"):
            object.__setattr__(self, name, _text(getattr(self, name), name))
        if not _ID.fullmatch(self.run_id):
            raise ValueError("run_id contains unsupported characters")
        if not re.fullmatch(r"[0-9a-f]{64}", self.policy_digest):
            raise ValueError("policy_digest must be a lowercase SHA-256 digest")
        if self.state not in _LOOP_STATES:
            raise ValueError("unsupported loop state")
        steps = tuple(self.steps)
        if not steps or any(not isinstance(item, EngineeringLoopStep) for item in steps):
            raise ValueError("a loop run must contain at least one valid step")
        if [item.iteration for item in steps] != list(range(1, len(steps) + 1)):
            raise ValueError("loop iterations must be contiguous and start at one")
        if len({item.proposal_id for item in steps}) != len(steps):
            raise ValueError("proposal IDs must be unique within a loop")
        if len({item.request_digest for item in steps}) != len(steps):
            raise ValueError("each iteration must use a distinct request digest")
        if steps[0].request.project_id != self.project_id:
            raise ValueError("run project_id must identify the first immutable project snapshot")
        if any(item.request.design_ref.domain != self.domain for item in steps):
            raise ValueError("all steps must remain in the same domain")
        design_ids = {item.request.design_ref.design_id for item in steps}
        if len(design_ids) != 1:
            raise ValueError("all steps must remain on the same domain-owned design identity")
        object.__setattr__(self, "steps", steps)
        if self.stop_reason:
            object.__setattr__(self, "stop_reason", _text(self.stop_reason, "stop_reason"))

    @property
    def current_step(self):
        return self.steps[-1]

    def as_dict(self):
        return {
            "run_id": self.run_id,
            "project_id": self.project_id,
            "domain": self.domain,
            "policy_digest": self.policy_digest,
            "state": self.state,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "steps": [item.as_dict() for item in self.steps],
            "stop_reason": self.stop_reason,
        }


class EngineeringLoopStore(Protocol):
    def create(self, run):
        ...

    def get(self, run_id):
        ...

    def update(self, run):
        ...


class MemoryEngineeringLoopStore:
    """Ephemeral reference store; production hosts must supply durable storage."""

    def __init__(self):
        self._runs = {}

    def create(self, run):
        if not isinstance(run, EngineeringLoopRun):
            raise TypeError("run must be an EngineeringLoopRun")
        if run.run_id in self._runs:
            raise ValueError("run_id is already stored")
        self._runs[run.run_id] = run
        return run

    def get(self, run_id):
        return self._runs[_text(run_id, "run_id")]

    def update(self, run):
        if not isinstance(run, EngineeringLoopRun):
            raise TypeError("run must be an EngineeringLoopRun")
        existing = self.get(run.run_id)
        if (
            existing.project_id != run.project_id
            or existing.domain != run.domain
            or existing.policy_digest != run.policy_digest
            or existing.created_at != run.created_at
        ):
            raise ValueError("loop identity fields cannot be changed")
        if len(run.steps) < len(existing.steps):
            raise ValueError("loop step history cannot be removed")
        for index, previous in enumerate(existing.steps):
            current = run.steps[index]
            if (
                previous.iteration != current.iteration
                or previous.proposal_id != current.proposal_id
                or previous.adapter_id != current.adapter_id
                or previous.request_digest != current.request_digest
                or previous.action_policy_digest != current.action_policy_digest
                or previous.request.digest() != current.request.digest()
            ):
                raise ValueError("loop step identity and request cannot be changed")
        self._runs[run.run_id] = run
        return run


class EngineeringLoopCoordinator:
    """Enforce bounded iterative design/verify/correct using trusted UEIF services.

    The AI host supplies EDARequest corrections and EngineeringAssessment records.
    Human approval is mandatory for every iteration. The coordinator never writes
    design files, chooses tools, parses arbitrary provider output or signs off a design.
    """

    def __init__(self, action_registry, eda_service, store, policy=None, clock=None):
        if not isinstance(action_registry, EngineeringActionRegistry):
            raise TypeError("action_registry must be an EngineeringActionRegistry")
        if not isinstance(eda_service, EDAService):
            raise TypeError("eda_service must be an EDAService")
        if eda_service.registry is not action_registry.adapter_registry:
            raise ValueError("EDAService must use the action registry's exact adapter registry")
        for name in ("create", "get", "update"):
            if not callable(getattr(store, name, None)):
                raise TypeError("store must implement create, get and update")
        self.action_registry = action_registry
        self.eda_service = eda_service
        self.store = store
        self.policy = policy or EngineeringLoopPolicy()
        if not isinstance(self.policy, EngineeringLoopPolicy):
            raise TypeError("policy must be an EngineeringLoopPolicy")
        self.clock = clock or _timestamp
        if not callable(self.clock):
            raise TypeError("clock must be callable")

    def _now(self):
        return _text(self.clock(), "clock timestamp")

    def _revision_check(self, request):
        if not isinstance(request, EDARequest):
            raise TypeError("request must be an EDARequest")
        if self.policy.require_immutable_revision_digest and not request.design_ref.content_digest:
            raise ValueError("design revision must include an immutable content digest")

    def _new_step(self, run_id, iteration, request, adapter_id):
        self._revision_check(request)
        suffix = "i{}".format(iteration)
        proposal_id = "{}-{}".format(run_id, suffix)
        job_id = "{}-j{}".format(run_id, iteration)
        policy = next((item for item in self.action_registry.list_policies()
                       if item.adapter_id == adapter_id and item.operation == request.operation), None)
        if policy is None or not policy.approval_required:
            raise ValueError("every loop iteration requires a registered human approval policy")
        proposal = self.action_registry.propose(request, adapter_id, proposal_id)
        if proposal.state != "pending_approval":
            raise ValueError("every loop iteration requires a human approval policy")
        return EngineeringLoopStep(
            iteration, proposal_id, adapter_id, request, request.digest(),
            action_policy_digest=policy.digest(),
        ), job_id

    def start(self, run_id, request, adapter_id):
        """Create the first proposal; no provider job is submitted."""
        run_id = _text(run_id, "run_id")
        if not _ID.fullmatch(run_id):
            raise ValueError("run_id contains unsupported characters")
        self._revision_check(request)
        step, _ = self._new_step(run_id, 1, request, adapter_id)
        now = self._now()
        run = EngineeringLoopRun(
            run_id, request.project_id, request.design_ref.domain,
            self.policy.digest(), "pending_approval", now, now, (step,),
        )
        return self.store.create(run)

    def get(self, run_id):
        run = self.store.get(run_id)
        if run.policy_digest != self.policy.digest():
            raise ValueError("loop policy changed after run creation")
        for step in run.steps:
            if step.request.digest() != step.request_digest:
                raise ValueError("loop request changed after proposal creation")
        return run

    def _ensure_action_proposal(self, step):
        try:
            proposal = self.action_registry.get(step.proposal_id)
        except KeyError:
            proposal = self.action_registry.propose(
                step.request, step.adapter_id, step.proposal_id,
            )
        policy = next((
            item for item in self.action_registry.list_policies()
            if item.adapter_id == step.adapter_id
            and item.operation == step.request.operation
        ), None)
        if policy is None or policy.digest() != step.action_policy_digest:
            raise ValueError("trusted engineering action policy changed since this loop was created")
        if (
            proposal.request_digest != step.request_digest
            or proposal.policy_digest != step.action_policy_digest
        ):
            raise ValueError("restored action proposal does not match the durable request and policy")
        if step.approved_by and proposal.state == "pending_approval":
            proposal = self.action_registry.approve(step.proposal_id, step.approved_by)
        return proposal

    def approve(self, run_id, approved_by):
        run = self.get(run_id)
        if run.state != "pending_approval" or run.current_step.state != "pending_approval":
            raise ValueError("loop is not awaiting approval")
        self._ensure_action_proposal(run.current_step)
        approved = self.action_registry.approve(run.current_step.proposal_id, approved_by)
        step = replace(run.current_step, state="approved", approved_by=approved.approved_by)
        return self._save(run, steps=run.steps[:-1] + (step,), state="approved")

    def reject(self, run_id, rejected_by):
        run = self.get(run_id)
        if run.state != "pending_approval" or run.current_step.state != "pending_approval":
            raise ValueError("loop is not awaiting approval")
        self._ensure_action_proposal(run.current_step)
        self.action_registry.reject(run.current_step.proposal_id, rejected_by)
        step = replace(run.current_step, state="rejected")
        return self._save(
            run, steps=run.steps[:-1] + (step,), state="rejected",
            stop_reason="Human reviewer rejected the proposed iteration.",
        )

    def execute(self, run_id):
        run = self.get(run_id)
        if run.state != "approved" or run.current_step.state != "approved":
            raise ValueError("loop iteration must be approved before execution")
        if len(run.steps) > self.policy.max_jobs:
            return self._stop(run, "Execution job budget exhausted.")
        step = run.current_step
        job_id = "{}-j{}".format(run.run_id, step.iteration)
        self._ensure_action_proposal(step)
        try:
            job = self.action_registry.execute(
                step.proposal_id, job_id, self.eda_service,
            )
        except Exception:
            stopped_step = replace(step, state="stopped")
            return self._save(
                run, steps=run.steps[:-1] + (stopped_step,), state="stopped",
                stop_reason="UEIF dispatch failed; inspect trusted host diagnostics.",
            )
        next_state = "stopped" if job.state in ("failed", "cancelled", "unknown") else "running"
        updated_step = replace(
            step, state="stopped" if next_state == "stopped" else "submitted",
            job_id=job.job_id,
        )
        return self._save(
            run, steps=run.steps[:-1] + (updated_step,), state=next_state,
            stop_reason="Provider job ended in {}.".format(job.state) if next_state == "stopped" else "",
        )

    def refresh(self, run_id):
        run = self.get(run_id)
        if run.state != "running" or run.current_step.state != "submitted":
            raise ValueError("loop has no active submitted job")
        job = self.eda_service.refresh(run.current_step.job_id)
        if job.state in ("queued", "running", "cancel_requested"):
            return run
        if job.state != "succeeded":
            step = replace(run.current_step, state="stopped")
            return self._save(
                run, steps=run.steps[:-1] + (step,), state="stopped",
                stop_reason="Provider job ended in {}.".format(job.state),
            )
        step = replace(run.current_step, state="awaiting_assessment")
        return self._save(run, steps=run.steps[:-1] + (step,), state="awaiting_assessment")

    def assess(self, run_id, result, assessment):
        """Attach a host/AI assessment only to the exact successful provider result."""
        run = self.get(run_id)
        step = run.current_step
        if run.state != "awaiting_assessment" or step.state != "awaiting_assessment":
            raise ValueError("loop is not awaiting an assessment")
        if not isinstance(result, EDAResult):
            raise TypeError("result must be an EDAResult")
        if not isinstance(assessment, EngineeringAssessment):
            raise TypeError("assessment must be an EngineeringAssessment")
        job = self.eda_service.get_job(step.job_id)
        if (
            job.state != "succeeded"
            or job.request_id != step.request.request_id
            or job.adapter_id != step.adapter_id
            or result.status != "succeeded"
            or result.adapter_id != step.adapter_id
            or result.request_digest != step.request_digest
            or job.request_digest != step.request_digest
        ):
            raise ValueError("assessment result is not bound to the successful current request")
        if assessment.request_digest != step.request_digest:
            raise ValueError("assessment request digest does not match current revision")
        if assessment.result_digest != result.digest():
            raise ValueError("assessment result digest does not match provider result")
        available_evidence = {
            item.artifact_id for item in step.request.input_artifacts + result.output_artifacts
        }
        for finding in assessment.findings:
            if not set(finding.evidence_artifact_ids).issubset(available_evidence):
                raise ValueError("finding references evidence outside this request/result")
        if len(assessment.findings) > self.policy.max_findings_per_assessment:
            raise ValueError("assessment exceeds the finding budget")
        updated_step = replace(
            step, state="assessed", result_digest=result.digest(),
            assessment_digest=assessment.digest(),
            assessment_outcome=assessment.outcome,
            assessment=assessment,
        )
        if assessment.outcome == "pass":
            return self._save(
                run, steps=run.steps[:-1] + (updated_step,), state="completed",
            )
        if assessment.outcome in ("blocked", "inconclusive"):
            return self._save(
                run, steps=run.steps[:-1] + (updated_step,), state="stopped",
                stop_reason="Assessment outcome: {}.".format(assessment.outcome),
            )
        if len(run.steps) >= self.policy.max_iterations or len(run.steps) >= self.policy.max_jobs:
            return self._save(
                run, steps=run.steps[:-1] + (updated_step,), state="stopped",
                stop_reason="Iteration or execution budget exhausted with unresolved findings.",
            )
        return self._save(
            run, steps=run.steps[:-1] + (updated_step,), state="awaiting_correction",
        )

    def build_review_package(self, run_id, results_by_iteration):
        """Build a digest-bound review package from supplied terminal EDA results.

        The host supplies results from its trusted result store. Artifact references
        are included with their expected digests; this method does not read artifact
        bytes and therefore does not claim byte-level integrity verification.
        """
        run = self.get(run_id)
        if not isinstance(results_by_iteration, dict):
            raise TypeError("results_by_iteration must be a mapping of iteration to EDAResult")
        valid_iterations = {step.iteration for step in run.steps}
        if any(
            isinstance(key, bool) or not isinstance(key, int) or key not in valid_iterations
            for key in results_by_iteration
        ):
            raise ValueError("review package contains an unknown iteration")
        packaged_steps = []
        for step in run.steps:
            result = results_by_iteration.get(step.iteration)
            if step.result_digest:
                if not isinstance(result, EDAResult):
                    raise ValueError("review package is missing a result for an assessed iteration")
                if (
                    result.digest() != step.result_digest
                    or result.request_digest != step.request_digest
                    or result.adapter_id != step.adapter_id
                ):
                    raise ValueError("review package result does not match the recorded iteration")
            elif result is not None:
                raise ValueError("unassessed iteration cannot include an accepted result")
            artifacts = [item.as_dict() for item in step.request.input_artifacts]
            if result is not None:
                artifacts.extend(item.as_dict() for item in result.output_artifacts)
            packaged_steps.append({
                "iteration": step.iteration,
                "proposal_id": step.proposal_id,
                "job_id": step.job_id,
                "adapter_id": step.adapter_id,
                "revision": step.request.design_ref.as_dict(),
                "request_digest": step.request_digest,
                "result_digest": step.result_digest,
                "assessment_digest": step.assessment_digest,
                "assessment": step.assessment.as_dict() if step.assessment else None,
                "artifacts": artifacts,
                "evidence_scope": "exact revision and request digest",
                "artifact_integrity": "digest references recorded; byte verification is not asserted here",
            })
        payload = {
            "schema_version": "1.0",
            "run_id": run.run_id,
            "project_id": run.project_id,
            "domain": run.domain,
            "state": run.state,
            "policy_digest": run.policy_digest,
            "stop_reason": run.stop_reason,
            "iteration_budget": {
                "used": len(run.steps),
                "maximum": self.policy.max_iterations,
            },
            "job_budget": {
                "used": sum(1 for step in run.steps if step.job_id),
                "maximum": self.policy.max_jobs,
            },
            "steps": packaged_steps,
            "limitations": [
                "Provider results and AI assessments are not physical sign-off, certification, foundry approval or release authorization.",
                "Artifact references include expected digests; byte-level verification must be read from the host provenance record.",
                "The package contains structured assessments supplied by the AI/host layer; it does not independently validate engineering correctness.",
            ],
        }
        return {
            "package": payload,
            "package_digest": _canonical_digest(payload),
        }

    def propose_correction(self, run_id, next_request, adapter_id):
        """Register a new immutable revision as a fresh, approval-gated proposal."""
        run = self.get(run_id)
        if run.state != "awaiting_correction" or run.current_step.assessment_outcome != "needs_correction":
            raise ValueError("loop is not awaiting a correction proposal")
        self._revision_check(next_request)
        previous = run.current_step.request.design_ref
        current = next_request.design_ref
        if current.domain != run.domain:
            raise ValueError("correction must remain within the same domain")
        if current.design_id != previous.design_id:
            raise ValueError("correction must preserve the domain-owned design identity")
        if current.revision == previous.revision or current.content_digest == previous.content_digest:
            raise ValueError("correction must create a new revision with a new content digest")
        if any(
            item.request.design_ref.revision == current.revision
            or item.request.design_ref.content_digest == current.content_digest
            for item in run.steps
        ):
            raise ValueError("correction revision already appears in this loop")
        if len(run.steps) >= self.policy.max_iterations or len(run.steps) >= self.policy.max_jobs:
            return self._stop(run, "Iteration or execution budget exhausted.")
        step, _ = self._new_step(run.run_id, len(run.steps) + 1, next_request, adapter_id)
        return self._save(
            run, steps=run.steps + (step,), state="pending_approval",
            stop_reason="",
        )

    def _stop(self, run, reason):
        step = run.current_step
        if step.assessment is None:
            step = replace(step, state="stopped")
        return self._save(
            run, steps=run.steps[:-1] + (step,), state="stopped",
            stop_reason=reason,
        )

    def _save(self, run, steps=None, state=None, stop_reason=None):
        return self.store.update(replace(
            run,
            steps=run.steps if steps is None else tuple(steps),
            state=run.state if state is None else state,
            updated_at=self._now(),
            stop_reason=run.stop_reason if stop_reason is None else stop_reason,
        ))


__all__ = [
    "EngineeringLoopPolicy",
    "EngineeringFinding",
    "EngineeringAssessment",
    "EngineeringLoopStep",
    "EngineeringLoopRun",
    "EngineeringLoopStore",
    "MemoryEngineeringLoopStore",
    "EngineeringLoopCoordinator",
]
