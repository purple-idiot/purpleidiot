import hashlib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Optional, Protocol

from .contracts import freeze_json_value

@dataclass(frozen=True)
class DocumentCatalogEntry:
    """Persistent identity and chunk manifest for an ingested document."""

    id: str
    title: Optional[str]
    source: Optional[str]
    metadata: Mapping[str, Any]
    chunk_ids: Sequence[str]
    content_hash: str
    updated_at: Optional[str] = None

    def __post_init__(self):
        if not isinstance(self.id, str) or not self.id.strip():
            raise ValueError("document id must be a non-empty string")
        for name, value in (("title", self.title), ("source", self.source)):
            if value is not None and (not isinstance(value, str) or not value.strip()):
                raise ValueError("{} must be a non-empty string or None".format(name))
        if not isinstance(self.metadata, Mapping):
            raise TypeError("metadata must be a mapping")
        object.__setattr__(self, "metadata", freeze_json_value(self.metadata))
        if isinstance(self.chunk_ids, (str, bytes)) or not isinstance(
            self.chunk_ids, Sequence
        ):
            raise TypeError("chunk_ids must be a sequence of non-empty strings")
        chunk_ids = tuple(self.chunk_ids)
        if any(not isinstance(item, str) or not item.strip() for item in chunk_ids):
            raise ValueError("chunk_ids must contain non-empty strings")
        if len(set(chunk_ids)) != len(chunk_ids):
            raise ValueError("chunk_ids must be unique")
        if not isinstance(self.content_hash, str) or len(self.content_hash) != 64:
            raise ValueError("content_hash must be a SHA-256 hex digest")
        try:
            int(self.content_hash, 16)
        except ValueError:
            raise ValueError("content_hash must be a SHA-256 hex digest")
        if self.updated_at is not None and (
            not isinstance(self.updated_at, str) or not self.updated_at.strip()
        ):
            raise ValueError("updated_at must be a non-empty string or None")
        object.__setattr__(self, "chunk_ids", chunk_ids)

    @classmethod
    def from_document(cls, document, chunk_ids):
        from .rag import Document

        if not isinstance(document, Document):
            raise TypeError("document must be a Document")
        digest = hashlib.sha256(document.text.encode("utf-8")).hexdigest()
        return cls(
            id=document.id,
            title=document.title,
            source=document.source,
            metadata=document.metadata,
            chunk_ids=chunk_ids,
            content_hash=digest,
        )


class DocumentCatalog(Protocol):
    """Persistence contract for document identity and chunk manifests."""

    def get_document(self, document_id: str) -> Optional[DocumentCatalogEntry]:
        ...

    def list_documents(self) -> Sequence[DocumentCatalogEntry]:
        ...

    def replace_document(self, entry: DocumentCatalogEntry, records) -> int:
        ...

    def delete_document(self, document_id: str) -> int:
        ...
