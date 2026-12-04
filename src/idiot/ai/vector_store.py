import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Optional, Protocol

from .contracts import freeze_json_value

def _normalize_vector(vector, field_name="vector"):
    if isinstance(vector, (str, bytes)) or not isinstance(vector, Sequence):
        raise TypeError("{} must be a sequence of numbers".format(field_name))
    if not vector:
        raise ValueError("{} must not be empty".format(field_name))
    values = []
    for value in vector:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError("{} values must be finite numbers".format(field_name))
        try:
            normalized = float(value)
        except (OverflowError, ValueError):
            raise ValueError("{} values must be finite numbers".format(field_name))
        if not math.isfinite(normalized):
            raise ValueError("{} values must be finite numbers".format(field_name))
        values.append(normalized)
    if not any(value != 0.0 for value in values):
        raise ValueError("{} must not be a zero vector".format(field_name))
    return tuple(values)


@dataclass(frozen=True)
class VectorRecord:
    id: str
    text: str
    vector: Sequence[float]
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        if not isinstance(self.id, str) or not self.id.strip():
            raise ValueError("id must be a non-empty string")
        if not isinstance(self.text, str) or not self.text.strip():
            raise ValueError("text must be a non-empty string")
        object.__setattr__(self, "vector", _normalize_vector(self.vector))
        if not isinstance(self.metadata, Mapping):
            raise TypeError("metadata must be a mapping")
        object.__setattr__(self, "metadata", freeze_json_value(self.metadata))


@dataclass(frozen=True)
class VectorSearchResult:
    record: VectorRecord
    score: float

    def __post_init__(self):
        if not isinstance(self.record, VectorRecord):
            raise TypeError("record must be a VectorRecord")
        if isinstance(self.score, bool) or not isinstance(self.score, (int, float)):
            raise ValueError("score must be a finite number")
        try:
            score = float(self.score)
        except (OverflowError, ValueError):
            raise ValueError("score must be a finite number")
        if not math.isfinite(score):
            raise ValueError("score must be a finite number")
        object.__setattr__(self, "score", score)


class VectorStore(Protocol):
    """Storage contract for vector records and similarity search."""

    def upsert(self, records: Sequence[VectorRecord]) -> int:
        ...

    def search(
        self,
        query_vector: Sequence[float],
        *,
        top_k: int = 10,
        metadata_filter: Optional[Mapping[str, Any]] = None
    ) -> Sequence[VectorSearchResult]:
        ...

    def delete(self, ids: Sequence[str]) -> int:
        ...


class InMemoryVectorStore:
    """Deterministic cosine-similarity store for local use and testing."""

    def __init__(self):
        self._records = {}

    @property
    def count(self):
        return len(self._records)

    def upsert(self, records):
        if isinstance(records, (str, bytes)) or not isinstance(records, Sequence):
            raise TypeError("records must be a sequence of VectorRecord objects")
        if not records:
            return 0
        normalized = []
        seen = set()
        for record in records:
            if not isinstance(record, VectorRecord):
                raise TypeError("records must contain only VectorRecord objects")
            if record.id in seen:
                raise ValueError("record IDs must be unique within an upsert batch")
            seen.add(record.id)
            normalized.append(record)

        dimensions = {len(record.vector) for record in normalized}
        if len(dimensions) != 1:
            raise ValueError("all records in an upsert batch must have matching dimensions")
        existing_dimensions = {
            len(record.vector) for record in self._records.values()
        }
        if existing_dimensions and dimensions != existing_dimensions:
            raise ValueError("record dimensions must match the existing collection")

        for record in normalized:
            self._records[record.id] = record
        return len(normalized)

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
        for record in self._records.values():
            if len(record.vector) != len(query):
                raise ValueError("query vector dimensions do not match stored records")
            if any(record.metadata.get(key) != value for key, value in metadata_filter.items()):
                continue
            record_norm = math.hypot(*record.vector)
            dot = sum(
                left * (right / record_norm)
                for left, right in zip(normalized_query, record.vector)
            )
            score = dot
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
        deleted = 0
        for record_id in set(normalized):
            if record_id in self._records:
                del self._records[record_id]
                deleted += 1
        return deleted
