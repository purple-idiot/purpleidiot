"""SQLite-backed durable storage and append-only audit for UEIF engineering loops.

The store is host-owned, namespace-scoped and deliberately does not persist provider
credentials or live adapter objects. It stores typed request envelopes and review
decisions as canonical JSON, with transactional updates and immutable iteration identity.
"""
import hashlib
import json
import sqlite3
import threading
from pathlib import Path

from ..eda import ArtifactRef, DesignRef, EDARequest
from .engineering_loop import (
    EngineeringAssessment, EngineeringFinding, EngineeringLoopRun,
    EngineeringLoopStep,
)


_SCHEMA_VERSION = "1.0"
_MAX_RUN_BYTES = 4 * 1024 * 1024


def _canonical(value):
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
        allow_nan=False,
    )


def _sha256(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _request_from_dict(value):
    if not isinstance(value, dict):
        raise ValueError("stored request must be an object")
    return EDARequest(
        request_id=value["request_id"],
        project_id=value["project_id"],
        design_ref=DesignRef(**value["design_ref"]),
        operation=value["operation"],
        input_artifacts=tuple(
            ArtifactRef(**item) for item in value.get("input_artifacts", [])
        ),
        options=value.get("options", {}),
        idempotency_key=value.get("idempotency_key"),
        schema_version=value.get("schema_version", "1.0"),
    )


def _assessment_from_dict(value):
    if value is None:
        return None
    if not isinstance(value, dict):
        raise ValueError("stored assessment must be an object")
    findings = tuple(
        EngineeringFinding(
            item["finding_id"], item["code"], item["severity"],
            item["message"], tuple(item.get("evidence_artifact_ids", [])),
        )
        for item in value.get("findings", [])
    )
    return EngineeringAssessment(
        value["assessment_id"], value["request_digest"], value["result_digest"],
        value["outcome"], value["summary"], findings,
    )


def _run_from_dict(value):
    if not isinstance(value, dict) or value.get("schema_version") != _SCHEMA_VERSION:
        raise ValueError("unsupported engineering-loop record schema")
    steps = []
    for item in value.get("steps", []):
        request = _request_from_dict(item["request"])
        steps.append(EngineeringLoopStep(
            iteration=item["iteration"],
            proposal_id=item["proposal_id"],
            adapter_id=item["adapter_id"],
            request=request,
            request_digest=item["request_digest"],
            action_policy_digest=item["action_policy_digest"],
            job_id=item.get("job_id", ""),
            state=item.get("state", "pending_approval"),
            approved_by=item.get("approved_by", ""),
            result_digest=item.get("result_digest", ""),
            assessment_digest=item.get("assessment_digest", ""),
            assessment_outcome=item.get("assessment_outcome", ""),
            assessment=_assessment_from_dict(item.get("assessment")),
        ))
    return EngineeringLoopRun(
        run_id=value["run_id"], project_id=value["project_id"],
        domain=value["domain"], policy_digest=value["policy_digest"],
        state=value["state"], created_at=value["created_at"],
        updated_at=value["updated_at"], steps=tuple(steps),
        stop_reason=value.get("stop_reason", ""),
    )


def _validate_update(previous, current):
    if (
        previous.run_id != current.run_id
        or previous.project_id != current.project_id
        or previous.domain != current.domain
        or previous.policy_digest != current.policy_digest
        or previous.created_at != current.created_at
    ):
        raise ValueError("engineering-loop identity fields cannot be changed")
    if len(current.steps) < len(previous.steps):
        raise ValueError("engineering-loop iteration history cannot be removed")
    for index, old in enumerate(previous.steps):
        new = current.steps[index]
        if (
            old.iteration != new.iteration
            or old.proposal_id != new.proposal_id
            or old.adapter_id != new.adapter_id
            or old.request_digest != new.request_digest
            or old.action_policy_digest != new.action_policy_digest
            or old.request.as_dict() != new.request.as_dict()
        ):
            raise ValueError("engineering-loop iteration identity and request are immutable")
        if old.approved_by and new.approved_by != old.approved_by:
            raise ValueError("recorded approval identity cannot be changed")
        if old.job_id and new.job_id != old.job_id:
            raise ValueError("recorded provider job identity cannot be changed")
        if old.assessment is not None and new.assessment != old.assessment:
            raise ValueError("recorded engineering assessments are immutable")
        if old.result_digest and new.result_digest != old.result_digest:
            raise ValueError("recorded provider result digests are immutable")
        if old.assessment_digest and new.assessment_digest != old.assessment_digest:
            raise ValueError("recorded assessment digests are immutable")
        allowed = {
            "pending_approval": ("pending_approval", "approved", "rejected", "stopped"),
            "approved": ("approved", "submitted", "stopped"),
            "submitted": ("submitted", "awaiting_assessment", "stopped"),
            "awaiting_assessment": ("awaiting_assessment", "assessed", "stopped"),
            "assessed": ("assessed",),
            "rejected": ("rejected",),
            "stopped": ("stopped",),
        }
        if new.state not in allowed[old.state]:
            raise ValueError("loop step state cannot move backwards or skip a gate")
    if current.updated_at < previous.updated_at:
        raise ValueError("engineering-loop timestamps cannot move backwards")


class SQLiteEngineeringLoopStore:
    """Durable store with atomic updates and append-only per-run audit events.

    A separate owner_id is required by the host to isolate local workspaces or users.
    The database path must be supplied by trusted host configuration, never a request.
    """

    def __init__(self, database_path, owner_id="studio-local", timeout=5.0):
        if not isinstance(owner_id, str) or not owner_id.strip() or len(owner_id) > 160:
            raise ValueError("owner_id must be a non-empty bounded string")
        if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or timeout <= 0:
            raise ValueError("timeout must be a positive number")
        self.owner_id = owner_id.strip()
        path = Path(database_path).expanduser()
        path.parent.mkdir(parents=True, exist_ok=True)
        self.database_path = path
        self._lock = threading.RLock()
        self._connection = sqlite3.connect(
            str(path), timeout=float(timeout), check_same_thread=False,
        )
        self._connection.row_factory = sqlite3.Row
        self._connection.execute("PRAGMA foreign_keys = ON")
        self._connection.execute("PRAGMA busy_timeout = {}".format(int(float(timeout) * 1000)))
        self._connection.execute("PRAGMA journal_mode = WAL")
        self._initialize()

    def _initialize(self):
        with self._lock:
            self._connection.executescript("""
                CREATE TABLE IF NOT EXISTS engineering_loop_meta (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS engineering_loop_runs (
                    owner_id TEXT NOT NULL,
                    run_id TEXT NOT NULL,
                    project_id TEXT NOT NULL,
                    state TEXT NOT NULL,
                    run_json TEXT NOT NULL,
                    run_digest TEXT NOT NULL,
                    version INTEGER NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    PRIMARY KEY (owner_id, run_id)
                );
                CREATE INDEX IF NOT EXISTS engineering_loop_project_idx
                    ON engineering_loop_runs(owner_id, project_id, updated_at);
                CREATE TABLE IF NOT EXISTS engineering_loop_events (
                    owner_id TEXT NOT NULL,
                    run_id TEXT NOT NULL,
                    sequence INTEGER NOT NULL,
                    event_type TEXT NOT NULL,
                    occurred_at TEXT NOT NULL,
                    state TEXT NOT NULL,
                    run_digest TEXT NOT NULL,
                    summary_json TEXT NOT NULL,
                    PRIMARY KEY (owner_id, run_id, sequence),
                    FOREIGN KEY (owner_id, run_id)
                        REFERENCES engineering_loop_runs(owner_id, run_id)
                );
                CREATE TRIGGER IF NOT EXISTS engineering_loop_events_no_update
                    BEFORE UPDATE ON engineering_loop_events
                    BEGIN SELECT RAISE(ABORT, 'engineering-loop audit events are append-only'); END;
                CREATE TRIGGER IF NOT EXISTS engineering_loop_events_no_delete
                    BEFORE DELETE ON engineering_loop_events
                    BEGIN SELECT RAISE(ABORT, 'engineering-loop audit events are append-only'); END;
            """)
            row = self._connection.execute(
                "SELECT value FROM engineering_loop_meta WHERE key='schema_version'"
            ).fetchone()
            if row is None:
                self._connection.execute(
                    "INSERT INTO engineering_loop_meta(key, value) VALUES('schema_version', ?)",
                    (_SCHEMA_VERSION,),
                )
                self._connection.commit()
            elif row["value"] != _SCHEMA_VERSION:
                raise ValueError("unsupported SQLite engineering-loop store schema")

    def _render(self, run):
        value = run.as_dict()
        value["schema_version"] = _SCHEMA_VERSION
        rendered = _canonical(value)
        if len(rendered.encode("utf-8")) > _MAX_RUN_BYTES:
            raise ValueError("engineering-loop record exceeds the 4 MiB storage limit")
        return rendered, _sha256(rendered)

    def _decode(self, row):
        rendered = row["run_json"]
        if _sha256(rendered) != row["run_digest"]:
            raise ValueError("stored engineering-loop record failed integrity verification")
        try:
            value = json.loads(rendered)
        except (TypeError, ValueError) as exc:
            raise ValueError("stored engineering-loop record is unreadable") from exc
        run = _run_from_dict(value)
        if run.run_id != row["run_id"] or run.project_id != row["project_id"] or run.state != row["state"]:
            raise ValueError("stored engineering-loop identity index is inconsistent")
        return run

    def create(self, run):
        if not isinstance(run, EngineeringLoopRun):
            raise TypeError("run must be an EngineeringLoopRun")
        rendered, digest = self._render(run)
        summary = _canonical({
            "iteration_count": len(run.steps),
            "event": "run_created",
            "policy_digest": run.policy_digest,
        })
        with self._lock:
            self._connection.execute("BEGIN IMMEDIATE")
            try:
                self._connection.execute("""
                    INSERT INTO engineering_loop_runs (
                        owner_id, run_id, project_id, state, run_json, run_digest,
                        version, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, 1, ?, ?)
                """, (
                    self.owner_id, run.run_id, run.project_id, run.state,
                    rendered, digest, run.created_at, run.updated_at,
                ))
                self._connection.execute("""
                    INSERT INTO engineering_loop_events (
                        owner_id, run_id, sequence, event_type, occurred_at,
                        state, run_digest, summary_json
                    ) VALUES (?, ?, 1, 'run_created', ?, ?, ?, ?)
                """, (self.owner_id, run.run_id, run.updated_at, run.state, digest, summary))
                self._connection.commit()
            except sqlite3.IntegrityError as exc:
                self._connection.rollback()
                raise ValueError("run_id is already stored for this owner") from exc
            except Exception:
                self._connection.rollback()
                raise
        return run

    def get(self, run_id):
        if not isinstance(run_id, str) or not run_id.strip():
            raise ValueError("run_id must be a non-empty string")
        with self._lock:
            row = self._connection.execute("""
                SELECT * FROM engineering_loop_runs
                WHERE owner_id = ? AND run_id = ?
            """, (self.owner_id, run_id.strip())).fetchone()
        if row is None:
            raise KeyError(run_id)
        return self._decode(row)

    def list(self, project_id=None, limit=100):
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 500:
            raise ValueError("limit must be between 1 and 500")
        query = """
            SELECT * FROM engineering_loop_runs WHERE owner_id = ?
        """
        values = [self.owner_id]
        if project_id is not None:
            if not isinstance(project_id, str) or not project_id.strip():
                raise ValueError("project_id must be a non-empty string")
            query += " AND project_id = ?"
            values.append(project_id.strip())
        query += " ORDER BY updated_at DESC, run_id LIMIT ?"
        values.append(limit)
        with self._lock:
            rows = self._connection.execute(query, values).fetchall()
        return [self._decode(row) for row in rows]

    def update(self, run):
        if not isinstance(run, EngineeringLoopRun):
            raise TypeError("run must be an EngineeringLoopRun")
        rendered, digest = self._render(run)
        with self._lock:
            self._connection.execute("BEGIN IMMEDIATE")
            try:
                row = self._connection.execute("""
                    SELECT * FROM engineering_loop_runs
                    WHERE owner_id = ? AND run_id = ?
                """, (self.owner_id, run.run_id)).fetchone()
                if row is None:
                    raise KeyError(run.run_id)
                previous = self._decode(row)
                _validate_update(previous, run)
                if row["run_digest"] == digest:
                    self._connection.commit()
                    return run
                version = row["version"] + 1
                cursor = self._connection.execute("""
                    UPDATE engineering_loop_runs
                    SET state = ?, run_json = ?, run_digest = ?, version = ?, updated_at = ?
                    WHERE owner_id = ? AND run_id = ? AND version = ?
                """, (
                    run.state, rendered, digest, version, run.updated_at,
                    self.owner_id, run.run_id, row["version"],
                ))
                if cursor.rowcount != 1:
                    raise ValueError("engineering-loop record changed concurrently; reload before retrying")
                summary = _canonical({
                    "iteration_count": len(run.steps),
                    "previous_state": previous.state,
                    "new_state": run.state,
                    "previous_digest": row["run_digest"],
                    "run_digest": digest,
                    "version": version,
                })
                sequence = self._connection.execute("""
                    SELECT COALESCE(MAX(sequence), 0) + 1
                    FROM engineering_loop_events
                    WHERE owner_id = ? AND run_id = ?
                """, (self.owner_id, run.run_id)).fetchone()[0]
                self._connection.execute("""
                    INSERT INTO engineering_loop_events (
                        owner_id, run_id, sequence, event_type, occurred_at,
                        state, run_digest, summary_json
                    ) VALUES (?, ?, ?, 'run_updated', ?, ?, ?, ?)
                """, (
                    self.owner_id, run.run_id, sequence, run.updated_at,
                    run.state, digest, summary,
                ))
                self._connection.commit()
            except Exception:
                self._connection.rollback()
                raise
        return run

    def events(self, run_id):
        if not isinstance(run_id, str) or not run_id.strip():
            raise ValueError("run_id must be a non-empty string")
        with self._lock:
            exists = self._connection.execute("""
                SELECT 1 FROM engineering_loop_runs
                WHERE owner_id = ? AND run_id = ?
            """, (self.owner_id, run_id.strip())).fetchone()
            if exists is None:
                raise KeyError(run_id)
            rows = self._connection.execute("""
                SELECT sequence, event_type, occurred_at, state, run_digest, summary_json
                FROM engineering_loop_events
                WHERE owner_id = ? AND run_id = ? ORDER BY sequence
            """, (self.owner_id, run_id.strip())).fetchall()
        return [{
            "sequence": row["sequence"], "event_type": row["event_type"],
            "occurred_at": row["occurred_at"], "state": row["state"],
            "run_digest": row["run_digest"], "summary": json.loads(row["summary_json"]),
        } for row in rows]

    def close(self):
        with self._lock:
            self._connection.close()


__all__ = ["SQLiteEngineeringLoopStore"]
