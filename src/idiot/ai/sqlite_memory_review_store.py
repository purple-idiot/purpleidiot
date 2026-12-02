"""SQLite-backed, owner/workspace-scoped memory review queue and audit log."""

import json
import math
import os
import sqlite3
import threading
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from .memory import MemorySnapshotChangedError, _validate_scope_value
from .memory_intelligence import (
    MemoryAssessment,
    MemoryCandidate,
    MemoryDecision,
)
from .memory_review import MemoryReviewItem


_REVIEW_STATES = frozenset(("pending", "approved", "rejected", "deferred", "expired", "stale", "committed"))


def _now():
    return datetime.now(timezone.utc).isoformat()


def _dump(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _item_payload(item):
    return _dump(item.to_dict())


def _item_from_payload(payload):
    value = json.loads(payload)
    candidate_data = value["candidate"]
    assessment_data = value["assessment"]
    candidate = MemoryCandidate(
        content=candidate_data["content"],
        proposed_kind=candidate_data["proposed_kind"],
        source_ref=candidate_data["source_ref"],
        confidence=candidate_data["confidence"],
        rationale=candidate_data["rationale"],
        candidate_id=candidate_data["candidate_id"],
        fact_key=candidate_data["fact_key"],
        sensitivity=candidate_data["sensitivity"],
        metadata=candidate_data["metadata"],
        evidence=candidate_data["evidence"],
    )
    assessment = MemoryAssessment(
        candidate_id=candidate.candidate_id,
        status=assessment_data["status"],
        duplicate_of=tuple(assessment_data["duplicate_of"]),
        conflicts_with=tuple(assessment_data["conflicts_with"]),
        confidence=assessment_data["confidence"],
        explanation=assessment_data["explanation"],
        candidate_fingerprint=assessment_data["candidate_fingerprint"],
        memory_snapshot=assessment_data["memory_snapshot"],
    )
    return MemoryReviewItem(candidate, assessment)


def _decision_payload(decision):
    return _dump({
        "candidate_id": decision.candidate_id,
        "action": decision.action,
        "reviewer": decision.reviewer,
        "reason": decision.reason,
        "override_review": decision.override_review,
        "candidate_fingerprint": decision.candidate_fingerprint,
        "memory_snapshot": decision.memory_snapshot,
    })


def _decision_from_payload(payload):
    if payload is None:
        return None
    return MemoryDecision(**json.loads(payload))


@dataclass(frozen=True)
class MemoryReviewEvent:
    """One immutable event in a review item's audit history."""

    event_type: str
    occurred_at: str
    reviewer: str = None
    action: str = None
    reason: str = None


@dataclass(frozen=True)
class MemoryReviewRecord:
    """Persisted review item, current state, decision, and append-only history."""

    review_id: str
    item: MemoryReviewItem
    status: str
    decision: object
    created_at: str
    updated_at: str
    events: tuple
    expires_at: str = None
    memory_id: str = None


class SQLiteMemoryReviewStore:
    """Durable review queue and recoverable commit coordinator.

    The store does not authenticate reviewers. Hosts must derive scope and
    reviewer identity from trusted authorization context. Its commit method
    uses a deterministic memory ID so interrupted commits can be retried.
    """

    def __init__(self, path, *, owner_id, namespace, pending_ttl_seconds=2592000, timeout=5.0):
        if not isinstance(path, (str, os.PathLike)) or not os.fspath(path).strip():
            raise ValueError("path must be a non-empty filesystem path")
        _validate_scope_value(owner_id, "owner_id")
        _validate_scope_value(namespace, "namespace")
        if isinstance(timeout, bool) or not isinstance(timeout, (int, float)):
            raise ValueError("timeout must be a non-negative finite number")
        if not math.isfinite(float(timeout)) or timeout < 0:
            raise ValueError("timeout must be a non-negative finite number")
        if pending_ttl_seconds is not None:
            if isinstance(pending_ttl_seconds, bool) or not isinstance(
                pending_ttl_seconds, (int, float)
            ):
                raise ValueError(
                    "pending_ttl_seconds must be None or a non-negative finite number"
                )
            try:
                pending_ttl_seconds = float(pending_ttl_seconds)
                if not math.isfinite(pending_ttl_seconds) or pending_ttl_seconds < 0:
                    raise ValueError
                timedelta(seconds=pending_ttl_seconds)
            except (OverflowError, TypeError, ValueError):
                raise ValueError(
                    "pending_ttl_seconds must be None or a non-negative finite number"
                )
        self.pending_ttl_seconds = pending_ttl_seconds
        self.path = os.fspath(path)
        self.owner_id = owner_id
        self.namespace = namespace
        self._lock = threading.RLock()
        self._closed = False
        self._connection = sqlite3.connect(
            self.path, timeout=float(timeout), check_same_thread=False
        )
        self._connection.execute("""
            CREATE TABLE IF NOT EXISTS idiot_memory_reviews (
                namespace TEXT NOT NULL,
                owner_id TEXT NOT NULL,
                review_id TEXT NOT NULL,
                candidate_id TEXT NOT NULL,
                item_json TEXT NOT NULL,
                status TEXT NOT NULL,
                decision_json TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                memory_id TEXT,
                PRIMARY KEY (namespace, owner_id, review_id)
            )
        """)
        columns = {
            row[1] for row in self._connection.execute(
                "PRAGMA table_info(idiot_memory_reviews)"
            ).fetchall()
        }
        if "expires_at" not in columns:
            self._connection.execute(
                "ALTER TABLE idiot_memory_reviews ADD COLUMN expires_at TEXT"
            )
        if "memory_id" not in columns:
            self._connection.execute(
                "ALTER TABLE idiot_memory_reviews ADD COLUMN memory_id TEXT"
            )
        self._connection.execute("""
            CREATE INDEX IF NOT EXISTS idiot_memory_reviews_queue
            ON idiot_memory_reviews (namespace, owner_id, status, created_at)
        """)
        self._connection.execute("""
            CREATE INDEX IF NOT EXISTS idiot_memory_reviews_expiry
            ON idiot_memory_reviews (namespace, owner_id, status, expires_at)
        """)
        self._connection.execute("""
            CREATE TABLE IF NOT EXISTS idiot_memory_review_events (
                namespace TEXT NOT NULL,
                owner_id TEXT NOT NULL,
                review_id TEXT NOT NULL,
                sequence INTEGER NOT NULL,
                event_type TEXT NOT NULL,
                occurred_at TEXT NOT NULL,
                reviewer TEXT,
                action TEXT,
                reason TEXT,
                PRIMARY KEY (namespace, owner_id, review_id, sequence)
            )
        """)
        self._connection.commit()

    def _ensure_open(self):
        if self._closed:
            raise RuntimeError("SQLiteMemoryReviewStore is closed")

    def _record(self, review_id):
        row = self._connection.execute("""
            SELECT review_id, item_json, status, decision_json, created_at, updated_at,
                   expires_at, memory_id
            FROM idiot_memory_reviews
            WHERE namespace = ? AND owner_id = ? AND review_id = ?
        """, (self.namespace, self.owner_id, review_id)).fetchone()
        if row is None:
            return None
        events = self._connection.execute("""
            SELECT event_type, occurred_at, reviewer, action, reason
            FROM idiot_memory_review_events
            WHERE namespace = ? AND owner_id = ? AND review_id = ?
            ORDER BY sequence
        """, (self.namespace, self.owner_id, review_id)).fetchall()
        return MemoryReviewRecord(
            review_id=row[0],
            item=_item_from_payload(row[1]),
            status=row[2],
            decision=_decision_from_payload(row[3]),
            created_at=row[4],
            updated_at=row[5],
            expires_at=row[6],
            memory_id=row[7],
            events=tuple(MemoryReviewEvent(*event) for event in events),
        )

    def enqueue(self, item):
        """Persist a proposal as pending and return its stable review record."""
        if not isinstance(item, MemoryReviewItem):
            raise TypeError("item must be a MemoryReviewItem")
        review_id = uuid.uuid4().hex
        timestamp = _now()
        expires_at = None
        if self.pending_ttl_seconds is not None:
            expires_at = (
                datetime.fromisoformat(timestamp)
                + timedelta(seconds=self.pending_ttl_seconds)
            ).isoformat()
        payload = _item_payload(item)
        with self._lock:
            self._ensure_open()
            self._connection.execute("BEGIN IMMEDIATE")
            try:
                self._connection.execute("""
                    INSERT INTO idiot_memory_reviews (
                        namespace, owner_id, review_id, candidate_id, item_json,
                        status, decision_json, created_at, updated_at, expires_at
                    ) VALUES (?, ?, ?, ?, ?, 'pending', NULL, ?, ?, ?)
                """, (
                    self.namespace, self.owner_id, review_id,
                    item.candidate_id, payload, timestamp, timestamp, expires_at,
                ))
                self._connection.execute("""
                    INSERT INTO idiot_memory_review_events (
                        namespace, owner_id, review_id, sequence, event_type, occurred_at
                    ) VALUES (?, ?, ?, 1, 'enqueued', ?)
                """, (self.namespace, self.owner_id, review_id, timestamp))
                self._connection.commit()
            except Exception:
                self._connection.rollback()
                raise
            return self._record(review_id)

    def _expire_pending_locked(self, timestamp):
        rows = self._connection.execute("""
            SELECT review_id FROM idiot_memory_reviews
            WHERE namespace = ? AND owner_id = ? AND status = 'pending'
              AND expires_at IS NOT NULL AND expires_at <= ?
            ORDER BY expires_at, review_id
        """, (self.namespace, self.owner_id, timestamp)).fetchall()
        if not rows:
            return 0
        self._connection.execute("BEGIN IMMEDIATE")
        expired = 0
        try:
            for (review_id,) in rows:
                cursor = self._connection.execute("""
                    UPDATE idiot_memory_reviews
                    SET status = 'expired', updated_at = ?
                    WHERE namespace = ? AND owner_id = ? AND review_id = ?
                      AND status = 'pending' AND expires_at <= ?
                """, (timestamp, self.namespace, self.owner_id, review_id, timestamp))
                if cursor.rowcount != 1:
                    continue
                sequence = self._connection.execute("""
                    SELECT COALESCE(MAX(sequence), 0) + 1
                    FROM idiot_memory_review_events
                    WHERE namespace = ? AND owner_id = ? AND review_id = ?
                """, (self.namespace, self.owner_id, review_id)).fetchone()[0]
                self._connection.execute("""
                    INSERT INTO idiot_memory_review_events (
                        namespace, owner_id, review_id, sequence, event_type, occurred_at
                    ) VALUES (?, ?, ?, ?, 'expired', ?)
                """, (self.namespace, self.owner_id, review_id, sequence, timestamp))
                expired += 1
            self._connection.commit()
        except Exception:
            self._connection.rollback()
            raise
        return expired

    def expire_pending(self, *, now=None):
        """Expire overdue pending items without deleting their audit history."""
        if now is None:
            timestamp = _now()
        elif isinstance(now, datetime):
            if now.tzinfo is None or now.utcoffset() is None:
                raise ValueError("now must be timezone-aware")
            timestamp = now.astimezone(timezone.utc).isoformat()
        else:
            raise TypeError("now must be a timezone-aware datetime or None")
        with self._lock:
            self._ensure_open()
            return self._expire_pending_locked(timestamp)

    def get(self, review_id):
        _validate_scope_value(review_id, "review_id")
        with self._lock:
            self._ensure_open()
            self._expire_pending_locked(_now())
            return self._record(review_id)

    def list(self, *, status=None, limit=100):
        if status is not None and (
            not isinstance(status, str) or status not in _REVIEW_STATES
        ):
            raise ValueError("unsupported review status")
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise ValueError("limit must be a positive integer")
        sql = """
            SELECT review_id FROM idiot_memory_reviews
            WHERE namespace = ? AND owner_id = ?
        """
        params = [self.namespace, self.owner_id]
        if status is not None:
            sql += " AND status = ?"
            params.append(status)
        sql += " ORDER BY created_at, review_id LIMIT ?"
        params.append(limit)
        with self._lock:
            self._ensure_open()
            self._expire_pending_locked(_now())
            ids = [row[0] for row in self._connection.execute(sql, params).fetchall()]
            return tuple(self._record(review_id) for review_id in ids)

    def decide(self, review_id, decision):
        """Atomically record one decision; terminal decisions cannot be replayed."""
        _validate_scope_value(review_id, "review_id")
        if not isinstance(decision, MemoryDecision):
            raise TypeError("decision must be a MemoryDecision")
        timestamp = _now()
        with self._lock:
            self._ensure_open()
            self._connection.execute("BEGIN IMMEDIATE")
            try:
                row = self._connection.execute("""
                    SELECT candidate_id, item_json, status, expires_at
                    FROM idiot_memory_reviews
                    WHERE namespace = ? AND owner_id = ? AND review_id = ?
                """, (self.namespace, self.owner_id, review_id)).fetchone()
                if row is None:
                    raise KeyError("review item was not found in this scope")
                item = _item_from_payload(row[1])
                if row[2] == "pending" and row[3] is not None and row[3] <= timestamp:
                    self._connection.execute("""
                        UPDATE idiot_memory_reviews SET status = 'expired', updated_at = ?
                        WHERE namespace = ? AND owner_id = ? AND review_id = ?
                          AND status = 'pending'
                    """, (timestamp, self.namespace, self.owner_id, review_id))
                    sequence = self._connection.execute("""
                        SELECT COALESCE(MAX(sequence), 0) + 1
                        FROM idiot_memory_review_events
                        WHERE namespace = ? AND owner_id = ? AND review_id = ?
                    """, (self.namespace, self.owner_id, review_id)).fetchone()[0]
                    self._connection.execute("""
                        INSERT INTO idiot_memory_review_events (
                            namespace, owner_id, review_id, sequence, event_type, occurred_at
                        ) VALUES (?, ?, ?, ?, 'expired', ?)
                    """, (self.namespace, self.owner_id, review_id, sequence, timestamp))
                    self._connection.commit()
                    raise ValueError("review item has expired and must be reassessed")
                if row[2] == "expired":
                    raise ValueError("review item has expired and must be reassessed")
                if row[2] != "pending":
                    raise ValueError("review item already has a terminal decision")
                if decision.candidate_id != item.candidate_id:
                    raise ValueError("decision does not belong to this review item")
                if decision.candidate_fingerprint != item.assessment.candidate_fingerprint:
                    raise ValueError("decision does not match the reviewed candidate")
                if decision.memory_snapshot != item.assessment.memory_snapshot:
                    raise ValueError("decision does not match the reviewed memory snapshot")
                if decision.action == "approve" and item.assessment.status == "duplicate":
                    raise ValueError("duplicate candidates cannot be approved")
                if decision.action == "approve" and item.assessment.status != "ready":
                    if not decision.override_review or not decision.reason:
                        raise ValueError(
                            "non-ready candidates require an explicit review override and reason"
                        )
                status = {
                    "approve": "approved",
                    "reject": "rejected",
                    "defer": "deferred",
                }[decision.action]
                cursor = self._connection.execute("""
                    UPDATE idiot_memory_reviews
                    SET status = ?, decision_json = ?, updated_at = ?
                    WHERE namespace = ? AND owner_id = ? AND review_id = ?
                      AND status = 'pending'
                """, (
                    status, _decision_payload(decision), timestamp,
                    self.namespace, self.owner_id, review_id,
                ))
                if cursor.rowcount != 1:
                    raise ValueError("review item changed before decision was recorded")
                sequence = self._connection.execute("""
                    SELECT COALESCE(MAX(sequence), 0) + 1
                    FROM idiot_memory_review_events
                    WHERE namespace = ? AND owner_id = ? AND review_id = ?
                """, (self.namespace, self.owner_id, review_id)).fetchone()[0]
                self._connection.execute("""
                    INSERT INTO idiot_memory_review_events (
                        namespace, owner_id, review_id, sequence, event_type,
                        occurred_at, reviewer, action, reason
                    ) VALUES (?, ?, ?, ?, 'decision_recorded', ?, ?, ?, ?)
                """, (
                    self.namespace, self.owner_id, review_id, sequence,
                    timestamp, decision.reviewer, decision.action, decision.reason,
                ))
                self._connection.commit()
            except Exception:
                self._connection.rollback()
                raise
            return self._record(review_id)

    def _append_event_locked(
        self, review_id, event_type, timestamp, *,
        reviewer=None, action=None, reason=None
    ):
        sequence = self._connection.execute("""
            SELECT COALESCE(MAX(sequence), 0) + 1
            FROM idiot_memory_review_events
            WHERE namespace = ? AND owner_id = ? AND review_id = ?
        """, (self.namespace, self.owner_id, review_id)).fetchone()[0]
        self._connection.execute("""
            INSERT INTO idiot_memory_review_events (
                namespace, owner_id, review_id, sequence, event_type,
                occurred_at, reviewer, action, reason
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            self.namespace, self.owner_id, review_id, sequence,
            event_type, timestamp, reviewer, action, reason,
        ))

    def _mark_stale(self, review_id, reason):
        timestamp = _now()
        with self._lock:
            self._ensure_open()
            self._connection.execute("BEGIN IMMEDIATE")
            try:
                row = self._connection.execute("SELECT decision_json FROM idiot_memory_reviews WHERE namespace = ? AND owner_id = ? AND review_id = ? AND status = 'approved'", (self.namespace, self.owner_id, review_id)).fetchone()
                if row is not None:
                    self._connection.execute("UPDATE idiot_memory_reviews SET status = 'stale', updated_at = ? WHERE namespace = ? AND owner_id = ? AND review_id = ? AND status = 'approved'", (timestamp, self.namespace, self.owner_id, review_id))
                    decision = _decision_from_payload(row[0])
                    self._append_event_locked(review_id, "assessment_stale", timestamp, reviewer=decision.reviewer, action="approve", reason=reason)
                self._connection.commit()
            except Exception:
                self._connection.rollback()
                raise
            return self._record(review_id)

    def _mark_committed(self, review_id, memory_id):
        timestamp = _now()
        with self._lock:
            self._ensure_open()
            self._connection.execute("BEGIN IMMEDIATE")
            try:
                row = self._connection.execute("SELECT status, memory_id, decision_json FROM idiot_memory_reviews WHERE namespace = ? AND owner_id = ? AND review_id = ?", (self.namespace, self.owner_id, review_id)).fetchone()
                if row is None:
                    raise KeyError("review item was not found in this scope")
                if row[0] == "committed":
                    if row[1] != memory_id:
                        raise ValueError("review item was committed with a different memory ID")
                    self._connection.commit()
                    return self._record(review_id)
                if row[0] != "approved":
                    raise ValueError("only approved review items can be marked committed")
                self._connection.execute("UPDATE idiot_memory_reviews SET status = 'committed', memory_id = ?, updated_at = ? WHERE namespace = ? AND owner_id = ? AND review_id = ? AND status = 'approved'", (memory_id, timestamp, self.namespace, self.owner_id, review_id))
                decision = _decision_from_payload(row[2])
                self._append_event_locked(review_id, "memory_committed", timestamp, reviewer=decision.reviewer, action="approve", reason="Persisted as memory {}".format(memory_id))
                self._connection.commit()
            except Exception:
                self._connection.rollback()
                raise
            return self._record(review_id)

    def commit(
        self, review_id, review_service, memory_service, *,
        allow_personal=False, allow_sensitive=False
    ):
        """Commit an approved item using a deterministic, retry-safe memory ID."""
        _validate_scope_value(review_id, "review_id")
        if (
            getattr(memory_service, "owner_id", None) != self.owner_id
            or getattr(memory_service, "namespace", None) != self.namespace
        ):
            raise ValueError(
                "memory service scope must match the review store owner and namespace"
            )
        record = self.get(review_id)
        if record is None:
            raise KeyError("review item was not found in this scope")
        memory_id = "review:" + review_id
        if record.status == "committed":
            if record.memory_id != memory_id:
                raise ValueError("committed review record has an invalid memory ID")
            saved = memory_service.get(memory_id)
            if saved is None:
                raise RuntimeError(
                    "review is committed but its memory is no longer active"
                )
            return saved
        if record.status != "approved" or record.decision is None:
            raise ValueError("only approved review items can be committed")
        try:
            saved = review_service.commit(
                record.item, record.decision, memory_service,
                allow_personal=allow_personal,
                allow_sensitive=allow_sensitive,
                memory_id=memory_id,
                idempotent=True,
            )
        except MemorySnapshotChangedError as exc:
            self._mark_stale(review_id, str(exc))
            raise
        self._mark_committed(review_id, memory_id)
        return saved

    def close(self):
        with self._lock:
            if not self._closed:
                self._connection.close()
                self._closed = True

    def __enter__(self):
        with self._lock:
            self._ensure_open()
            return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()
        return False
