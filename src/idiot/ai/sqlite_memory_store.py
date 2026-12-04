import json
import math
import os
import sqlite3
import threading
from collections.abc import Mapping
from datetime import datetime, timezone

from .memory import (
    MEMORY_KINDS,
    MemoryEntry,
    MemorySnapshotChangedError,
    _validate_scope_value,
    _validate_timestamp,
    memory_snapshot_digest,
)


def _thaw_metadata(value):
    if isinstance(value, Mapping):
        return {key: _thaw_metadata(item) for key, item in value.items()}
    if isinstance(value, tuple):
        return [_thaw_metadata(item) for item in value]
    return value


class SQLiteMemoryStore:
    """Persistent owner- and namespace-scoped memory storage.

    Uses only the Python standard library. Every read and destructive operation
    requires both owner_id and namespace so a caller cannot query across scopes
    by supplying only a memory identifier.
    """

    def __init__(self, path, *, timeout=5.0):
        if not isinstance(path, (str, os.PathLike)) or not os.fspath(path).strip():
            raise ValueError("path must be a non-empty filesystem path")
        if isinstance(timeout, bool) or not isinstance(timeout, (int, float)):
            raise ValueError("timeout must be a non-negative finite number")
        try:
            timeout = float(timeout)
        except (OverflowError, ValueError):
            raise ValueError("timeout must be a non-negative finite number")
        if not math.isfinite(timeout) or timeout < 0:
            raise ValueError("timeout must be a non-negative finite number")
        self.path = os.fspath(path)
        self._lock = threading.RLock()
        self._closed = False
        self._connection = sqlite3.connect(
            self.path, timeout=timeout, check_same_thread=False
        )
        self._connection.execute(
            """
            CREATE TABLE IF NOT EXISTS idiot_memories (
                namespace TEXT NOT NULL,
                owner_id TEXT NOT NULL,
                id TEXT NOT NULL,
                kind TEXT NOT NULL,
                content TEXT NOT NULL,
                metadata_json TEXT NOT NULL,
                source TEXT,
                created_at TEXT NOT NULL,
                expires_at TEXT,
                PRIMARY KEY (namespace, owner_id, id)
            )
            """
        )
        self._connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idiot_memories_scope_created
            ON idiot_memories (namespace, owner_id, created_at DESC)
            """
        )
        self._connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idiot_memories_expiry
            ON idiot_memories (namespace, owner_id, expires_at)
            """
        )
        self._connection.commit()

    def _ensure_open(self):
        if self._closed:
            raise RuntimeError("SQLiteMemoryStore is closed")

    @staticmethod
    def _validate_kind(kind):
        if kind is not None and (
            not isinstance(kind, str) or kind not in MEMORY_KINDS
        ):
            raise ValueError("kind must be episodic, semantic, or working")

    @staticmethod
    def _validate_limit(limit):
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise ValueError("limit must be a positive integer")

    @staticmethod
    def _validate_offset(offset):
        if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
            raise ValueError("offset must be a non-negative integer")

    @staticmethod
    def _entry_from_row(row):
        if row is None:
            return None
        namespace, owner_id, memory_id, kind, content, metadata_json, source, created_at, expires_at = row
        metadata = json.loads(metadata_json)
        if not isinstance(metadata, dict):
            raise ValueError("stored memory metadata is malformed")
        return MemoryEntry(
            id=memory_id,
            owner_id=owner_id,
            namespace=namespace,
            kind=kind,
            content=content,
            metadata=metadata,
            source=source,
            created_at=created_at,
            expires_at=expires_at,
        )

    def put(self, entry):
        if not isinstance(entry, MemoryEntry):
            raise TypeError("entry must be a MemoryEntry")
        try:
            metadata_json = json.dumps(
                _thaw_metadata(entry.metadata),
                allow_nan=False,
                sort_keys=True,
                separators=(",", ":"),
            )
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("memory metadata must contain JSON-serializable values") from exc
        with self._lock:
            self._ensure_open()
            with self._connection:
                self._connection.execute(
                    """
                    INSERT INTO idiot_memories (
                        namespace, owner_id, id, kind, content, metadata_json,
                        source, created_at, expires_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(namespace, owner_id, id) DO UPDATE SET
                        kind = excluded.kind,
                        content = excluded.content,
                        metadata_json = excluded.metadata_json,
                        source = excluded.source,
                        created_at = excluded.created_at,
                        expires_at = excluded.expires_at
                    """,
                    (
                        entry.namespace, entry.owner_id, entry.id, entry.kind,
                        entry.content, metadata_json, entry.source,
                        entry.created_at, entry.expires_at,
                    ),
                )
        return entry

    def put_if_snapshot(self, entry, *, expected_snapshot, idempotent=False):
        """Compare the complete active scope and insert in one write transaction."""
        if not isinstance(entry, MemoryEntry):
            raise TypeError("entry must be a MemoryEntry")
        if not isinstance(expected_snapshot, str) or len(expected_snapshot) != 64:
            raise ValueError("expected_snapshot must be a SHA-256 hex digest")
        if not isinstance(idempotent, bool):
            raise TypeError("idempotent must be a boolean")
        try:
            metadata_json = json.dumps(
                _thaw_metadata(entry.metadata), allow_nan=False,
                sort_keys=True, separators=(",", ":"),
            )
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("memory metadata must contain JSON-serializable values") from exc
        with self._lock:
            self._ensure_open()
            self._connection.execute("BEGIN IMMEDIATE")
            try:
                now = datetime.now(timezone.utc).isoformat()
                existing_row = self._connection.execute(
                    """
                    SELECT namespace, owner_id, id, kind, content, metadata_json,
                           source, created_at, expires_at
                    FROM idiot_memories
                    WHERE namespace = ? AND owner_id = ? AND id = ?
                    """,
                    (entry.namespace, entry.owner_id, entry.id),
                ).fetchone()
                if existing_row is not None:
                    if not idempotent:
                        raise ValueError("memory_id already exists; use an explicit idempotent retry")
                    existing_entry = self._entry_from_row(existing_row)
                    same_intent = (
                        existing_entry.kind == entry.kind
                        and existing_entry.content == entry.content
                        and _thaw_metadata(existing_entry.metadata)
                        == _thaw_metadata(entry.metadata)
                        and existing_entry.source == entry.source
                    )
                    if not same_intent:
                        raise ValueError(
                            "memory_id already exists with different content or provenance"
                        )
                    self._connection.commit()
                    return existing_entry

                rows = self._connection.execute(
                    """
                    SELECT namespace, owner_id, id, kind, content, metadata_json,
                           source, created_at, expires_at
                    FROM idiot_memories
                    WHERE namespace = ? AND owner_id = ?
                      AND (expires_at IS NULL OR expires_at > ?)
                    """,
                    (entry.namespace, entry.owner_id, now),
                ).fetchall()
                current = tuple(self._entry_from_row(row) for row in rows)
                if memory_snapshot_digest(current) != expected_snapshot:
                    raise MemorySnapshotChangedError("memory changed after assessment; candidate must be reviewed again")
                self._connection.execute(
                    """
                    INSERT INTO idiot_memories (
                        namespace, owner_id, id, kind, content, metadata_json,
                        source, created_at, expires_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        entry.namespace, entry.owner_id, entry.id, entry.kind,
                        entry.content, metadata_json, entry.source,
                        entry.created_at, entry.expires_at,
                    ),
                )
                self._connection.commit()
            except Exception:
                self._connection.rollback()
                raise
        return entry

    def get(self, memory_id, *, owner_id, namespace):
        _validate_scope_value(memory_id, "memory_id")
        _validate_scope_value(owner_id, "owner_id")
        _validate_scope_value(namespace, "namespace")
        now = datetime.now(timezone.utc).isoformat()
        with self._lock:
            self._ensure_open()
            row = self._connection.execute(
                """
                SELECT namespace, owner_id, id, kind, content, metadata_json,
                       source, created_at, expires_at
                FROM idiot_memories
                WHERE namespace = ? AND owner_id = ? AND id = ?
                  AND (expires_at IS NULL OR expires_at > ?)
                """,
                (namespace, owner_id, memory_id, now),
            ).fetchone()
        return self._entry_from_row(row)

    def list(
        self, *, owner_id, namespace, kind=None, limit=100,
        include_expired=False, offset=0
    ):
        _validate_scope_value(owner_id, "owner_id")
        _validate_scope_value(namespace, "namespace")
        self._validate_kind(kind)
        self._validate_limit(limit)
        self._validate_offset(offset)
        if not isinstance(include_expired, bool):
            raise TypeError("include_expired must be a boolean")
        now = datetime.now(timezone.utc).isoformat()
        sql = """
            SELECT namespace, owner_id, id, kind, content, metadata_json,
                   source, created_at, expires_at
            FROM idiot_memories
            WHERE namespace = ? AND owner_id = ?
        """
        params = [namespace, owner_id]
        if kind is not None:
            sql += " AND kind = ?"
            params.append(kind)
        if not include_expired:
            sql += " AND (expires_at IS NULL OR expires_at > ?)"
            params.append(now)
        sql += " ORDER BY created_at DESC, id ASC LIMIT ? OFFSET ?"
        params.extend((limit, offset))
        with self._lock:
            self._ensure_open()
            rows = self._connection.execute(sql, tuple(params)).fetchall()
        return tuple(self._entry_from_row(row) for row in rows)

    def search(self, query, *, owner_id, namespace, kind=None, limit=10):
        if not isinstance(query, str) or not query.strip():
            raise ValueError("query must be a non-empty string")
        _validate_scope_value(owner_id, "owner_id")
        _validate_scope_value(namespace, "namespace")
        self._validate_kind(kind)
        self._validate_limit(limit)
        now = datetime.now(timezone.utc).isoformat()
        sql = """
            SELECT namespace, owner_id, id, kind, content, metadata_json,
                   source, created_at, expires_at
            FROM idiot_memories
            WHERE namespace = ? AND owner_id = ?
              AND (expires_at IS NULL OR expires_at > ?)
              AND (instr(lower(content), lower(?)) > 0
                   OR instr(lower(COALESCE(source, '')), lower(?)) > 0)
        """
        params = [namespace, owner_id, now, query.strip(), query.strip()]
        if kind is not None:
            sql += " AND kind = ?"
            params.append(kind)
        sql += " ORDER BY created_at DESC, id ASC LIMIT ?"
        params.append(limit)
        with self._lock:
            self._ensure_open()
            rows = self._connection.execute(sql, tuple(params)).fetchall()
        return tuple(self._entry_from_row(row) for row in rows)

    def delete(self, memory_id, *, owner_id, namespace):
        _validate_scope_value(memory_id, "memory_id")
        _validate_scope_value(owner_id, "owner_id")
        _validate_scope_value(namespace, "namespace")
        with self._lock:
            self._ensure_open()
            with self._connection:
                cursor = self._connection.execute(
                    """
                    DELETE FROM idiot_memories
                    WHERE namespace = ? AND owner_id = ? AND id = ?
                    """,
                    (namespace, owner_id, memory_id),
                )
            return cursor.rowcount > 0

    def clear(self, *, owner_id, namespace):
        _validate_scope_value(owner_id, "owner_id")
        _validate_scope_value(namespace, "namespace")
        with self._lock:
            self._ensure_open()
            with self._connection:
                cursor = self._connection.execute(
                    "DELETE FROM idiot_memories WHERE namespace = ? AND owner_id = ?",
                    (namespace, owner_id),
                )
            return max(cursor.rowcount, 0)

    def purge_expired(self, *, owner_id, namespace, now=None):
        _validate_scope_value(owner_id, "owner_id")
        _validate_scope_value(namespace, "namespace")
        if now is None:
            now = datetime.now(timezone.utc).isoformat()
        else:
            now = _validate_timestamp(now, "now").isoformat()
        with self._lock:
            self._ensure_open()
            with self._connection:
                cursor = self._connection.execute(
                    """
                    DELETE FROM idiot_memories
                    WHERE namespace = ? AND owner_id = ?
                      AND expires_at IS NOT NULL AND expires_at <= ?
                    """,
                    (namespace, owner_id, now),
                )
            return max(cursor.rowcount, 0)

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
