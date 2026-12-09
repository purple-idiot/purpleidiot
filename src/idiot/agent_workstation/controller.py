"""Persistent, deterministic task scheduler for the local Agent Workstation."""
import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path

from .contracts import TaskSnapshot, TaskSpec, TaskStatus, WorkerMessage, WorkerSpec, WorkerStatus


def _now():
    return datetime.now(timezone.utc).isoformat()


def _spec_dict(spec):
    return {
        "task_id": spec.task_id, "title": spec.title, "description": spec.description,
        "required_capabilities": list(spec.required_capabilities),
        "depends_on": list(spec.depends_on), "priority": spec.priority,
        "timeout_seconds": spec.timeout_seconds, "requires_approval": spec.requires_approval,
    }


class WorkstationStore:
    """SQLite-backed task/worker registry with atomic dependency-aware claiming."""

    def __init__(self, path):
        self.path = Path(path).expanduser()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._db = sqlite3.connect(str(self.path), check_same_thread=False,
                                   isolation_level=None)
        self._db.row_factory = sqlite3.Row
        with self._lock:
            self._db.execute("PRAGMA journal_mode=WAL")
            self._db.executescript("""
                CREATE TABLE IF NOT EXISTS workers (
                    worker_id TEXT PRIMARY KEY, payload TEXT NOT NULL,
                    heartbeat_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS tasks (
                    task_id TEXT PRIMARY KEY, spec TEXT NOT NULL,
                    status TEXT NOT NULL, worker_id TEXT,
                    created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
                    attempt INTEGER NOT NULL DEFAULT 0,
                    result_summary TEXT, error_code TEXT
                );
                CREATE INDEX IF NOT EXISTS tasks_status_idx ON tasks(status, created_at);
                CREATE TABLE IF NOT EXISTS approvals (
                    approval_id TEXT PRIMARY KEY, task_id TEXT UNIQUE NOT NULL,
                    action TEXT NOT NULL, summary TEXT NOT NULL, requested_by TEXT NOT NULL,
                    created_at TEXT NOT NULL, decision TEXT, decided_by TEXT,
                    decided_at TEXT, rationale TEXT
                );
                CREATE TABLE IF NOT EXISTS workspaces (
                    task_id TEXT PRIMARY KEY, worker_id TEXT NOT NULL,
                    branch TEXT NOT NULL UNIQUE, path TEXT NOT NULL UNIQUE,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS messages (
                    message_id TEXT PRIMARY KEY, task_id TEXT NOT NULL,
                    sender_id TEXT NOT NULL, recipient_id TEXT NOT NULL,
                    message_type TEXT NOT NULL, payload TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS messages_task_idx ON messages(task_id, created_at);
            """)

    def close(self):
        with self._lock:
            self._db.close()

    def register_worker(self, worker):
        if not isinstance(worker, WorkerSpec):
            raise TypeError("worker must be a WorkerSpec")
        payload = {
            "worker_id": worker.worker_id, "role_id": worker.role_id,
            "display_name": worker.display_name, "workspace_path": worker.workspace_path,
            "status": worker.status.value, "capabilities": list(worker.capabilities),
            "max_concurrent_tasks": worker.max_concurrent_tasks,
            "process_id": worker.process_id,
        }
        with self._lock:
            self._db.execute(
                "INSERT INTO workers VALUES(?,?,?) ON CONFLICT(worker_id) DO UPDATE SET "
                "payload=excluded.payload, heartbeat_at=excluded.heartbeat_at",
                (worker.worker_id, json.dumps(payload), _now()),
            )

    def heartbeat(self, worker_id):
        with self._lock:
            result = self._db.execute(
                "UPDATE workers SET heartbeat_at=? WHERE worker_id=?", (_now(), worker_id)
            )
            if result.rowcount != 1:
                raise KeyError("unknown worker: {}".format(worker_id))

    def list_workers(self):
        with self._lock:
            rows = self._db.execute(
                "SELECT payload,heartbeat_at FROM workers ORDER BY worker_id"
            ).fetchall()
            return tuple({**json.loads(row["payload"]), "heartbeat_at": row["heartbeat_at"]}
                         for row in rows)

    def submit_tasks(self, tasks):
        tasks = tuple(tasks)
        if not tasks or any(not isinstance(task, TaskSpec) for task in tasks):
            raise TypeError("submit_tasks requires TaskSpec values")
        ids = [task.task_id for task in tasks]
        if len(ids) != len(set(ids)):
            raise ValueError("task IDs must be unique")
        with self._lock:
            self._db.execute("BEGIN IMMEDIATE")
            try:
                graph = {
                    row["task_id"]: tuple(json.loads(row["spec"])["depends_on"])
                    for row in self._db.execute("SELECT task_id,spec FROM tasks")
                }
                if set(ids).intersection(graph):
                    raise ValueError("one or more task IDs already exist")
                all_ids = set(graph).union(ids)
                for task in tasks:
                    if not set(task.depends_on).issubset(all_ids):
                        raise ValueError("task '{}' references an unknown dependency".format(task.task_id))
                    graph[task.task_id] = task.depends_on
                visiting, visited = set(), set()
                def visit(node):
                    if node in visiting:
                        raise ValueError("task dependency graph contains a cycle")
                    if node in visited:
                        return
                    visiting.add(node)
                    for dep in graph.get(node, ()):
                        visit(dep)
                    visiting.remove(node)
                    visited.add(node)
                for node in graph:
                    visit(node)
                now = _now()
                for task in tasks:
                    self._db.execute(
                        "INSERT INTO tasks(task_id,spec,status,created_at,updated_at) VALUES(?,?,?,?,?)",
                        (task.task_id, json.dumps(_spec_dict(task), separators=(",", ":")),
                         TaskStatus.QUEUED.value, now, now),
                    )
                    if task.requires_approval:
                        self._db.execute(
                            "INSERT INTO approvals(approval_id,task_id,action,summary,requested_by,created_at) "
                            "VALUES(?,?,?,?,?,?)",
                            ("approval-" + task.task_id, task.task_id, "execute_task",
                             "Approve execution: " + task.title, "controller", now),
                        )
                self._db.execute("COMMIT")
            except Exception:
                self._db.execute("ROLLBACK")
                raise

    def _snapshot(self, row):
        spec = TaskSpec(**json.loads(row["spec"]))
        return TaskSnapshot(
            spec=spec, status=TaskStatus(row["status"]),
            assigned_worker_id=row["worker_id"], created_at=row["created_at"],
            updated_at=row["updated_at"], attempt=row["attempt"],
            result_summary=row["result_summary"], error_code=row["error_code"],
        )

    def get_task(self, task_id):
        with self._lock:
            row = self._db.execute("SELECT * FROM tasks WHERE task_id=?", (task_id,)).fetchone()
            if row is None:
                raise KeyError("unknown task: {}".format(task_id))
            return self._snapshot(row)

    def list_tasks(self):
        with self._lock:
            rows = self._db.execute("SELECT * FROM tasks ORDER BY created_at,task_id").fetchall()
            return tuple(self._snapshot(row) for row in rows)

    def claim_next(self, worker_id):
        self.reconcile_stale_workers()
        """Atomically assign the highest-priority task whose dependencies succeeded."""
        with self._lock:
            self._db.execute("BEGIN IMMEDIATE")
            try:
                row = self._db.execute(
                    "SELECT payload FROM workers WHERE worker_id=?", (worker_id,)
                ).fetchone()
                if row is None:
                    raise KeyError("unknown worker: {}".format(worker_id))
                worker = json.loads(row["payload"])
                if worker["status"] not in (WorkerStatus.IDLE.value, WorkerStatus.BUSY.value):
                    self._db.execute("COMMIT")
                    return None
                active = self._db.execute(
                    "SELECT COUNT(*) FROM tasks WHERE worker_id=? AND status IN (?,?)",
                    (worker_id, TaskStatus.ASSIGNED.value, TaskStatus.RUNNING.value),
                ).fetchone()[0]
                if active >= worker["max_concurrent_tasks"]:
                    self._db.execute("COMMIT")
                    return None
                rows = self._db.execute(
                    "SELECT * FROM tasks WHERE status=? ORDER BY "
                    "json_extract(spec,'$.priority'),created_at,task_id",
                    (TaskStatus.QUEUED.value,),
                ).fetchall()
                selected = None
                for task_row in rows:
                    spec = json.loads(task_row["spec"])
                    if not set(spec["required_capabilities"]).issubset(worker["capabilities"]):
                        continue
                    dependencies_ready = all(
                        (dep_row := self._db.execute(
                            "SELECT status FROM tasks WHERE task_id=?", (dep,)
                        ).fetchone()) is not None
                        and dep_row["status"] == TaskStatus.SUCCEEDED.value
                        for dep in spec["depends_on"]
                    )
                    if dependencies_ready:
                        if spec["requires_approval"]:
                            approval = self._db.execute(
                                "SELECT decision FROM approvals WHERE task_id=?",
                                (task_row["task_id"],),
                            ).fetchone()
                            if approval is None or approval["decision"] != "approved":
                                continue
                        selected = task_row
                        break
                if selected is None:
                    self._db.execute("COMMIT")
                    return None
                now = _now()
                self._db.execute(
                    "UPDATE tasks SET status=?,worker_id=?,updated_at=? WHERE task_id=? AND status=?",
                    (TaskStatus.ASSIGNED.value, worker_id, now,
                     selected["task_id"], TaskStatus.QUEUED.value),
                )
                self._db.execute("COMMIT")
                return self.get_task(selected["task_id"])
            except Exception:
                self._db.execute("ROLLBACK")
                raise

    def transition_task(self, task_id, status, *, result_summary=None, error_code=None):
        with self._lock:
            current = self.get_task(task_id)
            updated = current.transition(status, result_summary=result_summary,
                                         error_code=error_code)
            self._db.execute(
                "UPDATE tasks SET status=?,updated_at=?,attempt=?,result_summary=?,error_code=? "
                "WHERE task_id=?",
                (updated.status.value, _now(), updated.attempt,
                 updated.result_summary, updated.error_code, task_id),
            )
            return self.get_task(task_id)

    def list_approvals(self, *, pending_only=False):
        with self._lock:
            query = "SELECT * FROM approvals"
            if pending_only:
                query += " WHERE decision IS NULL"
            query += " ORDER BY created_at, approval_id"
            return tuple(dict(row) for row in self._db.execute(query).fetchall())

    def decide_approval(self, task_id, decision, *, decided_by, rationale):
        if decision not in ("approved", "rejected"):
            raise ValueError("decision must be approved or rejected")
        if not isinstance(decided_by, str) or not decided_by.strip():
            raise ValueError("decided_by is required")
        if not isinstance(rationale, str) or not rationale.strip():
            raise ValueError("rationale is required")
        with self._lock:
            row = self._db.execute(
                "SELECT decision FROM approvals WHERE task_id=?", (task_id,)
            ).fetchone()
            if row is None:
                raise KeyError("task has no approval request")
            if row["decision"] is not None:
                raise ValueError("approval has already been decided")
            self._db.execute(
                "UPDATE approvals SET decision=?,decided_by=?,decided_at=?,rationale=? WHERE task_id=?",
                (decision, decided_by.strip(), _now(), rationale.strip(), task_id),
            )
            return next(item for item in self.list_approvals() if item["task_id"] == task_id)

    def save_workspace(self, task_id, worker_id, branch, path):
        task = self.get_task(task_id)
        if task.assigned_worker_id != worker_id:
            raise ValueError("workspace worker must match the task assignment")
        for name, value in (("branch", branch), ("path", path)):
            if not isinstance(value, str) or not value.strip():
                raise ValueError("{} must be non-empty text".format(name))
        with self._lock:
            self._db.execute(
                "INSERT INTO workspaces(task_id,worker_id,branch,path,created_at) VALUES(?,?,?,?,?)",
                (task_id, worker_id, branch, path, _now()),
            )
            return self.get_workspace(task_id)

    def get_workspace(self, task_id):
        with self._lock:
            row = self._db.execute(
                "SELECT * FROM workspaces WHERE task_id=?", (task_id,)
            ).fetchone()
            if row is None:
                raise KeyError("task has no isolated workspace")
            return dict(row)

    def list_workspaces(self):
        with self._lock:
            return tuple(dict(row) for row in self._db.execute(
                "SELECT * FROM workspaces ORDER BY created_at,task_id"
            ).fetchall())

    def send_message(self, message):
        if not isinstance(message, WorkerMessage):
            raise TypeError("message must be a WorkerMessage")
        payload = json.dumps(dict(message.payload), ensure_ascii=False,
                             allow_nan=False, separators=(",", ":"))
        with self._lock:
            for worker_id in (message.sender_id, message.recipient_id):
                if self._db.execute(
                    "SELECT 1 FROM workers WHERE worker_id=?", (worker_id,)
                ).fetchone() is None:
                    raise KeyError("message references an unregistered worker")
            if self._db.execute(
                "SELECT 1 FROM tasks WHERE task_id=?", (message.task_id,)
            ).fetchone() is None:
                raise KeyError("message references an unknown task")
            self._db.execute(
                "INSERT INTO messages VALUES(?,?,?,?,?,?,?)",
                (message.message_id, message.task_id, message.sender_id,
                 message.recipient_id, message.message_type, payload, message.created_at),
            )
        return message.message_id

    def list_messages(self, *, task_id=None, limit=100):
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 10000:
            raise ValueError("limit must be between 1 and 10000")
        with self._lock:
            if task_id is None:
                rows = self._db.execute(
                    "SELECT * FROM messages ORDER BY created_at DESC LIMIT ?", (limit,)
                ).fetchall()
            else:
                rows = self._db.execute(
                    "SELECT * FROM messages WHERE task_id=? ORDER BY created_at DESC LIMIT ?",
                    (task_id, limit),
                ).fetchall()
            return tuple({
                "message_id": row["message_id"], "task_id": row["task_id"],
                "sender_id": row["sender_id"], "recipient_id": row["recipient_id"],
                "message_type": row["message_type"], "payload": json.loads(row["payload"]),
                "created_at": row["created_at"],
            } for row in rows)

    def reconcile_stale_workers(self, *, stale_after_seconds=120):
        """Mark stale workers offline; requeue unstarted work but never replay running work."""
        if isinstance(stale_after_seconds, bool) or not isinstance(stale_after_seconds, (int, float)) or not 5 <= stale_after_seconds <= 86400:
            raise ValueError("stale_after_seconds must be between 5 and 86400")
        cutoff = datetime.now(timezone.utc).timestamp() - stale_after_seconds
        now = _now()
        stale_workers, requeued, failed = [], [], []
        with self._lock:
            self._db.execute("BEGIN IMMEDIATE")
            try:
                rows = self._db.execute(
                    "SELECT worker_id,payload,heartbeat_at FROM workers"
                ).fetchall()
                for row in rows:
                    heartbeat = datetime.fromisoformat(row["heartbeat_at"].replace("Z", "+00:00"))
                    if heartbeat.timestamp() >= cutoff:
                        continue
                    worker = json.loads(row["payload"])
                    if worker["status"] not in (WorkerStatus.IDLE.value, WorkerStatus.BUSY.value):
                        continue
                    worker["status"] = WorkerStatus.OFFLINE.value
                    worker["process_id"] = None
                    self._db.execute(
                        "UPDATE workers SET payload=?,heartbeat_at=? WHERE worker_id=?",
                        (json.dumps(worker, separators=(",", ":")), now, row["worker_id"]),
                    )
                    stale_workers.append(row["worker_id"])
                    assigned = self._db.execute(
                        "SELECT task_id,status FROM tasks WHERE worker_id=? AND status IN (?,?)",
                        (row["worker_id"], TaskStatus.ASSIGNED.value, TaskStatus.RUNNING.value),
                    ).fetchall()
                    for task in assigned:
                        if task["status"] == TaskStatus.ASSIGNED.value:
                            self._db.execute(
                                "UPDATE tasks SET status=?,worker_id=NULL,updated_at=? WHERE task_id=?",
                                (TaskStatus.QUEUED.value, now, task["task_id"]),
                            )
                            requeued.append(task["task_id"])
                        else:
                            self._db.execute(
                                "UPDATE tasks SET status=?,updated_at=?,error_code=? WHERE task_id=?",
                                (TaskStatus.FAILED.value, now, "worker_lost", task["task_id"]),
                            )
                            failed.append(task["task_id"])
                self._db.execute("COMMIT")
            except Exception:
                self._db.execute("ROLLBACK")
                raise
        return {
            "offline_workers": tuple(stale_workers),
            "requeued_unstarted_tasks": tuple(requeued),
            "failed_running_tasks": tuple(failed),
        }

