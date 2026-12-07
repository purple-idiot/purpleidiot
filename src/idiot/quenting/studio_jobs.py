"""Q11.4 durable, project-scoped background job lifecycle records.

This module records intent and execution state only. It does not dispatch work,
replay operations, or connect to external providers. A running job found during
process startup is marked interrupted and requires an explicit operator decision.
"""
from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import tempfile
import threading
import uuid

SCHEMA_VERSION = "1.0"
JOB_TYPES = frozenset({"simulation", "benchmark", "diagnostic", "adapter_operation", "other"})
JOB_STATES = frozenset({
    "queued", "running", "cancel_requested", "cancelled",
    "succeeded", "failed", "interrupted",
})
TERMINAL_STATES = frozenset({"cancelled", "succeeded", "failed"})
_MAX_INPUT_BYTES = 2 * 1024 * 1024


class QuentingJobNotFoundError(LookupError):
    """Raised when a job does not exist."""


def _timestamp():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _canonical(value):
    try:
        return json.dumps(value, sort_keys=True, separators=(",", ":"),
                          ensure_ascii=False, allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise ValueError("job input must be finite JSON data") from exc


def _clean_text(value, field, *, required=False, limit=240):
    if not isinstance(value, str):
        raise ValueError("{} must be a string".format(field))
    value = value.strip()
    if required and not value:
        raise ValueError("{} is required".format(field))
    if len(value) > limit:
        raise ValueError("{} must be at most {} characters".format(field, limit))
    return value


class QuentingJobStore:
    """Atomic JSON-backed job records with explicit, non-replaying recovery."""

    def __init__(self, root_path, project_store):
        self.root_path = Path(root_path).expanduser()
        self.root_path.mkdir(parents=True, exist_ok=True)
        self.registry_path = self.root_path / "jobs.json"
        self.project_store = project_store
        self._lock = threading.RLock()
        if not self.registry_path.exists():
            self._write({"schema_version": SCHEMA_VERSION, "jobs": {}})
        self._read()
        self._recover_running_jobs()

    def _read(self):
        try:
            data = json.loads(self.registry_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError("Quenting jobs registry is unreadable") from exc
        if (not isinstance(data, dict) or data.get("schema_version") != SCHEMA_VERSION
                or not isinstance(data.get("jobs"), dict)):
            raise ValueError("unsupported Quenting jobs registry schema")
        return data

    def _write(self, data):
        payload = json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
        fd, temporary = tempfile.mkstemp(prefix=".jobs-", suffix=".json", dir=str(self.root_path))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, self.registry_path)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)

    @staticmethod
    def _public(job):
        return json.loads(_canonical(job))

    def _recover_running_jobs(self):
        """Mark abandoned in-flight work; never claim or replay it automatically."""
        with self._lock:
            data = self._read()
            changed = False
            for job in data["jobs"].values():
                if job["status"] in {"running", "cancel_requested"}:
                    job["status"] = "interrupted"
                    job["updated_at"] = _timestamp()
                    job["interrupted_at"] = job["updated_at"]
                    job["recovery_required"] = True
                    job["recovery_note"] = (
                        "Process restarted while job was running. Inspect external side effects "
                        "before any manual retry."
                        if job["requires_external_operation"] else
                        "Process restarted while job was running. Explicit operator review is required."
                    )
                    job["lease_owner"] = None
                    job["lease_heartbeat_at"] = None
                    changed = True
            if changed:
                self._write(data)

    def create_job(self, project_id, payload):
        if not isinstance(payload, dict):
            raise TypeError("job payload must be an object")
        allowed = {"title", "job_type", "input", "requires_external_operation", "idempotency_key"}
        unknown = set(payload) - allowed
        if unknown:
            raise ValueError("unsupported job fields: " + ", ".join(sorted(unknown)))
        project = self.project_store.get_project(project_id)
        if project["status"] == "archived":
            raise ValueError("cannot create jobs for an archived project")
        title = _clean_text(payload.get("title", ""), "title", required=True, limit=160)
        job_type = payload.get("job_type", "other")
        if job_type not in JOB_TYPES:
            raise ValueError("job_type must be one of: " + ", ".join(sorted(JOB_TYPES)))
        job_input = payload.get("input", {})
        if not isinstance(job_input, dict):
            raise ValueError("input must be a JSON object")
        encoded = _canonical(job_input)
        if len(encoded.encode("utf-8")) > _MAX_INPUT_BYTES:
            raise ValueError("job input exceeds 2 MiB")
        external = payload.get("requires_external_operation", False)
        if not isinstance(external, bool):
            raise ValueError("requires_external_operation must be a boolean")
        idempotency_key = payload.get("idempotency_key")
        if idempotency_key is not None:
            idempotency_key = _clean_text(idempotency_key, "idempotency_key", required=True, limit=160)
        now = _timestamp()
        job_id = uuid.uuid4().hex
        job = {
            "schema_version": SCHEMA_VERSION,
            "job_id": job_id,
            "project_id": project_id,
            "project_name": project["name"],
            "title": title,
            "job_type": job_type,
            "input": json.loads(encoded),
            "status": "queued",
            "progress": 0,
            "message": "Queued; no work has been dispatched.",
            "requires_external_operation": external,
            "idempotency_key": idempotency_key,
            "created_at": now,
            "updated_at": now,
            "started_at": None,
            "finished_at": None,
            "lease_owner": None,
            "lease_heartbeat_at": None,
            "recovery_required": False,
            "recovery_note": None,
            "attempt": 0,
            "error": None,
        }
        with self._lock:
            data = self._read()
            if idempotency_key is not None:
                for existing in data["jobs"].values():
                    if (existing["project_id"] == project_id
                            and existing["idempotency_key"] == idempotency_key):
                        same_request = (
                            existing["title"] == title
                            and existing["job_type"] == job_type
                            and existing["input"] == json.loads(encoded)
                            and existing["requires_external_operation"] == external
                        )
                        if not same_request:
                            raise ValueError("idempotency_key was already used for a different job request")
                        return self._public(existing)
            data["jobs"][job_id] = job
            self._write(data)
        return self._public(job)

    def list_jobs(self, project_id):
        self.project_store.get_project(project_id)
        with self._lock:
            jobs = [self._public(job) for job in self._read()["jobs"].values()
                    if job["project_id"] == project_id]
        jobs.sort(key=lambda job: (job["created_at"], job["job_id"]), reverse=True)
        return {"project_id": project_id, "jobs": jobs}

    def get_job(self, job_id):
        with self._lock:
            job = self._read()["jobs"].get(job_id)
            if job is None:
                raise QuentingJobNotFoundError("Quenting job was not found")
            return self._public(job)

    def _mutate(self, job_id, operation):
        with self._lock:
            data = self._read()
            job = data["jobs"].get(job_id)
            if job is None:
                raise QuentingJobNotFoundError("Quenting job was not found")
            operation(job)
            job["updated_at"] = _timestamp()
            self._write(data)
            return self._public(job)

    def claim_job(self, job_id, worker_id):
        worker_id = _clean_text(worker_id, "worker_id", required=True, limit=120)
        def claim(job):
            if job["status"] != "queued":
                raise ValueError("only queued jobs can be claimed; interrupted jobs are never auto-replayed")
            job["status"] = "running"
            job["lease_owner"] = worker_id
            job["lease_heartbeat_at"] = _timestamp()
            job["started_at"] = job["updated_at"]
            job["attempt"] += 1
            job["message"] = "Claimed explicitly by {}".format(worker_id)
        return self._mutate(job_id, claim)

    def update_progress(self, job_id, payload):
        if not isinstance(payload, dict) or set(payload) - {"progress", "message", "worker_id"}:
            raise ValueError("progress update accepts only progress, message and worker_id")
        if "progress" not in payload or "worker_id" not in payload:
            raise ValueError("progress and worker_id are required")
        worker_id = _clean_text(payload["worker_id"], "worker_id", required=True, limit=120)
        progress = payload["progress"]
        if isinstance(progress, bool) or not isinstance(progress, int) or not 0 <= progress <= 100:
            raise ValueError("progress must be an integer from 0 to 100")
        message = _clean_text(payload.get("message", ""), "message", limit=1000)
        def update(job):
            if job["status"] != "running" or job["lease_owner"] != worker_id:
                raise ValueError("only the owning worker may update progress for a running job")
            job["progress"] = progress
            job["message"] = message
            job["lease_heartbeat_at"] = _timestamp()
        return self._mutate(job_id, update)

    def request_cancel(self, job_id):
        def cancel(job):
            if job["status"] == "queued":
                job["status"] = "cancelled"
                job["finished_at"] = _timestamp()
                job["message"] = "Cancelled before execution; no work was dispatched."
            elif job["status"] == "running":
                job["status"] = "cancel_requested"
                job["message"] = "Cancellation requested; worker must acknowledge safely."
            else:
                raise ValueError("job cannot be cancelled from status {}".format(job["status"]))
        return self._mutate(job_id, cancel)

    def acknowledge_cancel(self, job_id, worker_id):
        worker_id = _clean_text(worker_id, "worker_id", required=True, limit=120)
        def acknowledge(job):
            if job["status"] != "cancel_requested" or job["lease_owner"] != worker_id:
                raise ValueError("only the owning worker may acknowledge a pending cancellation")
            job["status"] = "cancelled"
            job["finished_at"] = _timestamp()
            job["message"] = "Worker acknowledged cancellation."
            job["lease_owner"] = None
        return self._mutate(job_id, acknowledge)

    def finish_job(self, job_id, payload):
        if not isinstance(payload, dict) or set(payload) - {"status", "message", "error", "worker_id"}:
            raise ValueError("finish payload accepts only status, message, error and worker_id")
        if "worker_id" not in payload:
            raise ValueError("worker_id is required")
        worker_id = _clean_text(payload["worker_id"], "worker_id", required=True, limit=120)
        status = payload.get("status")
        if status not in {"succeeded", "failed"}:
            raise ValueError("status must be succeeded or failed")
        message = _clean_text(payload.get("message", ""), "message", limit=1000)
        error = _clean_text(payload.get("error", ""), "error", limit=2000)
        def finish(job):
            if job["status"] != "running" or job["lease_owner"] != worker_id:
                raise ValueError("only the owning worker may finish a running job")
            job["status"] = status
            job["progress"] = 100 if status == "succeeded" else job["progress"]
            job["message"] = message
            job["error"] = error or None
            job["finished_at"] = _timestamp()
            job["lease_owner"] = None
            job["lease_heartbeat_at"] = None
        return self._mutate(job_id, finish)

    def resolve_interrupted(self, job_id, payload):
        if not isinstance(payload, dict) or set(payload) != {"decision", "message"}:
            raise ValueError("recovery requires decision and message")
        decision = payload["decision"]
        if decision not in {"mark_failed", "mark_succeeded", "requeue"}:
            raise ValueError("decision must be mark_failed, mark_succeeded or requeue")
        message = _clean_text(payload["message"], "message", required=True, limit=1000)
        def resolve(job):
            if job["status"] != "interrupted" or not job["recovery_required"]:
                raise ValueError("only interrupted jobs require recovery review")
            if decision == "requeue" and job["requires_external_operation"]:
                raise ValueError("external-operation jobs cannot be requeued; reconcile side effects manually")
            job["status"] = "queued" if decision == "requeue" else (
                "succeeded" if decision == "mark_succeeded" else "failed"
            )
            job["message"] = message
            job["recovery_required"] = False
            job["recovery_note"] = None
            job["lease_owner"] = None
            job["lease_heartbeat_at"] = None
            if decision != "requeue":
                job["finished_at"] = _timestamp()
        return self._mutate(job_id, resolve)
