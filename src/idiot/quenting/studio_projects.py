"""Local, revisioned project registry for the Quenting Studio.

The registry stores project metadata only. Domain artifacts remain owned by their
existing Quenting workspaces and APIs; no hardware or provider is selected here.
"""
from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import tempfile
import threading
import uuid


PROJECT_TYPES = frozenset({
    "general", "circuit", "algorithm", "physics", "pulse", "layout",
    "lab", "characterization", "manufacturing",
})


class QuentingProjectNotFoundError(LookupError):
    """Raised when a project identifier is not present in the local registry."""


def _timestamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _clean_text(value, field, *, required=False, limit=240):
    if not isinstance(value, str):
        raise ValueError("{} must be a string".format(field))
    value = value.strip()
    if required and not value:
        raise ValueError("{} is required".format(field))
    if len(value) > limit:
        raise ValueError("{} must be at most {} characters".format(field, limit))
    return value


class QuentingProjectStore:
    """Atomic JSON-backed project registry with append-only metadata revisions."""

    SCHEMA_VERSION = 1

    def __init__(self, root_path):
        self.root_path = Path(root_path).expanduser()
        self.root_path.mkdir(parents=True, exist_ok=True)
        self.registry_path = self.root_path / "projects.json"
        self._lock = threading.RLock()
        if not self.registry_path.exists():
            self._write({
                "schema_version": self.SCHEMA_VERSION,
                "active_project_id": None,
                "projects": {},
            })
        self._read()

    def _read(self):
        try:
            data = json.loads(self.registry_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError("Quenting project registry is unreadable") from exc
        if not isinstance(data, dict) or data.get("schema_version") != self.SCHEMA_VERSION:
            raise ValueError("unsupported Quenting project registry schema")
        if not isinstance(data.get("projects"), dict):
            raise ValueError("Quenting project registry projects must be an object")
        active = data.get("active_project_id")
        if active is not None and active not in data["projects"]:
            raise ValueError("active project reference is invalid")
        return data

    def _write(self, data):
        payload = json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
        fd, temporary = tempfile.mkstemp(prefix=".projects-", suffix=".json", dir=str(self.root_path))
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
    def _public(project):
        return {key: value for key, value in project.items() if key != "history"}

    def list_projects(self):
        with self._lock:
            data = self._read()
            projects = sorted(data["projects"].values(), key=lambda item: (item["created_at"], item["project_id"]))
            return {
                "active_project_id": data["active_project_id"],
                "projects": [self._public(item) for item in projects],
            }

    def create_project(self, payload):
        if not isinstance(payload, dict):
            raise TypeError("project payload must be an object")
        allowed = {"name", "description", "workspace_type", "platform"}
        unknown = set(payload) - allowed
        if unknown:
            raise ValueError("unsupported project fields: " + ", ".join(sorted(unknown)))
        name = _clean_text(payload.get("name", ""), "name", required=True, limit=120)
        description = _clean_text(payload.get("description", ""), "description", limit=2000)
        workspace_type = payload.get("workspace_type", "general")
        if workspace_type not in PROJECT_TYPES:
            raise ValueError("workspace_type must be one of: " + ", ".join(sorted(PROJECT_TYPES)))
        platform = payload.get("platform")
        if platform is not None:
            platform = _clean_text(platform, "platform", required=True, limit=120)
        now = _timestamp()
        project_id = uuid.uuid4().hex
        project = {
            "project_id": project_id,
            "name": name,
            "description": description,
            "workspace_type": workspace_type,
            "platform": platform,
            "status": "active",
            "revision": 1,
            "created_at": now,
            "updated_at": now,
            "history": [{
                "revision": 1,
                "recorded_at": now,
                "action": "created",
                "snapshot": {
                    "name": name,
                    "description": description,
                    "workspace_type": workspace_type,
                    "platform": platform,
                    "status": "active",
                },
            }],
        }
        with self._lock:
            data = self._read()
            data["projects"][project_id] = project
            self._write(data)
        return self._public(project)

    def get_project(self, project_id):
        with self._lock:
            data = self._read()
            project = data["projects"].get(project_id)
            if project is None:
                raise QuentingProjectNotFoundError("Quenting project was not found")
            return self._public(project)

    def get_revisions(self, project_id):
        with self._lock:
            data = self._read()
            project = data["projects"].get(project_id)
            if project is None:
                raise QuentingProjectNotFoundError("Quenting project was not found")
            return {"project_id": project_id, "revisions": list(project["history"])}

    def _record(self, data, project, action):
        project["revision"] += 1
        project["updated_at"] = _timestamp()
        project["history"].append({
            "revision": project["revision"],
            "recorded_at": project["updated_at"],
            "action": action,
            "snapshot": {
                "name": project["name"],
                "description": project["description"],
                "workspace_type": project["workspace_type"],
                "platform": project["platform"],
                "status": project["status"],
            },
        })
        self._write(data)
        return self._public(project)

    def update_project(self, project_id, payload):
        if not isinstance(payload, dict):
            raise TypeError("project update must be an object")
        allowed = {"name", "description", "workspace_type", "platform"}
        unknown = set(payload) - allowed
        if unknown:
            raise ValueError("unsupported project fields: " + ", ".join(sorted(unknown)))
        if not payload:
            raise ValueError("provide at least one project field to update")
        with self._lock:
            data = self._read()
            project = data["projects"].get(project_id)
            if project is None:
                raise QuentingProjectNotFoundError("Quenting project was not found")
            if project["status"] == "archived":
                raise ValueError("archived projects cannot be edited")
            if "name" in payload:
                project["name"] = _clean_text(payload["name"], "name", required=True, limit=120)
            if "description" in payload:
                project["description"] = _clean_text(payload["description"], "description", limit=2000)
            if "workspace_type" in payload:
                if payload["workspace_type"] not in PROJECT_TYPES:
                    raise ValueError("unsupported workspace_type")
                project["workspace_type"] = payload["workspace_type"]
            if "platform" in payload:
                value = payload["platform"]
                project["platform"] = None if value is None else _clean_text(value, "platform", required=True, limit=120)
            return self._record(data, project, "updated")

    def activate_project(self, project_id):
        with self._lock:
            data = self._read()
            project = data["projects"].get(project_id)
            if project is None:
                raise QuentingProjectNotFoundError("Quenting project was not found")
            if project["status"] == "archived":
                raise ValueError("archived projects cannot be activated")
            data["active_project_id"] = project_id
            self._write(data)
            return {"active_project_id": project_id, "project": self._public(project)}

    def archive_project(self, project_id):
        with self._lock:
            data = self._read()
            project = data["projects"].get(project_id)
            if project is None:
                raise QuentingProjectNotFoundError("Quenting project was not found")
            if project["status"] == "archived":
                return self._public(project)
            project["status"] = "archived"
            if data["active_project_id"] == project_id:
                data["active_project_id"] = None
            return self._record(data, project, "archived")

    def restore_project(self, project_id):
        with self._lock:
            data = self._read()
            project = data["projects"].get(project_id)
            if project is None:
                raise QuentingProjectNotFoundError("Quenting project was not found")
            if project["status"] == "active":
                return self._public(project)
            project["status"] = "active"
            return self._record(data, project, "restored")
