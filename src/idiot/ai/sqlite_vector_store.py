import json
import math
import os
import sqlite3
import threading
from collections.abc import Mapping, Sequence
from typing import Optional

from .vector_store import (
    VectorRecord,
    VectorSearchResult,
    _normalize_vector,
)


class SQLiteVectorStore:
    """Persistent cosine-similarity vector store backed by SQLite.

    The adapter uses only the Python standard library. Searches are exact
    (a linear scan), making this a useful durable local backend rather than
    a replacement for a dedicated large-scale vector database.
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
            CREATE TABLE IF NOT EXISTS idiot_vectors (
                id TEXT PRIMARY KEY,
                text TEXT NOT NULL,
                vector_json TEXT NOT NULL,
                metadata_json TEXT NOT NULL
            )
            """
        )
        self._connection.commit()

    def _ensure_open(self):
        if self._closed:
            raise RuntimeError("SQLiteVectorStore is closed")

    @property
    def count(self):
        with self._lock:
            self._ensure_open()
            row = self._connection.execute(
                "SELECT COUNT(*) FROM idiot_vectors"
            ).fetchone()
            return row[0]

    def upsert(self, records):
        if isinstance(records, (str, bytes)) or not isinstance(records, Sequence):
            raise TypeError("records must be a sequence of VectorRecord objects")
        if not records:
            return 0

        prepared = []
        seen = set()
        for record in records:
            if not isinstance(record, VectorRecord):
                raise TypeError("records must contain only VectorRecord objects")
            if record.id in seen:
                raise ValueError("record IDs must be unique within an upsert batch")
            seen.add(record.id)
            try:
                vector_json = json.dumps(
                    list(record.vector), allow_nan=False, separators=(",", ":")
                )
                metadata_json = json.dumps(
                    dict(record.metadata),
                    allow_nan=False,
                    sort_keys=True,
                    separators=(",", ":"),
                )
            except (TypeError, ValueError, OverflowError) as exc:
                raise ValueError(
                    "record metadata must contain JSON-serializable values"
                ) from exc
            prepared.append(
                (record.id, record.text, vector_json, metadata_json, len(record.vector))
            )

        dimensions = {item[4] for item in prepared}
        if len(dimensions) != 1:
            raise ValueError("all records in an upsert batch must have matching dimensions")

        with self._lock:
            self._ensure_open()
            with self._connection:
                row = self._connection.execute(
                    "SELECT vector_json FROM idiot_vectors LIMIT 1"
                ).fetchone()
                if row is not None:
                    existing_vector = json.loads(row[0])
                    if len(existing_vector) not in dimensions:
                        raise ValueError(
                            "record dimensions must match the existing collection"
                        )
                self._connection.executemany(
                    """
                    INSERT INTO idiot_vectors (id, text, vector_json, metadata_json)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT(id) DO UPDATE SET
                        text = excluded.text,
                        vector_json = excluded.vector_json,
                        metadata_json = excluded.metadata_json
                    """,
                    [item[:4] for item in prepared],
                )
        return len(prepared)

    def search(self, query_vector, *, top_k=10, metadata_filter=None):
        query = _normalize_vector(query_vector, "query_vector")
        if isinstance(top_k, bool) or not isinstance(top_k, int) or top_k < 1:
            raise ValueError("top_k must be a positive integer")
        if metadata_filter is None:
            metadata_filter = {}
        if not isinstance(metadata_filter, Mapping):
            raise TypeError("metadata_filter must be a mapping")

        query_norm = math.hypot(*query)
        normalized_query = tuple(value / query_norm for value in query)
        results = []

        with self._lock:
            self._ensure_open()
            rows = self._connection.execute(
                """
                SELECT id, text, vector_json, metadata_json
                FROM idiot_vectors
                ORDER BY id
                """
            ).fetchall()

        for record_id, text, vector_json, metadata_json in rows:
            vector = json.loads(vector_json)
            metadata = json.loads(metadata_json)
            if not isinstance(metadata, dict):
                raise ValueError("stored vector metadata is not a JSON object")
            if len(vector) != len(query):
                raise ValueError("query vector dimensions do not match stored records")
            if any(metadata.get(key) != value for key, value in metadata_filter.items()):
                continue
            record = VectorRecord(record_id, text, vector, metadata)
            record_norm = math.hypot(*record.vector)
            score = sum(
                left * (right / record_norm)
                for left, right in zip(normalized_query, record.vector)
            )
            score = max(-1.0, min(1.0, score))
            results.append(VectorSearchResult(record=record, score=score))

        results.sort(key=lambda result: (-result.score, result.record.id))
        return tuple(results[:top_k])

    def delete(self, ids):
        if isinstance(ids, (str, bytes)) or not isinstance(ids, Sequence):
            raise TypeError("ids must be a sequence of non-empty strings")
        normalized = []
        for record_id in ids:
            if not isinstance(record_id, str) or not record_id.strip():
                raise ValueError("ids must contain non-empty strings")
            normalized.append(record_id)
        if not normalized:
            return 0

        with self._lock:
            self._ensure_open()
            deleted = 0
            with self._connection:
                for record_id in set(normalized):
                    cursor = self._connection.execute(
                        "DELETE FROM idiot_vectors WHERE id = ?", (record_id,)
                    )
                    deleted += max(cursor.rowcount, 0)
            return deleted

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
