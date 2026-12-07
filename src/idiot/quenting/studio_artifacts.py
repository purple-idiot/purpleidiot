"""Append-only project result/evidence storage for Quenting Studio."""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import tempfile
import threading
import uuid


_PROJECT_ID = re.compile(r"^[0-9a-f]{32}$")
_KINDS = frozenset({"simulation", "layout", "comparison", "diagnostic", "export"})


class QuentingArtifactNotFoundError(LookupError):
    """Raised when a project artifact cannot be found."""


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _canonical_payload(payload):
    if not isinstance(payload, dict):
        raise ValueError("artifact payload must be a JSON object")
    try:
        encoded = json.dumps(
            payload, sort_keys=True, separators=(",", ":"),
            ensure_ascii=False, allow_nan=False,
        )
        return json.loads(encoded), encoded
    except (TypeError, ValueError) as exc:
        raise ValueError("artifact payload must contain finite JSON-compatible values") from exc


def _metric_value(payload, path):
    current = payload
    for part in path.split("."):
        if not part or not isinstance(current, dict) or part not in current:
            raise ValueError("metric path was not found in both artifacts: " + path)
        current = current[part]
    if isinstance(current, bool) or not isinstance(current, (int, float)) or not math.isfinite(current):
        raise ValueError("metric path must resolve to a finite number: " + path)
    return float(current)


class QuentingArtifactStore:
    """Atomic local JSON store for immutable, digest-verified project artifacts."""

    SCHEMA_VERSION = 1

    def __init__(self, root_path):
        self.root_path = Path(root_path).expanduser()
        self.root_path.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()

    def _path(self, project_id):
        if not isinstance(project_id, str) or not _PROJECT_ID.fullmatch(project_id):
            raise ValueError("invalid Quenting project identifier")
        return self.root_path / (project_id + ".json")

    def _read(self, project_id):
        path = self._path(project_id)
        if not path.exists():
            return {"schema_version": self.SCHEMA_VERSION, "project_id": project_id, "artifacts": []}
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError("Quenting artifact ledger is unreadable") from exc
        if (
            not isinstance(data, dict)
            or data.get("schema_version") != self.SCHEMA_VERSION
            or data.get("project_id") != project_id
            or not isinstance(data.get("artifacts"), list)
        ):
            raise ValueError("unsupported or invalid Quenting artifact ledger")
        return data

    def _write(self, project_id, data):
        path = self._path(project_id)
        encoded = json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n"
        fd, temporary = tempfile.mkstemp(prefix=".artifacts-", suffix=".json", dir=str(self.root_path))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                stream.write(encoded)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, path)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)

    @staticmethod
    def _digest(payload_json):
        return hashlib.sha256(payload_json.encode("utf-8")).hexdigest()

    @staticmethod
    def _summary(record, integrity_verified):
        return {
            key: record[key]
            for key in (
                "artifact_id", "project_id", "sequence", "kind", "title",
                "created_at", "source", "evidence_class", "payload_sha256",
            )
        } | {"integrity_verified": integrity_verified}

    def append_artifact(self, project_id, *, kind, title, payload, source, evidence_class):
        if kind not in _KINDS:
            raise ValueError("unsupported artifact kind")
        if not isinstance(title, str) or not title.strip() or len(title.strip()) > 160:
            raise ValueError("artifact title is required and must be at most 160 characters")
        if not isinstance(source, str) or not source.strip() or len(source.strip()) > 160:
            raise ValueError("artifact source is required and must be at most 160 characters")
        if not isinstance(evidence_class, str) or not evidence_class.strip() or len(evidence_class.strip()) > 80:
            raise ValueError("evidence_class is required and must be at most 80 characters")
        normalized, payload_json = _canonical_payload(payload)
        digest = self._digest(payload_json)
        with self._lock:
            data = self._read(project_id)
            record = {
                "artifact_id": uuid.uuid4().hex,
                "project_id": project_id,
                "sequence": len(data["artifacts"]) + 1,
                "kind": kind,
                "title": title.strip(),
                "created_at": _now(),
                "source": source.strip(),
                "evidence_class": evidence_class.strip(),
                "payload_sha256": digest,
                "payload": normalized,
            }
            data["artifacts"].append(record)
            self._write(project_id, data)
            return self._summary(record, True)

    def list_artifacts(self, project_id):
        with self._lock:
            data = self._read(project_id)
            result = []
            for record in data["artifacts"]:
                _, encoded = _canonical_payload(record.get("payload"))
                result.append(self._summary(
                    record, self._digest(encoded) == record.get("payload_sha256")
                ))
            return {"project_id": project_id, "artifacts": result}

    def get_artifact(self, project_id, artifact_id):
        with self._lock:
            data = self._read(project_id)
            for record in data["artifacts"]:
                if record.get("artifact_id") == artifact_id:
                    _, encoded = _canonical_payload(record.get("payload"))
                    if self._digest(encoded) != record.get("payload_sha256"):
                        raise ValueError("artifact payload integrity check failed")
                    return json.loads(json.dumps(record))
        raise QuentingArtifactNotFoundError("Quenting project artifact was not found")

    def export_artifact(self, project_id, artifact_id):
        record = self.get_artifact(project_id, artifact_id)
        return json.dumps(record, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n"

    def compare_artifacts(self, project_id, baseline_id, candidate_id, metrics):
        if not isinstance(metrics, list) or not metrics:
            raise ValueError("at least one explicit metric comparison is required")
        baseline = self.get_artifact(project_id, baseline_id)
        candidate = self.get_artifact(project_id, candidate_id)
        comparisons = []
        for item in metrics:
            if not isinstance(item, dict):
                raise ValueError("each metric comparison must be an object")
            unknown = set(item) - {"name", "path", "direction", "unit"}
            if unknown:
                raise ValueError("unsupported metric fields: " + ", ".join(sorted(unknown)))
            name = item.get("name")
            path = item.get("path")
            direction = item.get("direction")
            unit = item.get("unit", "")
            if not isinstance(name, str) or not name.strip():
                raise ValueError("metric name is required")
            if not isinstance(path, str) or not path.strip():
                raise ValueError("metric path is required")
            if direction not in {"higher_is_better", "lower_is_better", "informational"}:
                raise ValueError("metric direction must be explicit")
            if not isinstance(unit, str):
                raise ValueError("metric unit must be a string")
            before = _metric_value(baseline["payload"], path)
            after = _metric_value(candidate["payload"], path)
            delta = after - before
            relative = None if before == 0 else (delta / abs(before)) * 100.0
            if direction == "informational":
                outcome = "informational"
            elif delta == 0:
                outcome = "unchanged"
            elif (delta > 0) == (direction == "higher_is_better"):
                outcome = "improved"
            else:
                outcome = "regressed"
            comparisons.append({
                "name": name.strip(),
                "path": path,
                "unit": unit,
                "direction": direction,
                "baseline": before,
                "candidate": after,
                "delta": delta,
                "relative_change_percent": relative,
                "outcome": outcome,
            })
        return self.append_artifact(
            project_id,
            kind="comparison",
            title="Benchmark comparison",
            source="quenting.studio.explicit_metric_comparison",
            evidence_class="derived_comparison",
            payload={
                "baseline_artifact_id": baseline_id,
                "candidate_artifact_id": candidate_id,
                "metrics": comparisons,
            },
        )
