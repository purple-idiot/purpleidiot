"""Q11.3 project-scoped immutable results and evidence records.

The store archives caller-supplied JSON snapshots. It does not execute simulations,
claim measured hardware provenance, or infer evidence classifications.
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import tempfile
import threading
import uuid

RESULTS_SCHEMA_VERSION = "1.0"
ARTIFACT_TYPES = frozenset({
    "simulation_result", "diagnostic", "benchmark_comparison",
    "evidence_bundle", "engineering_case", "design_proposal", "chip_specification", "physical_layout", "pdk_manifest", "gdsii_export", "klayout_readback", "drc_run", "pre_foundry_package", "physics_analysis", "physics_optimization", "other",
})
EVIDENCE_CLASSIFICATIONS = frozenset({
    "simulated", "user_measurement", "hardware_observation",
    "reference_data", "software_validation", "engineering_record",
})
_MAX_DATA_BYTES = 2 * 1024 * 1024


class QuentingResultNotFoundError(LookupError):
    """Raised when a project result artifact does not exist."""


def _timestamp():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _canonical(value):
    try:
        return json.dumps(value, sort_keys=True, separators=(",", ":"),
                          ensure_ascii=False, allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise ValueError("result artifact values must be finite JSON data") from exc


def _text(value, field, *, required=False, limit=240):
    if not isinstance(value, str):
        raise ValueError("{} must be a string".format(field))
    value = value.strip()
    if required and not value:
        raise ValueError("{} is required".format(field))
    if len(value) > limit:
        raise ValueError("{} must be at most {} characters".format(field, limit))
    return value


class QuentingResultStore:
    """Atomic local JSON store for append-only, project-scoped evidence artifacts."""

    def __init__(self, root_path, project_store):
        self.root_path = Path(root_path).expanduser()
        self.root_path.mkdir(parents=True, exist_ok=True)
        self.registry_path = self.root_path / "results.json"
        self.project_store = project_store
        self._lock = threading.RLock()
        if not self.registry_path.exists():
            self._write({"schema_version": RESULTS_SCHEMA_VERSION, "artifacts": {}})
        self._read()

    def _read(self):
        try:
            data = json.loads(self.registry_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError("Quenting results registry is unreadable") from exc
        if (not isinstance(data, dict)
                or data.get("schema_version") != RESULTS_SCHEMA_VERSION
                or not isinstance(data.get("artifacts"), dict)):
            raise ValueError("unsupported Quenting results registry schema")
        return data

    def _write(self, data):
        payload = json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
        fd, temporary = tempfile.mkstemp(prefix=".results-", suffix=".json", dir=str(self.root_path))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, self.registry_path)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)

    def create_artifact(self, project_id, payload):
        if not isinstance(payload, dict):
            raise TypeError("result artifact payload must be an object")
        allowed = {"title", "artifact_type", "classification", "summary", "data", "provenance"}
        unknown = set(payload) - allowed
        if unknown:
            raise ValueError("unsupported result artifact fields: " + ", ".join(sorted(unknown)))
        project = self.project_store.get_project(project_id)
        if project["status"] == "archived":
            raise ValueError("cannot add result artifacts to an archived project")
        title = _text(payload.get("title", ""), "title", required=True, limit=160)
        artifact_type = payload.get("artifact_type", "other")
        if artifact_type not in ARTIFACT_TYPES:
            raise ValueError("artifact_type must be one of: " + ", ".join(sorted(ARTIFACT_TYPES)))
        classification = payload.get("classification")
        if classification not in EVIDENCE_CLASSIFICATIONS:
            raise ValueError("classification must be explicitly selected from: " +
                             ", ".join(sorted(EVIDENCE_CLASSIFICATIONS)))
        summary = _text(payload.get("summary", ""), "summary", limit=4000)
        data = payload.get("data")
        provenance = payload.get("provenance", {})
        if not isinstance(data, dict):
            raise ValueError("data must be a JSON object")
        if not isinstance(provenance, dict):
            raise ValueError("provenance must be a JSON object")
        data_json = _canonical(data)
        provenance_json = _canonical(provenance)
        if len(data_json.encode("utf-8")) + len(provenance_json.encode("utf-8")) > _MAX_DATA_BYTES:
            raise ValueError("result artifact data and provenance exceed 2 MiB")
        artifact_id = uuid.uuid4().hex
        artifact = {
            "schema_version": RESULTS_SCHEMA_VERSION,
            "artifact_id": artifact_id,
            "project_id": project_id,
            "project_name": project["name"],
            "title": title,
            "artifact_type": artifact_type,
            "classification": classification,
            "summary": summary,
            "created_at": _timestamp(),
            "data": json.loads(data_json),
            "provenance": json.loads(provenance_json),
        }
        artifact["content_digest"] = hashlib.sha256(_canonical(artifact).encode("utf-8")).hexdigest()
        with self._lock:
            registry = self._read()
            registry["artifacts"][artifact_id] = artifact
            self._write(registry)
        return json.loads(_canonical(artifact))

    def list_artifacts(self, project_id):
        self.project_store.get_project(project_id)
        with self._lock:
            registry = self._read()
            items = [item for item in registry["artifacts"].values()
                     if item["project_id"] == project_id]
        items.sort(key=lambda item: (item["created_at"], item["artifact_id"]), reverse=True)
        return {"project_id": project_id, "artifacts": [
            {key: value for key, value in item.items() if key not in {"data", "provenance"}}
            for item in items
        ]}

    def get_artifact(self, artifact_id):
        with self._lock:
            item = self._read()["artifacts"].get(artifact_id)
        if item is None:
            raise QuentingResultNotFoundError("Quenting result artifact was not found")
        actual = hashlib.sha256(_canonical({
            key: value for key, value in item.items() if key != "content_digest"
        }).encode("utf-8")).hexdigest()
        if actual != item.get("content_digest"):
            raise ValueError("Quenting result artifact digest mismatch")
        return json.loads(_canonical(item))

    def export_project(self, project_id):
        project = self.project_store.get_project(project_id)
        with self._lock:
            registry = self._read()
            artifacts = [json.loads(_canonical(item))
                         for item in registry["artifacts"].values()
                         if item["project_id"] == project_id]
        artifacts.sort(key=lambda item: (item["created_at"], item["artifact_id"]))
        payload = {
            "schema_version": RESULTS_SCHEMA_VERSION,
            "project": {
                "project_id": project["project_id"],
                "name": project["name"],
                "workspace_type": project["workspace_type"],
                "revision": project["revision"],
            },
            "artifact_count": len(artifacts),
            "artifacts": artifacts,
        }
        payload["content_digest"] = hashlib.sha256(_canonical(payload).encode("utf-8")).hexdigest()
        return payload
