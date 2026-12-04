import hashlib
import json
import math
import uuid
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from types import MappingProxyType
from typing import Any, Optional, Protocol, Sequence


MEMORY_KINDS = frozenset(("episodic", "semantic", "working"))

class MemorySnapshotChangedError(ValueError):
    """Raised when a reviewed memory snapshot no longer matches active memory."""




def _validate_scope_value(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("{} must be a non-empty string".format(name))
    return value


def _positive_seconds(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("{} must be a positive finite number".format(name))
    try:
        numeric = float(value)
    except (OverflowError, ValueError):
        raise ValueError("{} must be a positive finite number".format(name))
    if not math.isfinite(numeric) or numeric <= 0:
        raise ValueError("{} must be a positive finite number".format(name))
    return numeric


def _validate_timestamp(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("{} must be a non-empty ISO-8601 timestamp".format(name))
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        raise ValueError("{} must be a valid ISO-8601 timestamp".format(name))
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("{} must include a timezone".format(name))
    return parsed.astimezone(timezone.utc)


def _freeze_metadata(value, path="metadata"):
    """Validate JSON-compatible metadata and recursively make it immutable."""
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("{} values must be finite".format(path))
        return value
    if isinstance(value, Mapping):
        frozen = {}
        for key, item in value.items():
            if not isinstance(key, str):
                raise ValueError("{} keys must be strings".format(path))
            frozen[key] = _freeze_metadata(item, "{}.{}".format(path, key))
        return MappingProxyType(frozen)
    if isinstance(value, (list, tuple)):
        return tuple(
            _freeze_metadata(item, "{}[{}]".format(path, index))
            for index, item in enumerate(value)
        )
    raise ValueError("{} must contain only JSON-compatible values".format(path))


@dataclass(frozen=True)
class MemoryEntry:
    """An immutable, provenance-aware memory record."""

    id: str
    owner_id: str
    namespace: str
    kind: str
    content: str
    metadata: Mapping[str, Any] = field(default_factory=dict)
    source: Optional[str] = None
    created_at: Optional[str] = None
    expires_at: Optional[str] = None

    def __post_init__(self):
        _validate_scope_value(self.id, "id")
        _validate_scope_value(self.owner_id, "owner_id")
        _validate_scope_value(self.namespace, "namespace")
        if not isinstance(self.kind, str) or self.kind not in MEMORY_KINDS:
            raise ValueError("kind must be episodic, semantic, or working")
        if not isinstance(self.content, str) or not self.content.strip():
            raise ValueError("content must be a non-empty string")
        if self.source is not None:
            _validate_scope_value(self.source, "source")
        if not isinstance(self.metadata, Mapping):
            raise TypeError("metadata must be a mapping")
        object.__setattr__(self, "metadata", _freeze_metadata(self.metadata))
        if self.created_at is None:
            created = datetime.now(timezone.utc)
        else:
            created = _validate_timestamp(self.created_at, "created_at")
        object.__setattr__(self, "created_at", created.isoformat())
        if self.expires_at is not None:
            expires = _validate_timestamp(self.expires_at, "expires_at")
            if expires <= created:
                raise ValueError("expires_at must be later than created_at")
            object.__setattr__(self, "expires_at", expires.isoformat())

def memory_snapshot_digest(entries):
    """Return a stable digest for the exact set of memory entries reviewed."""
    def thaw(value):
        if isinstance(value, Mapping):
            return {key: thaw(item) for key, item in value.items()}
        if isinstance(value, tuple):
            return [thaw(item) for item in value]
        return value

    records = []
    for entry in entries:
        if not isinstance(entry, MemoryEntry):
            raise TypeError("snapshot entries must be MemoryEntry instances")
        records.append({
            "id": entry.id, "owner_id": entry.owner_id,
            "namespace": entry.namespace, "kind": entry.kind,
            "content": entry.content, "metadata": thaw(entry.metadata),
            "source": entry.source, "created_at": entry.created_at,
            "expires_at": entry.expires_at,
        })
    records.sort(key=lambda item: (item["owner_id"], item["namespace"], item["id"]))
    payload = json.dumps(records, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class MemoryStore(Protocol):
    """Storage contract for owner- and namespace-scoped memory records."""

    def put(self, entry: MemoryEntry) -> MemoryEntry:
        ...

    def put_if_snapshot(
        self, entry: MemoryEntry, *, expected_snapshot: str,
        idempotent: bool = False
    ) -> MemoryEntry:
        ...

    def get(self, memory_id: str, *, owner_id: str, namespace: str) -> Optional[MemoryEntry]:
        ...

    def list(
        self, *, owner_id: str, namespace: str, kind: Optional[str] = None,
        limit: int = 100, include_expired: bool = False, offset: int = 0
    ) -> Sequence[MemoryEntry]:
        ...

    def search(
        self, query: str, *, owner_id: str, namespace: str,
        kind: Optional[str] = None, limit: int = 10
    ) -> Sequence[MemoryEntry]:
        ...

    def delete(self, memory_id: str, *, owner_id: str, namespace: str) -> bool:
        ...

    def clear(self, *, owner_id: str, namespace: str) -> int:
        ...

    def purge_expired(
        self, *, owner_id: str, namespace: str, now: Optional[str] = None
    ) -> int:
        ...


class MemoryService:
    """Memory API bound to one trusted owner and workspace namespace."""

    def __init__(self, store, *, owner_id, namespace, working_ttl_seconds=86400):
        for method in ("put", "get", "list", "search", "delete", "clear", "purge_expired"):
            if not callable(getattr(store, method, None)):
                raise TypeError("store must implement {}".format(method))
        self.store = store
        self.working_ttl_seconds = _positive_seconds(
            working_ttl_seconds, "working_ttl_seconds"
        )
        self._owner_id = _validate_scope_value(owner_id, "owner_id")
        self._namespace = _validate_scope_value(namespace, "namespace")

    @property
    def owner_id(self):
        return self._owner_id

    @property
    def namespace(self):
        return self._namespace

    def remember(
        self, content, *, kind="episodic", memory_id=None, source=None,
        metadata=None, ttl_seconds=None
    ):
        if not isinstance(kind, str) or kind not in MEMORY_KINDS:
            raise ValueError("kind must be episodic, semantic, or working")
        if not isinstance(content, str) or not content.strip():
            raise ValueError("content must be a non-empty string")
        if memory_id is None:
            memory_id = uuid.uuid4().hex
        if metadata is None:
            metadata = {}
        now = datetime.now(timezone.utc)
        if ttl_seconds is None and kind == "working":
            ttl_seconds = self.working_ttl_seconds
        expires_at = None
        if ttl_seconds is not None:
            ttl_seconds = _positive_seconds(ttl_seconds, "ttl_seconds")
            try:
                expires_at = (now + timedelta(seconds=ttl_seconds)).isoformat()
            except OverflowError:
                raise ValueError("ttl_seconds is too large")
        entry = MemoryEntry(
            id=memory_id,
            owner_id=self.owner_id,
            namespace=self.namespace,
            kind=kind,
            content=content,
            metadata=metadata,
            source=source,
            created_at=now.isoformat(),
            expires_at=expires_at,
        )
        return self.store.put(entry)

    def remember_if_snapshot(
        self, content, *, expected_snapshot, kind="episodic", memory_id=None,
        source=None, metadata=None, ttl_seconds=None, idempotent=False
    ):
        """Persist only if the complete active memory snapshot is unchanged.

        The backing store must provide an atomic put_if_snapshot() operation;
        unsupported stores fail closed rather than performing a racy check/write.
        """
        if not callable(getattr(self.store, "put_if_snapshot", None)):
            raise TypeError("store must implement atomic put_if_snapshot()")
        if not isinstance(idempotent, bool):
            raise TypeError("idempotent must be a boolean")
        if not isinstance(kind, str) or kind not in MEMORY_KINDS:
            raise ValueError("kind must be episodic, semantic, or working")
        if not isinstance(content, str) or not content.strip():
            raise ValueError("content must be a non-empty string")
        if idempotent and memory_id is None:
            raise ValueError("idempotent retries require a caller-supplied stable memory_id")
        if memory_id is None:
            memory_id = uuid.uuid4().hex
        if metadata is None:
            metadata = {}
        now = datetime.now(timezone.utc)
        if ttl_seconds is None and kind == "working":
            ttl_seconds = self.working_ttl_seconds
        expires_at = None
        if ttl_seconds is not None:
            ttl_seconds = _positive_seconds(ttl_seconds, "ttl_seconds")
            try:
                expires_at = (now + timedelta(seconds=ttl_seconds)).isoformat()
            except OverflowError:
                raise ValueError("ttl_seconds is too large")
        entry = MemoryEntry(
            id=memory_id, owner_id=self.owner_id, namespace=self.namespace,
            kind=kind, content=content, metadata=metadata, source=source,
            created_at=now.isoformat(), expires_at=expires_at,
        )
        if idempotent:
            return self.store.put_if_snapshot(
                entry, expected_snapshot=expected_snapshot, idempotent=True
            )
        return self.store.put_if_snapshot(entry, expected_snapshot=expected_snapshot)

    def get(self, memory_id):
        return self.store.get(
            memory_id, owner_id=self.owner_id, namespace=self.namespace
        )

    def list(self, *, kind=None, limit=100, include_expired=False, offset=0):
        if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
            raise ValueError("offset must be a non-negative integer")
        arguments = {
            "owner_id": self.owner_id,
            "namespace": self.namespace,
            "kind": kind,
            "limit": limit,
            "include_expired": include_expired,
        }
        # Keep offset=0 compatible with existing custom stores while allowing
        # paginated maintenance when the store implements offset support.
        if offset:
            arguments["offset"] = offset
        try:
            return self.store.list(**arguments)
        except TypeError as exc:
            if offset:
                raise TypeError(
                    "memory store list() must support offset pagination for complete index maintenance"
                ) from exc
            raise

    def search(self, query, *, kind=None, limit=10):
        return self.store.search(
            query, owner_id=self.owner_id, namespace=self.namespace,
            kind=kind, limit=limit
        )

    def forget(self, memory_id):
        return self.store.delete(
            memory_id, owner_id=self.owner_id, namespace=self.namespace
        )

    def clear(self):
        return self.store.clear(owner_id=self.owner_id, namespace=self.namespace)

    def purge_expired(self, *, now=None):
        if now is None:
            return self.store.purge_expired(
                owner_id=self.owner_id, namespace=self.namespace
            )
        return self.store.purge_expired(
            owner_id=self.owner_id, namespace=self.namespace, now=now
        )
