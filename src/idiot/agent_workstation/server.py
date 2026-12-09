"""Authenticated local FastAPI control plane for the Agent Workstation."""
import argparse
from contextlib import asynccontextmanager
import hmac
import json
import secrets
import threading
import uuid
from pathlib import Path

try:
    from fastapi import FastAPI, Request
    from fastapi.responses import FileResponse, JSONResponse
except ImportError as exc:  # pragma: no cover
    raise ImportError(
        "Agent Workstation requires the optional extra: pip install purple-idiot[agent-workstation]"
    ) from exc

from .audit import JsonlAuditLog
from .contracts import DEFAULT_WORKER_ROLES, AuditEvent, TaskSpec, TaskStatus, WorkerMessage, WorkerSpec, WorkerStatus
from .controller import WorkstationStore
from .resources import ResourceMonitor
from .runner import CommandExecutionError, CommandPolicyError, LocalCommandRunner
from .worktrees import GitWorktreeManager, WorktreeError

_STATIC = Path(__file__).with_name("static")
_STATIC_FILES = {
    "app.js": "application/javascript",
    "telemetry.js": "application/javascript",
    "workstation.css": "text/css",
}


def _task_json(task):
    return {
        "task_id": task.spec.task_id, "title": task.spec.title,
        "description": task.spec.description,
        "required_capabilities": list(task.spec.required_capabilities),
        "depends_on": list(task.spec.depends_on), "priority": task.spec.priority,
        "timeout_seconds": task.spec.timeout_seconds,
        "requires_approval": task.spec.requires_approval,
        "status": task.status.value, "assigned_worker_id": task.assigned_worker_id,
        "created_at": task.created_at, "updated_at": task.updated_at,
        "attempt": task.attempt, "result_summary": task.result_summary,
        "error_code": task.error_code,
    }


def create_app(data_dir, workspace_root, auth_token, *, repository=None):
    if not isinstance(auth_token, str) or len(auth_token) < 32:
        raise ValueError("auth_token must contain at least 32 characters")
    data_dir = Path(data_dir).expanduser()
    workspace_root = Path(workspace_root).expanduser()
    data_dir.mkdir(parents=True, exist_ok=True)
    workspace_root.mkdir(parents=True, exist_ok=True)

    store = WorkstationStore(data_dir / "workstation.sqlite3")
    audit = JsonlAuditLog(data_dir / "audit.jsonl")
    audit.verify()  # fail closed if the local audit chain has been altered
    existing_workers = {item["worker_id"] for item in store.list_workers()}
    for role in DEFAULT_WORKER_ROLES:
        if role.role_id not in existing_workers:
            store.register_worker(WorkerSpec(
                worker_id=role.role_id, role_id=role.role_id,
                display_name=role.display_name, status=WorkerStatus.OFFLINE,
                capabilities=role.default_capabilities,
            ))
    resources = ResourceMonitor(workspace_root)
    runner = LocalCommandRunner(workspace_root)
    worktrees = GitWorktreeManager(repository, workspace_root) if repository else None
    @asynccontextmanager
    async def lifespan(_app):
        try:
            yield
        finally:
            store.close()

    app = FastAPI(title="Purple Idiot Agent Workstation", version="0.1.0",
                  docs_url=None, redoc_url=None, lifespan=lifespan)
    app.state.workstation_store = store
    app.state.resource_monitor = resources
    app.state.command_runner = runner
    app.state.audit_log = audit
    app.state.worktree_manager = worktrees

    audit_write_lock = threading.RLock()

    def record_event(event_type, actor, subject_id, details=None):
        with audit_write_lock:
            head = audit.verify()["head_hash"]
            event = AuditEvent(
                event_id="event-" + uuid.uuid4().hex,
                event_type=event_type, actor=actor, subject_id=subject_id,
                details=details or {}, previous_hash=head,
            )
            return audit.append(event)

    def reconcile_workers():
        result = store.reconcile_stale_workers()
        if result["offline_workers"]:
            record_event(
                "workers_reconciled", "controller", "scheduler",
                {
                    "offline_workers": list(result["offline_workers"]),
                    "requeued_unstarted_tasks": list(result["requeued_unstarted_tasks"]),
                    "failed_running_tasks": list(result["failed_running_tasks"]),
                },
            )
        return result

    @app.exception_handler(KeyError)
    async def missing_resource(_request, exc):
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @app.exception_handler(ValueError)
    async def invalid_state(_request, exc):
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    @app.exception_handler(PermissionError)
    async def denied_action(_request, exc):
        return JSONResponse(status_code=403, content={"detail": str(exc)})

    @app.exception_handler(TypeError)
    async def invalid_type(_request, exc):
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.exception_handler(WorktreeError)
    async def worktree_failure(_request, exc):
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    @app.exception_handler(CommandExecutionError)
    async def command_failure(_request, exc):
        return JSONResponse(status_code=500, content={"detail": str(exc)})

    @app.middleware("http")
    async def workstation_security(request: Request, call_next):
        if request.url.path.startswith("/api/"):
            supplied = request.headers.get("authorization", "")
            expected = "Bearer " + auth_token
            if not hmac.compare_digest(supplied, expected):
                return JSONResponse(status_code=401, content={"detail": "authentication_required"})
            origin = request.headers.get("origin")
            if origin and origin.rstrip("/") != str(request.base_url).rstrip("/"):
                return JSONResponse(status_code=403, content={"detail": "origin_not_allowed"})
        return await call_next(request)

    @app.get("/health")
    async def health():
        return {"status": "ok", "application": "purple-idiot-agent-workstation"}

    @app.get("/api/overview")
    async def overview():
        reconcile_workers()
        tasks = store.list_tasks()
        workers = store.list_workers()
        counts = {status.value: 0 for status in TaskStatus}
        for task in tasks:
            counts[task.status.value] += 1
        return {
            "workers": workers, "tasks": [_task_json(task) for task in tasks],
            "task_counts": counts, "approvals": store.list_approvals(pending_only=True),
            "available_commands": list(runner.available_profiles()),
        }

    @app.get("/api/workers")
    async def list_workers():
        return {"workers": store.list_workers()}

    @app.post("/api/workers")
    async def register_worker(payload: dict):
        allowed = {
            "worker_id", "role_id", "display_name", "workspace_path",
            "status", "capabilities", "max_concurrent_tasks", "process_id",
        }
        if set(payload) - allowed or not {"worker_id", "role_id", "display_name"}.issubset(payload):
            return JSONResponse(status_code=400, content={"detail": "invalid_worker_fields"})
        values = dict(payload)
        if "status" in values:
            values["status"] = WorkerStatus(values["status"])
        worker = WorkerSpec(**values)
        store.register_worker(worker)
        record_event("worker_registered", "director", worker.worker_id,
                     {"role_id": worker.role_id, "status": worker.status.value})
        return {"registered": worker.worker_id}

    @app.get("/api/tasks")
    async def list_tasks():
        return {"tasks": [_task_json(task) for task in store.list_tasks()]}

    @app.post("/api/tasks")
    async def submit_task(payload: dict):
        task = TaskSpec(**payload)
        store.submit_tasks((task,))
        record_event("task_created", "director", task.task_id,
                     {"priority": task.priority, "requires_approval": task.requires_approval})
        return _task_json(store.get_task(task.task_id))

    @app.post("/api/workers/{worker_id}/claim-next")
    async def claim_next(worker_id: str):
        task = store.claim_next(worker_id)
        if task is not None:
            record_event("task_assigned", "scheduler", task.spec.task_id,
                         {"worker_id": worker_id})
        return {"task": _task_json(task) if task is not None else None}

    @app.post("/api/tasks/{task_id}/start")
    async def start_task(task_id: str):
        task = store.transition_task(task_id, TaskStatus.RUNNING)
        record_event("task_started", "worker", task_id, {"worker_id": task.assigned_worker_id})
        return _task_json(task)

    @app.post("/api/tasks/{task_id}/complete")
    async def complete_task(task_id: str, payload: dict):
        if set(payload) != {"result_summary"}:
            return JSONResponse(status_code=400, content={"detail": "result_summary_required"})
        task = store.transition_task(
            task_id, TaskStatus.SUCCEEDED, result_summary=payload["result_summary"]
        )
        record_event("task_completed", "worker", task_id, {"worker_id": task.assigned_worker_id})
        return _task_json(task)

    @app.post("/api/tasks/{task_id}/fail")
    async def fail_task(task_id: str, payload: dict):
        if set(payload) != {"error_code"}:
            return JSONResponse(status_code=400, content={"detail": "error_code_required"})
        task = store.transition_task(
            task_id, TaskStatus.FAILED, error_code=payload["error_code"]
        )
        record_event("task_failed", "worker", task_id,
                     {"worker_id": task.assigned_worker_id, "error_code": payload["error_code"]})
        return _task_json(task)

    @app.post("/api/tasks/{task_id}/cancel")
    async def cancel_task(task_id: str):
        task = store.transition_task(task_id, TaskStatus.CANCELLED)
        record_event("task_cancelled", "director", task_id)
        return _task_json(task)

    @app.get("/api/approvals")
    async def list_approvals():
        return {"approvals": store.list_approvals()}

    @app.get("/api/messages")
    async def list_messages(task_id: str = None, limit: int = 100):
        return {"messages": store.list_messages(task_id=task_id, limit=limit)}

    @app.post("/api/messages")
    async def send_message(payload: dict):
        allowed = {"message_id", "sender_id", "recipient_id", "task_id",
                   "message_type", "payload", "created_at"}
        required = {"message_id", "sender_id", "recipient_id", "task_id",
                    "message_type", "payload"}
        if set(payload) - allowed or not required.issubset(payload):
            return JSONResponse(status_code=400, content={"detail": "invalid_message_fields"})
        message = WorkerMessage(**payload)
        store.send_message(message)
        record_event("inter_agent_message", message.sender_id, message.task_id,
                     {"recipient_id": message.recipient_id, "message_type": message.message_type})
        return {"message_id": message.message_id, "stored": True}

    @app.post("/api/tasks/{task_id}/approve")
    async def approve_task(task_id: str, payload: dict):
        if set(payload) != {"decided_by", "rationale"}:
            return JSONResponse(status_code=400, content={"detail": "approver_and_rationale_required"})
        approval = store.decide_approval(
            task_id, "approved", decided_by=payload["decided_by"],
            rationale=payload["rationale"],
        )
        record_event("task_approved", payload["decided_by"], task_id, {"decision": "approved"})
        return approval

    @app.post("/api/tasks/{task_id}/reject")
    async def reject_task(task_id: str, payload: dict):
        if set(payload) != {"decided_by", "rationale"}:
            return JSONResponse(status_code=400, content={"detail": "reviewer_and_rationale_required"})
        approval = store.decide_approval(
            task_id, "rejected", decided_by=payload["decided_by"],
            rationale=payload["rationale"],
        )
        record_event("task_rejected", payload["decided_by"], task_id, {"decision": "rejected"})
        return approval

    @app.get("/api/audit")
    async def list_audit(limit: int = 100):
        audit.verify()
        return {"events": audit.list_events(limit=limit)}

    @app.post("/api/tasks/{task_id}/worktree")
    async def create_task_worktree(task_id: str):
        if worktrees is None:
            return JSONResponse(status_code=503, content={"detail": "repository_not_configured"})
        task = store.get_task(task_id)
        if task.status != TaskStatus.ASSIGNED or not task.assigned_worker_id:
            return JSONResponse(status_code=409, content={"detail": "task_must_be_assigned"})
        result = worktrees.create(task.assigned_worker_id, task_id)
        workspace = store.save_workspace(
            task_id, task.assigned_worker_id, result["branch"], result["path"]
        )
        record_event("worktree_created", "workstation", task_id,
                     {"worker_id": task.assigned_worker_id, "branch": result["branch"]})
        return workspace

    @app.post("/api/tasks/{task_id}/execute")
    async def execute_task_command(task_id: str, payload: dict):
        if set(payload) != {"profile_id"}:
            return JSONResponse(status_code=400, content={"detail": "profile_id_required"})
        task = store.get_task(task_id)
        if task.status != TaskStatus.RUNNING or not task.assigned_worker_id:
            return JSONResponse(status_code=409, content={"detail": "task_must_be_running"})
        workspace = store.get_workspace(task_id)
        result = runner.run(
            payload["profile_id"], worker_id=task.assigned_worker_id,
            task_id=task_id, cwd=workspace["path"],
            timeout_seconds=task.spec.timeout_seconds,
        )
        record_event("command_executed", task.assigned_worker_id, task_id,
                     {"profile_id": result["profile_id"], "exit_code": result["exit_code"],
                      "timed_out": result["timed_out"]})
        return result

    @app.get("/api/telemetry")
    async def telemetry():
        reconcile_workers()
        active = list(runner.active_processes())
        active_tasks = {
            task.assigned_worker_id: task.spec.task_id
            for task in store.list_tasks()
            if task.status in (TaskStatus.ASSIGNED, TaskStatus.RUNNING)
        }
        for worker in store.list_workers():
            if worker.get("process_id"):
                active.append({
                    "pid": worker["process_id"], "worker_id": worker["worker_id"],
                    "task_id": active_tasks.get(worker["worker_id"]),
                })
        return resources.snapshot(active_processes=active)

    @app.get("/api/telemetry/history")
    async def telemetry_history(limit: int = 100):
        return {"samples": resources.history(limit=limit)}

    @app.get("/")
    async def command_centre():
        return FileResponse(_STATIC / "index.html")

    @app.get("/telemetry")
    async def telemetry_dashboard():
        return FileResponse(_STATIC / "telemetry.html")

    @app.get("/static/{filename}")
    async def static_asset(filename: str):
        if filename not in _STATIC_FILES:
            return JSONResponse(status_code=404, content={"detail": "asset_not_found"})
        return FileResponse(_STATIC / filename, media_type=_STATIC_FILES[filename])

    return app


def _load_or_create_token(data_dir):
    data_dir = Path(data_dir).expanduser()
    data_dir.mkdir(parents=True, exist_ok=True)
    token_path = data_dir / "access-token"
    if token_path.exists():
        token = token_path.read_text(encoding="utf-8").strip()
        if len(token) >= 32:
            try:
                token_path.chmod(0o600)
            except OSError:
                pass
            return token
    token = secrets.token_urlsafe(48)
    token_path.write_text(token + "\n", encoding="utf-8")
    try:
        token_path.chmod(0o600)
    except OSError:
        pass
    return token


def main():
    parser = argparse.ArgumentParser(description="Launch the local Purple Idiot Agent Workstation")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--data-dir", default="~/.purpleidiot/agent-workstation")
    parser.add_argument("--workspace-root", default="~/.purpleidiot/agent-workspaces")
    parser.add_argument("--repository", default=".")
    parser.add_argument("--allow-remote", action="store_true",
                        help="allow non-loopback binding; TLS and bearer-token authentication are required")
    parser.add_argument("--ssl-certfile", default=None)
    parser.add_argument("--ssl-keyfile", default=None)
    args = parser.parse_args()
    if args.host not in ("127.0.0.1", "localhost", "::1"):
        if not args.allow_remote:
            parser.error("non-loopback binding requires explicit --allow-remote")
        if not args.ssl_certfile or not args.ssl_keyfile:
            parser.error("remote access requires --ssl-certfile and --ssl-keyfile (HTTPS)")
    token = _load_or_create_token(args.data_dir)
    app = create_app(args.data_dir, args.workspace_root, token, repository=args.repository)
    print("Agent Workstation: http://{}:{}/".format(args.host, args.port))
    print("Bearer token (enter this in the browser): {}".format(token))
    if args.allow_remote:
        print("WARNING: remote access enabled; use a trusted private network and firewall.")
    import uvicorn
    uvicorn.run(app, host=args.host, port=args.port,
                ssl_certfile=args.ssl_certfile, ssl_keyfile=args.ssl_keyfile)


__all__ = ["create_app", "main"]
