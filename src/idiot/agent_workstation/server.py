"""Authenticated local FastAPI control plane for the Agent Workstation."""
import argparse
import hmac
import json
import secrets
from pathlib import Path

try:
    from fastapi import FastAPI, Request
    from fastapi.responses import FileResponse, JSONResponse
except ImportError as exc:  # pragma: no cover
    raise ImportError(
        "Agent Workstation requires the optional extra: pip install purple-idiot[agent-workstation]"
    ) from exc

from .contracts import TaskSpec, TaskStatus, WorkerSpec, WorkerStatus
from .controller import WorkstationStore
from .resources import ResourceMonitor
from .runner import LocalCommandRunner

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
    resources = ResourceMonitor(workspace_root)
    runner = LocalCommandRunner(workspace_root)
    app = FastAPI(title="Purple Idiot Agent Workstation", version="0.1.0",
                  docs_url=None, redoc_url=None)
    app.state.workstation_store = store
    app.state.resource_monitor = resources
    app.state.command_runner = runner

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
        tasks = store.list_tasks()
        workers = store.list_workers()
        counts = {status.value: 0 for status in TaskStatus}
        for task in tasks:
            counts[task.status.value] += 1
        return {
            "workers": workers, "tasks": [_task_json(task) for task in tasks],
            "task_counts": counts, "available_commands": list(runner.available_profiles()),
        }

    @app.get("/api/workers")
    async def list_workers():
        return {"workers": store.list_workers()}

    @app.post("/api/workers")
    async def register_worker(payload: dict):
        allowed = {
            "worker_id", "role_id", "display_name", "workspace_path",
            "status", "capabilities", "max_concurrent_tasks",
        }
        if set(payload) - allowed or not {"worker_id", "role_id", "display_name"}.issubset(payload):
            return JSONResponse(status_code=400, content={"detail": "invalid_worker_fields"})
        values = dict(payload)
        if "status" in values:
            values["status"] = WorkerStatus(values["status"])
        worker = WorkerSpec(**values)
        store.register_worker(worker)
        return {"registered": worker.worker_id}

    @app.get("/api/tasks")
    async def list_tasks():
        return {"tasks": [_task_json(task) for task in store.list_tasks()]}

    @app.post("/api/tasks")
    async def submit_task(payload: dict):
        task = TaskSpec(**payload)
        store.submit_tasks((task,))
        return _task_json(store.get_task(task.task_id))

    @app.post("/api/workers/{worker_id}/claim-next")
    async def claim_next(worker_id: str):
        task = store.claim_next(worker_id)
        return {"task": _task_json(task) if task is not None else None}

    @app.post("/api/tasks/{task_id}/start")
    async def start_task(task_id: str):
        return _task_json(store.transition_task(task_id, TaskStatus.RUNNING))

    @app.post("/api/tasks/{task_id}/complete")
    async def complete_task(task_id: str, payload: dict):
        if set(payload) != {"result_summary"}:
            return JSONResponse(status_code=400, content={"detail": "result_summary_required"})
        return _task_json(store.transition_task(
            task_id, TaskStatus.SUCCEEDED, result_summary=payload["result_summary"]
        ))

    @app.post("/api/tasks/{task_id}/fail")
    async def fail_task(task_id: str, payload: dict):
        if set(payload) != {"error_code"}:
            return JSONResponse(status_code=400, content={"detail": "error_code_required"})
        return _task_json(store.transition_task(
            task_id, TaskStatus.FAILED, error_code=payload["error_code"]
        ))

    @app.post("/api/tasks/{task_id}/cancel")
    async def cancel_task(task_id: str):
        return _task_json(store.transition_task(task_id, TaskStatus.CANCELLED))

    @app.get("/api/telemetry")
    async def telemetry():
        return resources.snapshot(active_processes=runner.active_processes())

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
                        help="allow non-loopback binding; bearer-token authentication remains required")
    args = parser.parse_args()
    if args.host not in ("127.0.0.1", "localhost", "::1") and not args.allow_remote:
        parser.error("non-loopback binding requires explicit --allow-remote")
    token = _load_or_create_token(args.data_dir)
    app = create_app(args.data_dir, args.workspace_root, token, repository=args.repository)
    print("Agent Workstation: http://{}:{}/".format(args.host, args.port))
    print("Bearer token (enter this in the browser): {}".format(token))
    if args.allow_remote:
        print("WARNING: remote access enabled; use a trusted private network and firewall.")
    import uvicorn
    uvicorn.run(app, host=args.host, port=args.port)


__all__ = ["create_app", "main"]
