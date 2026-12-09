"""Provider-neutral domain contracts for the local Agent Workstation.

These records describe workers and work; they never start processes, construct
model clients, or grant operating-system permissions.
"""
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
import json
import re
from types import MappingProxyType
from typing import Mapping, Optional, Tuple

_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,79}$")


def _id(value, name):
    if not isinstance(value, str) or not _ID.fullmatch(value):
        raise ValueError("{} must be a valid non-empty identifier".format(name))
    return value


def _text(value, name, limit):
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise ValueError("{} must be non-empty and at most {} characters".format(name, limit))
    return value


def _timestamp(value):
    if value is None:
        return datetime.now(timezone.utc).isoformat()
    if not isinstance(value, str):
        raise ValueError("timestamp must be ISO-8601 text")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("timestamp must be valid ISO-8601") from exc
    if parsed.tzinfo is None:
        raise ValueError("timestamp must include a timezone")
    return parsed.astimezone(timezone.utc).isoformat()


def _json_mapping(value, name):
    if not isinstance(value, Mapping):
        raise TypeError("{} must be a mapping".format(name))
    try:
        encoded = json.dumps(dict(value), ensure_ascii=False, allow_nan=False)
        if len(encoded.encode("utf-8")) > 65536:
            raise ValueError("{} exceeds the 64 KiB payload limit".format(name))
        clone = json.loads(encoded)
    except (TypeError, ValueError) as exc:
        raise ValueError("{} must contain finite JSON data within 64 KiB".format(name)) from exc
    return MappingProxyType(clone)


class WorkerStatus(str, Enum):
    OFFLINE = "offline"
    IDLE = "idle"
    BUSY = "busy"
    DEGRADED = "degraded"
    DISABLED = "disabled"


class TaskStatus(str, Enum):
    QUEUED = "queued"
    ASSIGNED = "assigned"
    RUNNING = "running"
    AWAITING_APPROVAL = "awaiting_approval"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"


TASK_TRANSITIONS = MappingProxyType({
    TaskStatus.QUEUED: frozenset((TaskStatus.ASSIGNED, TaskStatus.CANCELLED)),
    TaskStatus.ASSIGNED: frozenset((TaskStatus.RUNNING, TaskStatus.QUEUED, TaskStatus.CANCELLED)),
    TaskStatus.RUNNING: frozenset((TaskStatus.AWAITING_APPROVAL, TaskStatus.SUCCEEDED,
                                   TaskStatus.FAILED, TaskStatus.CANCELLED)),
    TaskStatus.AWAITING_APPROVAL: frozenset((TaskStatus.RUNNING, TaskStatus.SUCCEEDED,
                                             TaskStatus.FAILED, TaskStatus.CANCELLED)),
    TaskStatus.SUCCEEDED: frozenset(),
    TaskStatus.FAILED: frozenset(),
    TaskStatus.CANCELLED: frozenset(),
})


@dataclass(frozen=True)
class WorkerRole:
    role_id: str
    display_name: str
    responsibility: str
    default_capabilities: Tuple[str, ...] = ()

    def __post_init__(self):
        _id(self.role_id, "role_id")
        _text(self.display_name, "display_name", 100)
        _text(self.responsibility, "responsibility", 1000)
        values = tuple(_id(v, "capability") for v in self.default_capabilities)
        if len(values) != len(set(values)):
            raise ValueError("capabilities must be unique")
        object.__setattr__(self, "default_capabilities", values)


DEFAULT_WORKER_ROLES = (
    WorkerRole("quantum_device_physics", "Quantum Device Physics",
               "Develop quantum-device physics, device models, materials and device-level behaviour.",
               ("read_repository", "write_worktree", "run_device_models", "run_quantum_models", "communicate")),
    WorkerRole("physical_cad_layout", "Physical CAD & Layout",
               "Develop device geometry, physical layout, placement, routing and layout artifacts.",
               ("read_repository", "write_worktree", "run_physical_design", "communicate")),
    WorkerRole("simulation_engineering_analysis", "Simulation & Engineering Analysis",
               "Run device and circuit simulations, modelling and engineering analysis with reproducible evidence.",
               ("read_repository", "write_worktree", "run_simulations", "run_engineering_analysis", "communicate")),
    WorkerRole("pdk_drc_lvs_foundry", "PDK, DRC/LVS & Foundry Integration",
               "Manage process design kit integration, DRC/LVS rule decks and checks, and foundry process integration.",
               ("read_repository", "write_worktree", "run_pdk_checks", "run_drc_lvs", "communicate")),
    WorkerRole("tapeout_manufacturing", "Tapeout & Manufacturing",
               "Prepare tapeout packages, manufacturing data, foundry handoff and production integration evidence.",
               ("read_repository", "write_worktree", "run_tapeout_checks", "run_manufacturing_export", "communicate")),
)


@dataclass(frozen=True)
class WorkerSpec:
    worker_id: str
    role_id: str
    display_name: str
    workspace_path: Optional[str] = None
    status: WorkerStatus = WorkerStatus.OFFLINE
    capabilities: Tuple[str, ...] = ()
    max_concurrent_tasks: int = 1
    process_id: Optional[int] = None

    def __post_init__(self):
        _id(self.worker_id, "worker_id")
        _id(self.role_id, "role_id")
        _text(self.display_name, "display_name", 100)
        if self.workspace_path is not None:
            _text(self.workspace_path, "workspace_path", 2048)
        if not isinstance(self.status, WorkerStatus):
            raise TypeError("status must be a WorkerStatus")
        if isinstance(self.max_concurrent_tasks, bool) or not isinstance(self.max_concurrent_tasks, int) or self.max_concurrent_tasks < 1:
            raise ValueError("max_concurrent_tasks must be a positive integer")
        if self.process_id is not None and (
            isinstance(self.process_id, bool) or not isinstance(self.process_id, int) or self.process_id < 1
        ):
            raise ValueError("process_id must be a positive integer or None")
        values = tuple(_id(v, "capability") for v in self.capabilities)
        if len(values) != len(set(values)):
            raise ValueError("capabilities must be unique")
        object.__setattr__(self, "capabilities", values)


@dataclass(frozen=True)
class TaskSpec:
    task_id: str
    title: str
    description: str
    required_capabilities: Tuple[str, ...] = ()
    depends_on: Tuple[str, ...] = ()
    priority: int = 100
    timeout_seconds: int = 900
    requires_approval: bool = True

    def __post_init__(self):
        _id(self.task_id, "task_id")
        _text(self.title, "title", 200)
        _text(self.description, "description", 12000)
        for name in ("required_capabilities", "depends_on"):
            values = tuple(_id(v, name) for v in getattr(self, name))
            if len(values) != len(set(values)):
                raise ValueError("{} must contain unique values".format(name))
            object.__setattr__(self, name, values)
        if self.task_id in self.depends_on:
            raise ValueError("a task cannot depend on itself")
        if isinstance(self.priority, bool) or not isinstance(self.priority, int):
            raise ValueError("priority must be an integer")
        if isinstance(self.timeout_seconds, bool) or not isinstance(self.timeout_seconds, int) or not 1 <= self.timeout_seconds <= 86400:
            raise ValueError("timeout_seconds must be between 1 and 86400")
        if not isinstance(self.requires_approval, bool):
            raise TypeError("requires_approval must be boolean")


@dataclass(frozen=True)
class WorkerMessage:
    message_id: str
    sender_id: str
    recipient_id: str
    task_id: str
    message_type: str
    payload: Mapping
    created_at: Optional[str] = None

    def __post_init__(self):
        for name in ("message_id", "sender_id", "recipient_id", "task_id", "message_type"):
            _id(getattr(self, name), name)
        if self.sender_id == self.recipient_id:
            raise ValueError("sender and recipient must differ")
        object.__setattr__(self, "payload", _json_mapping(self.payload, "payload"))
        object.__setattr__(self, "created_at", _timestamp(self.created_at))


@dataclass(frozen=True)
class ApprovalRequest:
    approval_id: str
    task_id: str
    action: str
    summary: str
    requested_by: str
    created_at: Optional[str] = None
    decided_at: Optional[str] = None
    decision: Optional[str] = None
    decided_by: Optional[str] = None
    rationale: Optional[str] = None

    def __post_init__(self):
        for name in ("approval_id", "task_id", "action", "requested_by"):
            _id(getattr(self, name), name)
        _text(self.summary, "summary", 2000)
        object.__setattr__(self, "created_at", _timestamp(self.created_at))
        if self.decision not in (None, "approved", "rejected"):
            raise ValueError("decision must be approved, rejected or None")
        if self.decision is None and any((self.decided_at, self.decided_by, self.rationale)):
            raise ValueError("pending approval cannot contain decision metadata")
        if self.decision is not None:
            _id(self.decided_by, "decided_by")
            _text(self.rationale, "rationale", 2000)
            object.__setattr__(self, "decided_at", _timestamp(self.decided_at))


@dataclass(frozen=True)
class AuditEvent:
    event_id: str
    event_type: str
    actor: str
    subject_id: str
    details: Mapping = field(default_factory=dict)
    occurred_at: Optional[str] = None
    previous_hash: str = "0" * 64

    def __post_init__(self):
        for name in ("event_id", "event_type", "actor", "subject_id"):
            _id(getattr(self, name), name)
        if not isinstance(self.previous_hash, str) or len(self.previous_hash) != 64:
            raise ValueError("previous_hash must be a SHA-256 hex digest")
        try:
            int(self.previous_hash, 16)
        except ValueError as exc:
            raise ValueError("previous_hash must be hexadecimal") from exc
        object.__setattr__(self, "details", _json_mapping(self.details, "details"))
        object.__setattr__(self, "occurred_at", _timestamp(self.occurred_at))


@dataclass(frozen=True)
class TaskSnapshot:
    spec: TaskSpec
    status: TaskStatus = TaskStatus.QUEUED
    assigned_worker_id: Optional[str] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    attempt: int = 0
    result_summary: Optional[str] = None
    error_code: Optional[str] = None

    def __post_init__(self):
        if not isinstance(self.spec, TaskSpec) or not isinstance(self.status, TaskStatus):
            raise TypeError("snapshot requires a TaskSpec and TaskStatus")
        if self.assigned_worker_id is not None:
            _id(self.assigned_worker_id, "assigned_worker_id")
        if isinstance(self.attempt, bool) or not isinstance(self.attempt, int) or self.attempt < 0:
            raise ValueError("attempt must be a non-negative integer")
        object.__setattr__(self, "created_at", _timestamp(self.created_at))
        object.__setattr__(self, "updated_at", _timestamp(self.updated_at or self.created_at))

    def transition(self, new_status, *, worker_id=None, result_summary=None, error_code=None):
        if not isinstance(new_status, TaskStatus):
            raise TypeError("new_status must be a TaskStatus")
        if new_status not in TASK_TRANSITIONS[self.status]:
            raise ValueError("invalid task transition: {} -> {}".format(self.status.value, new_status.value))
        if new_status == TaskStatus.ASSIGNED and worker_id is None:
            raise ValueError("assignment requires worker_id")
        if worker_id is not None:
            _id(worker_id, "worker_id")
        if result_summary is not None:
            _text(result_summary, "result_summary", 4000)
        if error_code is not None:
            _id(error_code, "error_code")
        return TaskSnapshot(
            self.spec, new_status, worker_id or self.assigned_worker_id,
            self.created_at, None,
            self.attempt + (1 if new_status == TaskStatus.RUNNING else 0),
            result_summary, error_code,
        )


__all__ = [
    "ApprovalRequest", "AuditEvent", "DEFAULT_WORKER_ROLES", "TASK_TRANSITIONS",
    "TaskSnapshot", "TaskSpec", "TaskStatus", "WorkerMessage", "WorkerRole",
    "WorkerSpec", "WorkerStatus",
]
