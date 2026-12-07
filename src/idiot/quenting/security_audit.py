"""Host-managed credentials, least-privilege authorization and audit for Quenting.

Quenting stores credential references, never secret values. A host-supplied
resolver is the only component that can retrieve material. Audit records use
a local hash chain and SQLite append-only triggers; this detects accidental
or unsophisticated tampering but is not an external trust anchor.
"""
import hashlib
import json
import math
import os
import re
import sqlite3
import threading
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Protocol


SECURITY_AUDIT_SCHEMA_VERSION = "1.0"
_GENESIS_DIGEST = "0" * 64
_SENSITIVE_KEY = re.compile(
    r"(?:secret|password|passwd|token|api[_-]?key|access[_-]?key|"
    r"private[_-]?key|credential|authorization|client[_-]?secret)",
    re.IGNORECASE,
)
_BEARER = re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/-]+=*")
_ASSIGNMENT = re.compile(
    r"(?i)\b(password|passwd|token|api[_-]?key|access[_-]?key|"
    r"client[_-]?secret)\s*[:=]\s*([^\s,;]+)"
)
_PEM_PRIVATE_KEY = re.compile(
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----"
)


def _nonempty(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("{} must be a non-empty string".format(name))
    return value.strip()


def _utc_datetime(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("{} must be an ISO 8601 timestamp".format(name))
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("{} must be an ISO 8601 timestamp".format(name)) from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("{} must include a timezone".format(name))
    return parsed.astimezone(timezone.utc)


def _now():
    return datetime.now(timezone.utc)


def redact_sensitive(value):
    """Return JSON-safe data with sensitive fields and common inline secrets redacted."""
    if isinstance(value, Mapping):
        return {
            str(key): ("[REDACTED]" if _SENSITIVE_KEY.search(str(key))
                       else redact_sensitive(item))
            for key, item in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [redact_sensitive(item) for item in value]
    if isinstance(value, str):
        result = _PEM_PRIVATE_KEY.sub("[REDACTED PRIVATE KEY]", value)
        result = _BEARER.sub("Bearer [REDACTED]", result)
        return _ASSIGNMENT.sub(lambda match: match.group(1) + "=[REDACTED]", result)
    if value is None or isinstance(value, (bool, int, float)):
        if isinstance(value, float) and not math.isfinite(value):
            return "[NON-FINITE]"
        return value
    return "[UNSUPPORTED VALUE]"


@dataclass(frozen=True)
class CredentialReference:
    """Opaque host secret-manager handle; it is not credential material."""

    provider_id: str
    reference_id: str
    version: str = ""

    def __post_init__(self):
        for name in ("provider_id", "reference_id"):
            _nonempty(getattr(self, name), name)
        if not isinstance(self.version, str):
            raise TypeError("version must be a string")


@dataclass(frozen=True)
class CredentialGrant:
    """One bounded authorization grant supplied by the host application."""

    principal: str
    provider_id: str
    resource_id: str
    operations: tuple
    scopes: tuple
    authorization_id: str
    expires_at_utc: str

    def __post_init__(self):
        for name in ("principal", "provider_id", "resource_id", "authorization_id"):
            _nonempty(getattr(self, name), name)
        for name in ("operations", "scopes"):
            values = getattr(self, name)
            if not isinstance(values, tuple):
                raise TypeError("{} must be a tuple".format(name))
            if any(not isinstance(item, str) or not item.strip() for item in values):
                raise ValueError("{} must contain non-empty strings".format(name))
            if len(set(values)) != len(values):
                raise ValueError("{} must not contain duplicates".format(name))
        if not self.operations:
            raise ValueError("operations must not be empty")
        _utc_datetime(self.expires_at_utc, "expires_at_utc")


@dataclass(frozen=True)
class CredentialRequest:
    """Exact resource/operation request evaluated against one host grant."""

    principal: str
    provider_id: str
    resource_id: str
    operation: str
    required_scopes: tuple
    authorization_id: str

    def __post_init__(self):
        for name in ("principal", "provider_id", "resource_id", "operation",
                     "authorization_id"):
            _nonempty(getattr(self, name), name)
        if not isinstance(self.required_scopes, tuple):
            raise TypeError("required_scopes must be a tuple")
        if any(not isinstance(item, str) or not item.strip()
               for item in self.required_scopes):
            raise ValueError("required_scopes must contain non-empty strings")
        if len(set(self.required_scopes)) != len(self.required_scopes):
            raise ValueError("required_scopes must not contain duplicates")


class CredentialResolver(Protocol):
    """Host-managed secret store adapter. Implementations must not log values."""

    def resolve(self, reference: CredentialReference) -> str:
        ...


class CredentialResolutionError(RuntimeError):
    """Raised when the host secret manager cannot resolve a credential."""


class SecurityAuditError(RuntimeError):
    """Raised when a required security audit write or integrity check fails."""


@dataclass(frozen=True)
class CredentialAccessPolicy:
    """Fail-closed exact-match authorization policy."""

    schema_version: str = SECURITY_AUDIT_SCHEMA_VERSION

    def __post_init__(self):
        if self.schema_version != SECURITY_AUDIT_SCHEMA_VERSION:
            raise ValueError("unsupported security/audit schema version")

    def denial_reason(self, grant, request, now=None):
        if not isinstance(grant, CredentialGrant) or not isinstance(request, CredentialRequest):
            return "invalid_authorization_input"
        if grant.principal != request.principal:
            return "principal_mismatch"
        if grant.provider_id != request.provider_id:
            return "provider_mismatch"
        if grant.resource_id != request.resource_id:
            return "resource_mismatch"
        if grant.authorization_id != request.authorization_id:
            return "authorization_mismatch"
        if request.operation not in grant.operations:
            return "operation_not_granted"
        if not set(request.required_scopes).issubset(set(grant.scopes)):
            return "scope_not_granted"
        instant = now or _now()
        if not isinstance(instant, datetime) or instant.tzinfo is None:
            return "invalid_policy_clock"
        if instant.astimezone(timezone.utc) >= _utc_datetime(
                grant.expires_at_utc, "expires_at_utc"):
            return "grant_expired"
        return None

    def authorize(self, grant, request, now=None):
        reason = self.denial_reason(grant, request, now=now)
        if reason is not None:
            raise PermissionError("credential access denied: {}".format(reason))
        return True


class CredentialLease:
    """Short-lived in-process credential view; repr/str never reveal its value."""

    __slots__ = ("reference_id", "expires_at_utc", "_secret", "_closed")

    def __init__(self, reference_id, secret, expires_at_utc):
        self.reference_id = reference_id
        self.expires_at_utc = expires_at_utc
        self._secret = secret
        self._closed = False

    def __repr__(self):
        return "CredentialLease(reference_id={!r}, secret=[REDACTED], closed={!r})".format(
            self.reference_id, self._closed
        )

    __str__ = __repr__

    def reveal(self):
        """Explicitly reveal the value to the authorized host adapter only."""
        if self._closed:
            raise CredentialResolutionError("credential lease is closed")
        if _now() >= _utc_datetime(self.expires_at_utc, "expires_at_utc"):
            self.close()
            raise CredentialResolutionError("credential lease has expired")
        return self._secret

    def close(self):
        self._secret = ""
        self._closed = True

    def __enter__(self):
        if self._closed:
            raise CredentialResolutionError("credential lease is closed")
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()
        return False


@dataclass(frozen=True)
class SecurityAuditEvent:
    actor: str
    action: str
    resource: str
    decision: str
    reason_code: str
    correlation_id: str
    occurred_at_utc: str = field(default_factory=lambda: _now().isoformat())
    metadata: dict = field(default_factory=dict)

    def __post_init__(self):
        for name in ("actor", "action", "resource", "decision", "reason_code",
                     "correlation_id"):
            _nonempty(getattr(self, name), name)
        _utc_datetime(self.occurred_at_utc, "occurred_at_utc")
        if not isinstance(self.metadata, Mapping):
            raise TypeError("metadata must be a mapping")
        normalized = redact_sensitive(self.metadata)
        try:
            json.dumps(normalized, allow_nan=False, sort_keys=True)
        except (TypeError, ValueError) as exc:
            raise ValueError("metadata must be JSON-compatible") from exc
        object.__setattr__(self, "metadata", normalized)


class SQLiteAuditLog:
    """Durable append-only event log with a verifiable SHA-256 hash chain.

    SQLite triggers reject UPDATE/DELETE through ordinary SQL. A database
    owner can still replace the file or drop triggers; export/anchor digests
    externally when stronger tamper evidence is required.
    """

    def __init__(self, database_path="quenting-security-audit.sqlite3"):
        if not isinstance(database_path, str) or not database_path.strip():
            raise ValueError("database_path must be a non-empty path")
        self.database_path = database_path
        if database_path != ":memory:":
            path = Path(database_path).expanduser()
            path.parent.mkdir(parents=True, exist_ok=True)
            database_path = str(path)
        self._lock = threading.RLock()
        self._closed = False
        self._connection = sqlite3.connect(
            database_path, timeout=30.0, check_same_thread=False
        )
        self._connection.row_factory = sqlite3.Row
        with self._lock:
            self._connection.execute("PRAGMA journal_mode=WAL")
            self._connection.execute("PRAGMA synchronous=FULL")
            self._connection.execute(
                """CREATE TABLE IF NOT EXISTS security_audit_events (
                    sequence INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_json TEXT NOT NULL,
                    previous_digest TEXT NOT NULL,
                    digest TEXT NOT NULL UNIQUE
                )"""
            )
            self._connection.execute(
                """CREATE TRIGGER IF NOT EXISTS security_audit_no_update
                BEFORE UPDATE ON security_audit_events
                BEGIN SELECT RAISE(ABORT, 'security audit log is append-only'); END"""
            )
            self._connection.execute(
                """CREATE TRIGGER IF NOT EXISTS security_audit_no_delete
                BEFORE DELETE ON security_audit_events
                BEGIN SELECT RAISE(ABORT, 'security audit log is append-only'); END"""
            )
            self._connection.commit()
        if database_path != ":memory:":
            try:
                os.chmod(database_path, 0o600)
            except OSError:
                pass

    def _ensure_open(self):
        if self._closed:
            raise SecurityAuditError("audit log is closed")

    @staticmethod
    def _event_payload(event):
        if not isinstance(event, SecurityAuditEvent):
            raise TypeError("event must be a SecurityAuditEvent")
        return {
            "actor": event.actor,
            "action": event.action,
            "resource": event.resource,
            "decision": event.decision,
            "reason_code": event.reason_code,
            "correlation_id": event.correlation_id,
            "occurred_at_utc": event.occurred_at_utc,
            "metadata": redact_sensitive(event.metadata),
        }

    def append(self, event):
        self._ensure_open()
        payload = json.dumps(self._event_payload(event), sort_keys=True,
                             separators=(",", ":"), allow_nan=False)
        with self._lock:
            if not self.verify():
                raise SecurityAuditError("audit chain integrity verification failed")
            row = self._connection.execute(
                "SELECT digest FROM security_audit_events ORDER BY sequence DESC LIMIT 1"
            ).fetchone()
            previous = row["digest"] if row else _GENESIS_DIGEST
            digest = hashlib.sha256(
                (previous + "\n" + payload).encode("utf-8")
            ).hexdigest()
            try:
                cursor = self._connection.execute(
                    "INSERT INTO security_audit_events "
                    "(event_json, previous_digest, digest) VALUES (?, ?, ?)",
                    (payload, previous, digest),
                )
                self._connection.commit()
            except sqlite3.Error as exc:
                self._connection.rollback()
                raise SecurityAuditError("audit append failed") from exc
            return {"sequence": cursor.lastrowid, "digest": digest}

    def read_events(self):
        self._ensure_open()
        with self._lock:
            rows = self._connection.execute(
                "SELECT sequence, event_json, previous_digest, digest "
                "FROM security_audit_events ORDER BY sequence"
            ).fetchall()
        return tuple({
            "sequence": row["sequence"],
            "event": json.loads(row["event_json"]),
            "previous_digest": row["previous_digest"],
            "digest": row["digest"],
        } for row in rows)

    def verify(self):
        """Verify sequence continuity, previous links and event digests."""
        try:
            events = self.read_events()
        except (sqlite3.Error, ValueError, TypeError):
            return False
        previous = _GENESIS_DIGEST
        for expected_sequence, item in enumerate(events, 1):
            if item["sequence"] != expected_sequence:
                return False
            if item["previous_digest"] != previous:
                return False
            payload = json.dumps(item["event"], sort_keys=True,
                                 separators=(",", ":"), allow_nan=False)
            expected = hashlib.sha256(
                (previous + "\n" + payload).encode("utf-8")
            ).hexdigest()
            if item["digest"] != expected:
                return False
            previous = item["digest"]
        return True

    def close(self):
        if not self._closed:
            with self._lock:
                self._connection.close()
                self._closed = True

    def __enter__(self):
        self._ensure_open()
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()
        return False


class CredentialBroker:
    """Authorize and resolve host-managed secrets without persisting values."""

    def __init__(self, resolver, audit_log, policy=None):
        if not callable(getattr(resolver, "resolve", None)):
            raise TypeError("resolver must implement resolve(reference)")
        if not callable(getattr(audit_log, "append", None)):
            raise TypeError("audit_log must implement append(event)")
        self.resolver = resolver
        self.audit_log = audit_log
        self.policy = policy or CredentialAccessPolicy()

    def _audit(self, actor, action, resource, decision, reason, correlation_id,
               metadata=None):
        event = SecurityAuditEvent(
            actor=actor, action=action, resource=resource, decision=decision,
            reason_code=reason, correlation_id=correlation_id,
            metadata=metadata or {},
        )
        try:
            self.audit_log.append(event)
        except Exception as exc:
            raise SecurityAuditError("required security audit write failed") from exc

    def acquire(self, reference, grant, request, correlation_id):
        if not isinstance(reference, CredentialReference):
            raise TypeError("reference must be a CredentialReference")
        _nonempty(correlation_id, "correlation_id")
        if not isinstance(request, CredentialRequest):
            raise TypeError("request must be a CredentialRequest")
        reason = self.policy.denial_reason(grant, request)
        metadata = {
            "provider_id": request.provider_id,
            "resource_id": request.resource_id,
            "operation": request.operation,
            "scopes": list(request.required_scopes),
            "credential_reference_id": reference.reference_id,
        }
        if reference.provider_id != request.provider_id:
            reason = "credential_reference_provider_mismatch"
        if reason is not None:
            self._audit(
                request.principal, "credential.acquire", request.resource_id,
                "denied", reason, correlation_id, metadata
            )
            raise PermissionError("credential access denied: {}".format(reason))
        # Record authorization before the secret manager is invoked. If audit
        # persistence fails, _audit raises and no credential is resolved.
        self._audit(
            request.principal, "credential.acquire", request.resource_id,
            "allowed", "grant_validated", correlation_id, metadata
        )
        try:
            secret = self.resolver.resolve(reference)
        except Exception:
            self._audit(
                request.principal, "credential.resolve", request.resource_id,
                "denied", "credential_resolution_failed", correlation_id, metadata
            )
            raise CredentialResolutionError("host credential resolution failed") from None
        if not isinstance(secret, str) or not secret:
            self._audit(
                request.principal, "credential.resolve", request.resource_id,
                "denied", "credential_resolution_failed", correlation_id, metadata
            )
            raise CredentialResolutionError("host credential resolution failed")
        try:
            expires = _utc_datetime(grant.expires_at_utc, "expires_at_utc").isoformat()
            return CredentialLease(reference.reference_id, secret, expires)
        except Exception:
            secret = ""
            raise
