import hashlib
import json
from datetime import datetime, timezone

from .memory import MemoryService
from .vector_store import VectorRecord


_SCOPE_METADATA_KEY = "__idiot_memory_index_scope__"


class MemoryVectorIndex:
    """Synchronize one trusted MemoryService scope with a VectorStore.

    The memory store remains authoritative. Writes to memory happen before
    vector indexing; an indexing error is surfaced and can be repaired by
    calling sync() or rebuild(). This class does not provide cross-store
    transactions or semantic retrieval.
    """

    def __init__(
        self, memory_service, embedding_service, vector_store, *,
        model=None, dimensions=None
    ):
        if not isinstance(memory_service, MemoryService):
            raise TypeError("memory_service must be a MemoryService")
        if not callable(getattr(embedding_service, "embed", None)):
            raise TypeError("embedding_service must implement embed")
        for method in ("upsert", "delete"):
            if not callable(getattr(vector_store, method, None)):
                raise TypeError("vector_store must implement {}".format(method))
        if not isinstance(model, str) or not model.strip():
            raise ValueError("model must be a non-empty configured model name")
        if (
            isinstance(dimensions, bool)
            or not isinstance(dimensions, int)
            or dimensions < 1
        ):
            raise ValueError("dimensions must be a positive integer")
        provider = getattr(embedding_service, "default_provider", None)
        if not isinstance(provider, str) or not provider.strip():
            raise ValueError("embedding_service must have an explicitly selected provider")

        self.memory_service = memory_service
        self.embedding_service = embedding_service
        self.vector_store = vector_store
        self.model = model
        self.dimensions = dimensions
        self._provider = provider
        scope_payload = json.dumps(
            [memory_service.owner_id, memory_service.namespace, provider, model, dimensions],
            ensure_ascii=False, separators=(",", ":"),
        )
        self._index_scope = hashlib.sha256(scope_payload.encode("utf-8")).hexdigest()

    def _physical_id(self, memory_id):
        digest = hashlib.sha256(memory_id.encode("utf-8")).hexdigest()
        return "__idiot_memory__{}:{}".format(self._index_scope, digest)

    def _delete_ids(self, memory_ids):
        ids = tuple(self._physical_id(memory_id) for memory_id in memory_ids)
        return self.vector_store.delete(ids) if ids else 0

    def _records_for_entries(self, entries):
        if not entries:
            return ()
        response = self.embedding_service.embed(
            [entry.content for entry in entries],
            model=self.model,
            dimensions=self.dimensions,
        )
        if response.provider != self._provider:
            raise ValueError(
                "embedding response provider does not match the configured provider"
            )
        if response.model != self.model:
            raise ValueError(
                "embedding response model does not match the configured model"
            )
        if response.dimensions != self.dimensions:
            raise ValueError(
                "embedding response dimensions do not match the configured dimensions"
            )
        records = []
        for entry, vector in zip(entries, response.vectors):
            metadata = {
                _SCOPE_METADATA_KEY: self._index_scope,
                "memory_id": entry.id,
                "kind": entry.kind,
                "created_at": entry.created_at,
                "expires_at": entry.expires_at,
                "embedding_provider": response.provider,
                "embedding_model": response.model,
                "embedding_dimensions": response.dimensions,
            }
            records.append(VectorRecord(
                id=self._physical_id(entry.id),
                text=entry.content,
                vector=vector,
                metadata=metadata,
            ))
        return tuple(records)

    def sync(self, memory_id):
        """Index the current active version of one memory, or remove its vector."""
        if not isinstance(memory_id, str) or not memory_id.strip():
            raise ValueError("memory_id must be a non-empty string")
        entry = self.memory_service.get(memory_id)
        if entry is None:
            return self._delete_ids((memory_id,))
        records = self._records_for_entries((entry,))
        return self.vector_store.upsert(records)

    def remember(self, content, **kwargs):
        """Persist a memory, then index it; indexing failures remain retryable."""
        entry = self.memory_service.remember(content, **kwargs)
        self.sync(entry.id)
        return entry

    def forget(self, memory_id):
        """Delete the authoritative memory first, then its auxiliary vector."""
        deleted = self.memory_service.forget(memory_id)
        self._delete_ids((memory_id,))
        return deleted

    def clear(self):
        """Clear this memory scope and remove vectors for its known entries."""
        entries = self.memory_service.list(include_expired=True, limit=1000000)
        cleared = self.memory_service.clear()
        self._delete_ids(tuple(entry.id for entry in entries))
        return cleared

    def purge_expired(self):
        """Purge expired memories and remove their corresponding vectors."""
        entries = self.memory_service.list(include_expired=True, limit=1000000)
        now = datetime.now(timezone.utc)
        expired_ids = []
        for entry in entries:
            if entry.expires_at is not None:
                expiry = datetime.fromisoformat(entry.expires_at)
                if expiry <= now:
                    expired_ids.append(entry.id)
        purged = self.memory_service.purge_expired()
        self._delete_ids(tuple(expired_ids))
        return purged

    def rebuild(self):
        """Idempotently upsert vectors for every currently active memory.

        Stale vectors left by crashes or out-of-band memory mutations are not
        authoritative and must be discarded by retrieval after a MemoryService
        lookup. The VectorStore protocol intentionally has no list operation,
        so rebuild does not attempt an unsafe global scan or cross-scope delete.
        """
        entries = self.memory_service.list(limit=1000000)
        if not entries:
            return 0
        records = self._records_for_entries(entries)
        return self.vector_store.upsert(records)
