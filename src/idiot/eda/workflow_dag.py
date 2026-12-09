"""Deterministic, revision-bound multi-tool verification workflow DAGs.

This module plans and tracks orchestration only. Trusted hosts remain responsible
for dispatching approved provider operations and collecting execution evidence.
"""
from .contracts import _canonical_digest, _text
from .verification_plans import VerificationPlan


WORKFLOW_DAG_SCHEMA_VERSION = "1.0"
class WorkflowStep:
    """One named verification profile and its prerequisite step identities."""

    __slots__ = ("step_id", "profile_id", "depends_on")

    def __setattr__(self, name, value):
        if hasattr(self, name):
            raise AttributeError("WorkflowStep instances are immutable")
        object.__setattr__(self, name, value)

    def __init__(self, step_id, profile_id, depends_on=()):
        self.step_id = _text(step_id, "step_id")
        self.profile_id = _text(profile_id, "profile_id")
        if isinstance(depends_on, str):
            raise TypeError("depends_on must be a sequence of step IDs")
        try:
            dependencies = tuple(sorted(_text(item, "dependency step_id") for item in depends_on))
        except TypeError as exc:
            raise TypeError("depends_on must be a sequence of step IDs") from exc
        if len(dependencies) != len(set(dependencies)):
            raise ValueError("depends_on must not contain duplicate step IDs")
        if self.step_id in dependencies:
            raise ValueError("a workflow step cannot depend on itself")
        self.depends_on = dependencies

    def as_dict(self):
        return {
            "step_id": self.step_id,
            "profile_id": self.profile_id,
            "depends_on": list(self.depends_on),
        }

    def __eq__(self, other):
        return isinstance(other, WorkflowStep) and self.as_dict() == other.as_dict()

    def __repr__(self):
        return "WorkflowStep({!r}, {!r}, depends_on={!r})".format(
            self.step_id, self.profile_id, self.depends_on
        )


class VerificationWorkflowDAG:
    """Validated DAG bound to one immutable verification plan and revision."""

    def __setattr__(self, name, value):
        if hasattr(self, name):
            raise AttributeError("VerificationWorkflowDAG instances are immutable")
        object.__setattr__(self, name, value)

    def __init__(self, workflow_id, plan, steps, max_concurrency=1,
                 schema_version=WORKFLOW_DAG_SCHEMA_VERSION):
        self.workflow_id = _text(workflow_id, "workflow_id")
        if not isinstance(plan, VerificationPlan):
            raise TypeError("plan must be a VerificationPlan")
        if schema_version != WORKFLOW_DAG_SCHEMA_VERSION:
            raise ValueError("unsupported workflow DAG schema version")
        if isinstance(max_concurrency, bool) or not isinstance(max_concurrency, int) or max_concurrency < 1:
            raise ValueError("max_concurrency must be a positive integer")
        values = tuple(steps)
        if not values or any(not isinstance(item, WorkflowStep) for item in values):
            raise ValueError("steps must contain at least one WorkflowStep")
        ids = [item.step_id for item in values]
        if len(ids) != len(set(ids)):
            raise ValueError("workflow step IDs must be unique")
        by_id = {item.step_id: item for item in values}
        for item in values:
            missing = set(item.depends_on) - set(by_id)
            if missing:
                raise ValueError("unknown dependency step IDs: {}".format(", ".join(sorted(missing))))
        profile_ids = [item.profile_id for item in values]
        known_profiles = {item.profile_id for item in plan.profiles}
        unknown_profiles = set(profile_ids) - known_profiles
        if unknown_profiles:
            raise ValueError("workflow references profiles absent from its plan: {}".format(
                ", ".join(sorted(unknown_profiles))
            ))
        if len(profile_ids) != len(set(profile_ids)):
            raise ValueError("each verification profile may appear only once in a workflow")
        if set(profile_ids) != known_profiles:
            raise ValueError("workflow must include every profile in its verification plan")
        self.plan = plan
        self.steps = values
        self.max_concurrency = max_concurrency
        self.schema_version = schema_version
        self._steps_by_id = by_id
        self._topological_order = self._sort_steps()

    def _sort_steps(self):
        remaining = {key: set(value.depends_on) for key, value in self._steps_by_id.items()}
        ordered = []
        while remaining:
            ready = sorted(key for key, deps in remaining.items() if not deps)
            if not ready:
                raise ValueError("workflow dependencies contain a cycle")
            for key in ready:
                ordered.append(key)
                del remaining[key]
            for deps in remaining.values():
                deps.difference_update(ready)
        return tuple(ordered)

    @property
    def topological_order(self):
        return self._topological_order

    def as_dict(self):
        return {
            "schema_version": self.schema_version,
            "workflow_id": self.workflow_id,
            "domain": self.plan.domain,
            "revision": self.plan.target_revision.as_dict(),
            "plan_digest": self.plan.digest(),
            "max_concurrency": self.max_concurrency,
            "steps": [
                self._steps_by_id[key].as_dict() for key in self._topological_order
            ],
        }

    def digest(self):
        return _canonical_digest(self.as_dict())


class WorkflowExecutionState:
    """In-memory host-facing scheduler state with bounded deterministic dispatch.

    The scheduler never invokes tools. A host dispatches the returned step IDs
    through its already-authorized adapter/job boundary and reports completion.
    """

    def __init__(self, workflow):
        if not isinstance(workflow, VerificationWorkflowDAG):
            raise TypeError("workflow must be a VerificationWorkflowDAG")
        self.workflow = workflow
        self._states = {key: "pending" for key in workflow.topological_order}
        self._failure_reasons = {}

    def state_of(self, step_id):
        step_id = _text(step_id, "step_id")
        if step_id not in self._states:
            raise KeyError(step_id)
        return self._states[step_id]

    def snapshot(self):
        return {
            "workflow_id": self.workflow.workflow_id,
            "workflow_digest": self.workflow.digest(),
            "plan_digest": self.workflow.plan.digest(),
            "states": {key: self._states[key] for key in self.workflow.topological_order},
            "failure_reasons": dict(self._failure_reasons),
            "status": self.status,
        }

    @property
    def status(self):
        values = tuple(self._states.values())
        if all(value == "passed" for value in values):
            return "passed"
        if any(value == "running" for value in values):
            return "running"
        if any(value == "pending" for value in values):
            return "pending"
        if any(value in ("failed", "blocked") for value in values):
            return "failed"
        return "pending"

    def dispatch_ready(self):
        """Mark and return the next deterministic batch within concurrency bound."""
        running = sum(value == "running" for value in self._states.values())
        slots = self.workflow.max_concurrency - running
        if slots <= 0:
            return ()
        dispatched = []
        for step_id in self.workflow.topological_order:
            if slots <= 0:
                break
            if self._states[step_id] != "pending":
                continue
            step = self.workflow._steps_by_id[step_id]
            if all(self._states[dependency] == "passed" for dependency in step.depends_on):
                self._states[step_id] = "running"
                dispatched.append(step_id)
                slots -= 1
        return tuple(dispatched)

    def complete(self, step_id, status, rationale=""):
        """Record a host-reported terminal result and block dependent descendants."""
        step_id = _text(step_id, "step_id")
        if step_id not in self._states:
            raise KeyError(step_id)
        if self._states[step_id] != "running":
            raise ValueError("only running workflow steps can be completed")
        if status not in ("passed", "failed"):
            raise ValueError("completion status must be passed or failed")
        if not isinstance(rationale, str):
            raise TypeError("rationale must be a string")
        if status == "failed" and not rationale.strip():
            raise ValueError("failed workflow steps require a rationale")
        self._states[step_id] = status
        if status == "failed":
            self._failure_reasons[step_id] = rationale.strip()
            self._propagate_blocked()
        return self.snapshot()

    def _propagate_blocked(self):
        changed = True
        while changed:
            changed = False
            for step_id in self.workflow.topological_order:
                if self._states[step_id] != "pending":
                    continue
                step = self.workflow._steps_by_id[step_id]
                failed_dependencies = [
                    dependency for dependency in step.depends_on
                    if self._states[dependency] in ("failed", "blocked")
                ]
                if failed_dependencies:
                    self._states[step_id] = "blocked"
                    self._failure_reasons[step_id] = (
                        "blocked by prerequisite(s): " + ", ".join(failed_dependencies)
                    )
                    changed = True
