import hashlib
from collections.abc import Mapping, Sequence

from .document_catalog import DocumentCatalogEntry
from .vector_store import VectorRecord, VectorSearchResult


_NAMESPACE_METADATA_KEY = "__idiot_internal_namespace__"


class NamespacedVectorStore:
    """Enforce an application-supplied namespace over a shared VectorStore.

    Logical record and document IDs are prefixed before reaching the backing
    store, and every search is constrained by an internal namespace marker.
    The namespace must come from trusted application identity context; this
    adapter is not an authentication or authorization system.
    """

    def __init__(self, vector_store, namespace):
        if not isinstance(namespace, str) or not namespace.strip():
            raise ValueError("namespace must be a non-empty string")
        for method in ("upsert", "search", "delete"):
            if not callable(getattr(vector_store, method, None)):
                raise TypeError("vector_store must implement {}".format(method))
        self.vector_store = vector_store
        self.namespace = namespace
        digest = hashlib.sha256(namespace.encode("utf-8")).hexdigest()
        self._id_prefix = "__idiot_ns_{}__:".format(digest)
        self._has_catalog = all(
            callable(getattr(vector_store, method, None))
            for method in ("get_document", "list_documents", "replace_document", "delete_document")
        )
        self._memory_catalog = {}

    def _physical_id(self, logical_id):
        return self._id_prefix + logical_id

    def _logical_id(self, physical_id):
        if not isinstance(physical_id, str) or not physical_id.startswith(self._id_prefix):
            raise ValueError("backing store returned an ID outside this namespace")
        return physical_id[len(self._id_prefix):]

    def _prepare_record(self, record):
        if not isinstance(record, VectorRecord):
            raise TypeError("records must contain only VectorRecord objects")
        metadata = dict(record.metadata)
        if _NAMESPACE_METADATA_KEY in metadata:
            raise ValueError("record metadata uses a reserved internal key")
        document_id = metadata.get("document_id")
        if isinstance(document_id, str):
            metadata["document_id"] = self._physical_id(document_id)
        metadata[_NAMESPACE_METADATA_KEY] = self.namespace
        return VectorRecord(
            id=self._physical_id(record.id),
            text=record.text,
            vector=record.vector,
            metadata=metadata,
        )

    def _restore_result(self, result):
        record = result.record
        metadata = dict(record.metadata)
        if metadata.pop(_NAMESPACE_METADATA_KEY, None) != self.namespace:
            raise ValueError("backing store returned a record outside this namespace")
        document_id = metadata.get("document_id")
        if isinstance(document_id, str):
            metadata["document_id"] = self._logical_id(document_id)
        restored = VectorRecord(
            id=self._logical_id(record.id),
            text=record.text,
            vector=record.vector,
            metadata=metadata,
        )
        return VectorSearchResult(restored, result.score)

    def upsert(self, records):
        if isinstance(records, (str, bytes)) or not isinstance(records, Sequence):
            raise TypeError("records must be a sequence of VectorRecord objects")
        prepared = [self._prepare_record(record) for record in records]
        return self.vector_store.upsert(prepared)

    def search(self, query_vector, *, top_k=10, metadata_filter=None):
        if metadata_filter is None:
            metadata_filter = {}
        if not isinstance(metadata_filter, Mapping):
            raise TypeError("metadata_filter must be a mapping")
        if _NAMESPACE_METADATA_KEY in metadata_filter:
            raise ValueError("metadata_filter uses a reserved internal key")
        scoped_filter = dict(metadata_filter)
        scoped_filter[_NAMESPACE_METADATA_KEY] = self.namespace
        results = self.vector_store.search(
            query_vector, top_k=top_k, metadata_filter=scoped_filter
        )
        return tuple(self._restore_result(result) for result in results)

    def delete(self, ids):
        if isinstance(ids, (str, bytes)) or not isinstance(ids, Sequence):
            raise TypeError("ids must be a sequence of non-empty strings")
        if any(not isinstance(item, str) or not item.strip() for item in ids):
            raise ValueError("ids must contain non-empty strings")
        physical_ids = tuple(self._physical_id(item) for item in ids)
        deleted = self.vector_store.delete(physical_ids)
        if not self._has_catalog and deleted:
            removed = set(physical_ids)
            for document_id, entry in tuple(self._memory_catalog.items()):
                remaining = tuple(
                    item for item in entry.chunk_ids if item not in removed
                )
                if remaining != tuple(entry.chunk_ids):
                    self._memory_catalog[document_id] = DocumentCatalogEntry(
                        id=entry.id,
                        title=entry.title,
                        source=entry.source,
                        metadata=entry.metadata,
                        chunk_ids=remaining,
                        content_hash=entry.content_hash,
                        updated_at=entry.updated_at,
                    )
        return deleted

    def get_document(self, document_id):
        if not self._has_catalog:
            raise NotImplementedError("backing vector store has no document catalogue")
        if not isinstance(document_id, str) or not document_id.strip():
            raise ValueError("document_id must be a non-empty string")
        physical_id = self._physical_id(document_id)
        entry = (
            self.vector_store.get_document(physical_id)
            if self._has_catalog
            else self._memory_catalog.get(physical_id)
        )
        return self._restore_entry(entry) if entry is not None else None

    def list_documents(self):
        if not self._has_catalog:
            raise NotImplementedError("backing vector store has no document catalogue")
        entries = (
            self.vector_store.list_documents()
            if self._has_catalog
            else tuple(self._memory_catalog.values())
        )
        return tuple(
            self._restore_entry(entry)
            for entry in entries
            if entry.id.startswith(self._id_prefix)
        )

    def replace_document(self, entry, records):
        if not self._has_catalog:
            raise NotImplementedError("backing vector store has no document catalogue")
        if not isinstance(entry, DocumentCatalogEntry):
            raise TypeError("entry must be a DocumentCatalogEntry")
        prepared = [self._prepare_record(record) for record in records]
        scoped_entry = DocumentCatalogEntry(
            id=self._physical_id(entry.id),
            title=entry.title,
            source=entry.source,
            metadata=entry.metadata,
            chunk_ids=tuple(self._physical_id(item) for item in entry.chunk_ids),
            content_hash=entry.content_hash,
            updated_at=entry.updated_at,
        )
        if self._has_catalog:
            return self.vector_store.replace_document(scoped_entry, prepared)
        stored_count = self.vector_store.upsert(prepared)
        previous = self._memory_catalog.get(scoped_entry.id)
        previous_ids = set(previous.chunk_ids) if previous is not None else set()
        current_ids = set(scoped_entry.chunk_ids)
        stale_ids = previous_ids - current_ids
        if stale_ids:
            self.vector_store.delete(tuple(stale_ids))
        self._memory_catalog[scoped_entry.id] = scoped_entry
        return stored_count

    def delete_document(self, document_id):
        if not self._has_catalog:
            raise NotImplementedError("backing vector store has no document catalogue")
        if not isinstance(document_id, str) or not document_id.strip():
            raise ValueError("document_id must be a non-empty string")
        physical_id = self._physical_id(document_id)
        if self._has_catalog:
            return self.vector_store.delete_document(physical_id)
        entry = self._memory_catalog.pop(physical_id, None)
        return self.vector_store.delete(tuple(entry.chunk_ids)) if entry else 0

    def _restore_entry(self, entry):
        return DocumentCatalogEntry(
            id=self._logical_id(entry.id),
            title=entry.title,
            source=entry.source,
            metadata=entry.metadata,
            chunk_ids=tuple(self._logical_id(item) for item in entry.chunk_ids),
            content_hash=entry.content_hash,
            updated_at=entry.updated_at,
        )
