import json
import math
import os
import sqlite3
import threading
from collections.abc import Mapping, Sequence
from datetime import datetime, timezone
from typing import Optional

from .contracts import thaw_json_value
from .document_catalog import DocumentCatalogEntry
from .vector_store import VectorRecord, VectorSearchResult, _normalize_vector


class SQLiteVectorStore:
    """Persistent cosine-similarity vector store and document catalogue.

    Uses only the Python standard library. Searches are exact linear scans.
    Document replacement/deletion and vector-chunk updates share one SQLite
    transaction so the catalogue cannot diverge from its stored chunks.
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
        self._connection.execute(
            """
            CREATE TABLE IF NOT EXISTS idiot_documents (
                id TEXT PRIMARY KEY,
                title TEXT,
                source TEXT,
                metadata_json TEXT NOT NULL,
                chunk_ids_json TEXT NOT NULL,
                content_hash TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        self._connection.commit()

    def _ensure_open(self):
        if self._closed:
            raise RuntimeError("SQLiteVectorStore is closed")

    @staticmethod
    def _prepare_records(records):
        if isinstance(records, (str, bytes)) or not isinstance(records, Sequence):
            raise TypeError("records must be a sequence of VectorRecord objects")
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
                    thaw_json_value(record.metadata),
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
        if len(dimensions) > 1:
            raise ValueError("all records in an upsert batch must have matching dimensions")
        return prepared, dimensions

    @staticmethod
    def _entry_from_row(row):
        if row is None:
            return None
        document_id, title, source, metadata_json, chunk_ids_json, content_hash, updated_at = row
        metadata = json.loads(metadata_json)
        chunk_ids = json.loads(chunk_ids_json)
        if not isinstance(metadata, dict) or not isinstance(chunk_ids, list):
            raise ValueError("stored document catalogue entry is malformed")
        return DocumentCatalogEntry(
            id=document_id,
            title=title,
            source=source,
            metadata=metadata,
            chunk_ids=chunk_ids,
            content_hash=content_hash,
            updated_at=updated_at,
        )

    @property
    def count(self):
        with self._lock:
            self._ensure_open()
            row = self._connection.execute(
                "SELECT COUNT(*) FROM idiot_vectors"
            ).fetchone()
            return row[0]

    def upsert(self, records):
        prepared, dimensions = self._prepare_records(records)
        if not prepared:
            return 0
        with self._lock:
            self._ensure_open()
            with self._connection:
                row = self._connection.execute(
                    "SELECT vector_json FROM idiot_vectors LIMIT 1"
                ).fetchone()
                if row is not None and len(json.loads(row[0])) not in dimensions:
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

    def get_document(self, document_id):
        if not isinstance(document_id, str) or not document_id.strip():
            raise ValueError("document_id must be a non-empty string")
        with self._lock:
            self._ensure_open()
            row = self._connection.execute(
                """
                SELECT id, title, source, metadata_json, chunk_ids_json,
                       content_hash, updated_at
                FROM idiot_documents WHERE id = ?
                """,
                (document_id,),
            ).fetchone()
        return self._entry_from_row(row)

    def list_documents(self):
        with self._lock:
            self._ensure_open()
            rows = self._connection.execute(
                """
                SELECT id, title, source, metadata_json, chunk_ids_json,
                       content_hash, updated_at
                FROM idiot_documents ORDER BY id
                """
            ).fetchall()
        return tuple(self._entry_from_row(row) for row in rows)

    def replace_document(self, entry, records):
        if not isinstance(entry, DocumentCatalogEntry):
            raise TypeError("entry must be a DocumentCatalogEntry")
        prepared, dimensions = self._prepare_records(records)
        record_ids = tuple(item[0] for item in prepared)
        if set(record_ids) != set(entry.chunk_ids) or len(record_ids) != len(entry.chunk_ids):
            raise ValueError("catalogue chunk_ids must exactly match the supplied records")
        for record in records:
            if record.metadata.get("document_id") != entry.id:
                raise ValueError("all chunk records must belong to the catalogue document")

        try:
            metadata_json = json.dumps(
                thaw_json_value(entry.metadata), allow_nan=False, sort_keys=True, separators=(",", ":")
            )
            chunk_ids_json = json.dumps(
                list(entry.chunk_ids), allow_nan=False, separators=(",", ":")
            )
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError(
                "document metadata must contain JSON-serializable values"
            ) from exc

        with self._lock:
            self._ensure_open()
            with self._connection:
                self._connection.execute("BEGIN IMMEDIATE")
                previous = self._connection.execute(
                    "SELECT chunk_ids_json FROM idiot_documents WHERE id = ?",
                    (entry.id,),
                ).fetchone()
                stale_ids = set(json.loads(previous[0])) if previous else set()

                # Also discover pre-catalogue chunks written by older RAGService versions.
                legacy_rows = self._connection.execute(
                    "SELECT id, metadata_json FROM idiot_vectors"
                ).fetchall()
                for record_id, stored_metadata in legacy_rows:
                    metadata = json.loads(stored_metadata)
                    if isinstance(metadata, dict) and metadata.get("document_id") == entry.id:
                        stale_ids.add(record_id)
                stale_ids.difference_update(record_ids)

                remaining_dimensions = set()
                for record_id, vector_json in self._connection.execute(
                    "SELECT id, vector_json FROM idiot_vectors"
                ).fetchall():
                    if record_id not in stale_ids:
                        remaining_dimensions.add(len(json.loads(vector_json)))
                if len(remaining_dimensions) > 1:
                    raise ValueError("stored collection contains inconsistent vector dimensions")
                if dimensions and remaining_dimensions and dimensions != remaining_dimensions:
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
                for stale_id in stale_ids:
                    self._connection.execute(
                        "DELETE FROM idiot_vectors WHERE id = ?", (stale_id,)
                    )

                updated_at = datetime.now(timezone.utc).isoformat()
                self._connection.execute(
                    """
                    INSERT INTO idiot_documents
                        (id, title, source, metadata_json, chunk_ids_json, content_hash, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(id) DO UPDATE SET
                        title = excluded.title,
                        source = excluded.source,
                        metadata_json = excluded.metadata_json,
                        chunk_ids_json = excluded.chunk_ids_json,
                        content_hash = excluded.content_hash,
                        updated_at = excluded.updated_at
                    """,
                    (
                        entry.id, entry.title, entry.source, metadata_json,
                        chunk_ids_json, entry.content_hash, updated_at,
                    ),
                )
        return len(prepared)

    def delete_document(self, document_id):
        if not isinstance(document_id, str) or not document_id.strip():
            raise ValueError("document_id must be a non-empty string")
        with self._lock:
            self._ensure_open()
            deleted = 0
            with self._connection:
                self._connection.execute("BEGIN IMMEDIATE")
                row = self._connection.execute(
                    "SELECT chunk_ids_json FROM idiot_documents WHERE id = ?",
                    (document_id,),
                ).fetchone()
                ids = set(json.loads(row[0])) if row else set()
                # Include chunks written before the durable catalogue was introduced.
                for record_id, metadata_json in self._connection.execute(
                    "SELECT id, metadata_json FROM idiot_vectors"
                ).fetchall():
                    metadata = json.loads(metadata_json)
                    if isinstance(metadata, dict) and metadata.get("document_id") == document_id:
                        ids.add(record_id)
                for record_id in ids:
                    cursor = self._connection.execute(
                        "DELETE FROM idiot_vectors WHERE id = ?", (record_id,)
                    )
                    deleted += max(cursor.rowcount, 0)
                self._connection.execute(
                    "DELETE FROM idiot_documents WHERE id = ?", (document_id,)
                )
            return deleted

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
                FROM idiot_vectors ORDER BY id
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
            removed_ids = set(normalized)
            with self._connection:
                self._connection.execute("BEGIN IMMEDIATE")
                for record_id in removed_ids:
                    cursor = self._connection.execute(
                        "DELETE FROM idiot_vectors WHERE id = ?", (record_id,)
                    )
                    deleted += max(cursor.rowcount, 0)
                if deleted:
                    rows = self._connection.execute(
                        "SELECT id, chunk_ids_json FROM idiot_documents"
                    ).fetchall()
                    updated_at = datetime.now(timezone.utc).isoformat()
                    for document_id, chunk_ids_json in rows:
                        chunk_ids = json.loads(chunk_ids_json)
                        remaining_ids = [
                            chunk_id for chunk_id in chunk_ids
                            if chunk_id not in removed_ids
                        ]
                        if len(remaining_ids) != len(chunk_ids):
                            self._connection.execute(
                                """
                                UPDATE idiot_documents
                                SET chunk_ids_json = ?, updated_at = ?
                                WHERE id = ?
                                """,
                                (
                                    json.dumps(remaining_ids, separators=(",", ":")),
                                    updated_at,
                                    document_id,
                                ),
                            )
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
