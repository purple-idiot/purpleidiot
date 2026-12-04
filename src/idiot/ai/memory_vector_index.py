import hashlib
import json
import math
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional

from ..exceptions import ProviderNotConfiguredError
from .memory import MemoryEntry, MemoryService
from .vector_store import VectorRecord


_SCOPE_METADATA_KEY = "__idiot_memory_index_scope__"
_MEMORY_PAGE_SIZE = 1000


@dataclass(frozen=True)
class MemoryRetrievalResult:
    """An authoritative memory entry and its retrieval ranking information."""

    entry: MemoryEntry
    score: float
    semantic_score: Optional[float] = None
    lexical_rank: Optional[int] = None
    semantic_rank: Optional[int] = None

    def __post_init__(self):
        if not isinstance(self.entry, MemoryEntry):
            raise TypeError("entry must be a MemoryEntry")
        if isinstance(self.score, bool) or not isinstance(self.score, (int, float)):
            raise ValueError("score must be a finite number")
        if not math.isfinite(float(self.score)):
            raise ValueError("score must be a finite number")
        object.__setattr__(self, "score", float(self.score))
        if self.semantic_score is not None:
            if (
                isinstance(self.semantic_score, bool)
                or not isinstance(self.semantic_score, (int, float))
                or not math.isfinite(float(self.semantic_score))
            ):
                raise ValueError("semantic_score must be a finite number or None")
            object.__setattr__(self, "semantic_score", float(self.semantic_score))


class MemoryVectorIndex:
    """Synchronize and retrieve one trusted MemoryService scope.

    The memory store remains authoritative. Vector records are an auxiliary
    index and are revalidated against MemoryService before being returned.
    """

    def __init__(
        self, memory_service, embedding_service, vector_store, *,
        model=None, dimensions=None
    ):
        if not isinstance(memory_service, MemoryService):
            raise TypeError("memory_service must be a MemoryService")
        if not callable(getattr(embedding_service, "embed", None)):
            raise TypeError("embedding_service must implement embed")
        for method in ("upsert", "search", "delete"):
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

        self.memory_service = memory_service
        self.embedding_service = embedding_service
        self.vector_store = vector_store
        self.model = model
        self.dimensions = dimensions
        self._provider = getattr(embedding_service, "default_provider", None)
        self._index_scope = None
        if self._provider is not None:
            self._set_scope(self._provider)

    def _set_scope(self, provider):
        scope_payload = json.dumps(
            [self.memory_service.owner_id, self.memory_service.namespace,
             provider, self.model, self.dimensions],
            ensure_ascii=False, separators=(",", ":"),
        )
        self._index_scope = hashlib.sha256(scope_payload.encode("utf-8")).hexdigest()

    def _ensure_provider(self):
        provider = getattr(self.embedding_service, "default_provider", None)
        if not isinstance(provider, str) or not provider.strip():
            raise ProviderNotConfiguredError(
                "no embedding provider has been configured"
            )
        if self._provider is None:
            self._provider = provider
            self._set_scope(provider)
        elif provider != self._provider:
            raise ValueError(
                "embedding provider changed; create a new memory index for the new embedding space"
            )
        return provider

    @staticmethod
    def _validate_limit(limit):
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise ValueError("limit must be a positive integer")

    def _physical_id(self, memory_id):
        digest = hashlib.sha256(memory_id.encode("utf-8")).hexdigest()
        return "__idiot_memory__{}:{}".format(self._index_scope, digest)

    def _delete_ids(self, memory_ids):
        ids = tuple(self._physical_id(memory_id) for memory_id in memory_ids)
        return self.vector_store.delete(ids) if ids else 0

    def _records_for_entries(self, entries):
        if not entries:
            return ()
        self._ensure_provider()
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
        if len(response.vectors) != len(entries):
            raise ValueError(
                "embedding response vector count does not match the requested entry count"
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
            if self._index_scope is None:
                return 0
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
        if self._index_scope is not None:
            self._delete_ids((memory_id,))
        return deleted

    def _iter_memory_pages(self, *, include_expired=False):
        """Yield every memory in this trusted scope using bounded pages."""
        offset = 0
        while True:
            entries = self.memory_service.list(
                include_expired=include_expired,
                limit=_MEMORY_PAGE_SIZE,
                offset=offset,
            )
            if not entries:
                break
            yield tuple(entries)
            offset += len(entries)

    def clear(self):
        """Clear this memory scope and remove vectors for every known entry."""
        if self._index_scope is not None:
            # Remove vectors page by page before deleting authoritative memories.
            # If vector deletion fails, the authoritative records remain available
            # and rebuild() can restore any vectors already removed.
            for entries in self._iter_memory_pages(include_expired=True):
                self._delete_ids(tuple(entry.id for entry in entries))
        return self.memory_service.clear()

    def purge_expired(self):
        """Purge expired memories and remove vectors across every page."""
        if self._index_scope is not None:
            now = datetime.now(timezone.utc)
            for entries in self._iter_memory_pages(include_expired=True):
                expired_ids = []
                for entry in entries:
                    if entry.expires_at is not None:
                        expiry = datetime.fromisoformat(entry.expires_at)
                        if expiry <= now:
                            expired_ids.append(entry.id)
                if expired_ids:
                    self._delete_ids(tuple(expired_ids))
            return self.memory_service.purge_expired(now=now.isoformat())
        return self.memory_service.purge_expired()

    def rebuild(self):
        """Idempotently upsert vectors for every active memory in bounded pages."""
        indexed = 0
        for entries in self._iter_memory_pages():
            records = self._records_for_entries(entries)
            indexed += self.vector_store.upsert(records)
        return indexed

    def semantic_search(self, query, *, kind=None, limit=10):
        """Retrieve semantically similar, currently active memories."""
        if not isinstance(query, str) or not query.strip():
            raise ValueError("query must be a non-empty string")
        self._validate_limit(limit)
        if kind is not None and (not isinstance(kind, str) or kind not in ("episodic", "semantic", "working")):
            raise ValueError("kind must be episodic, semantic, working, or None")

        # Empty scopes do not require an embedding provider.
        if not self.memory_service.list(kind=kind, limit=1):
            return ()

        self._ensure_provider()
        response = self.embedding_service.embed(
            [query], model=self.model, dimensions=self.dimensions
        )
        if response.provider != self._provider:
            raise ValueError("embedding response provider does not match the configured provider")
        if response.model != self.model:
            raise ValueError("embedding response model does not match the configured model")
        if response.dimensions != self.dimensions:
            raise ValueError("embedding response dimensions do not match the configured dimensions")

        metadata_filter = {_SCOPE_METADATA_KEY: self._index_scope}
        if kind is not None:
            metadata_filter["kind"] = kind
        candidates = self.vector_store.search(
            response.vectors[0], top_k=max(limit * 4, limit),
            metadata_filter=metadata_filter,
        )
        results = []
        for candidate in candidates:
            record = candidate.record
            metadata = record.metadata
            memory_id = metadata.get("memory_id")
            if (
                metadata.get(_SCOPE_METADATA_KEY) != self._index_scope
                or not isinstance(memory_id, str)
                or record.id != self._physical_id(memory_id)
            ):
                continue
            entry = self.memory_service.get(memory_id)
            if (
                entry is None
                or entry.owner_id != self.memory_service.owner_id
                or entry.namespace != self.memory_service.namespace
                or entry.kind != metadata.get("kind")
                or entry.created_at != metadata.get("created_at")
                or entry.content != record.text
            ):
                self.vector_store.delete((record.id,))
                continue
            results.append(MemoryRetrievalResult(
                entry=entry, score=candidate.score,
                semantic_score=candidate.score,
            ))
            if len(results) >= limit:
                break
        return tuple(results)

    def hybrid_search(self, query, *, kind=None, limit=10, rrf_k=60):
        """Fuse lexical and semantic rankings with reciprocal-rank fusion."""
        if not isinstance(query, str) or not query.strip():
            raise ValueError("query must be a non-empty string")
        self._validate_limit(limit)
        if isinstance(rrf_k, bool) or not isinstance(rrf_k, int) or rrf_k < 1:
            raise ValueError("rrf_k must be a positive integer")
        candidate_limit = max(limit * 4, limit)
        lexical_entries = self.memory_service.search(
            query, kind=kind, limit=candidate_limit
        )
        semantic_results = self.semantic_search(
            query, kind=kind, limit=candidate_limit
        )
        fused = {}

        for rank, entry in enumerate(lexical_entries, start=1):
            fused[entry.id] = {
                "entry": entry, "score": 1.0 / (rrf_k + rank),
                "lexical_rank": rank, "semantic_rank": None,
                "semantic_score": None,
            }

        for rank, result in enumerate(semantic_results, start=1):
            item = fused.setdefault(result.entry.id, {
                "entry": result.entry, "score": 0.0,
                "lexical_rank": None, "semantic_rank": None,
                "semantic_score": result.semantic_score,
            })
            item["score"] += 1.0 / (rrf_k + rank)
            item["semantic_rank"] = rank
            item["semantic_score"] = result.semantic_score

        ordered = sorted(
            fused.values(),
            key=lambda item: (-item["score"], item["entry"].id),
        )
        return tuple(
            MemoryRetrievalResult(
                entry=item["entry"], score=item["score"],
                semantic_score=item["semantic_score"],
                lexical_rank=item["lexical_rank"],
                semantic_rank=item["semantic_rank"],
            )
            for item in ordered[:limit]
        )
