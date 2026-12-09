"""Append-only, hash-chained JSONL audit log for workstation events.

The chain is tamper-evident, not tamper-proof. Protect the host and log file
with operating-system permissions and export checkpoints when required.
"""
import hashlib
import json
import os
from pathlib import Path
import threading

from .contracts import AuditEvent


class AuditIntegrityError(RuntimeError):
    """Raised when an audit record is malformed or the hash chain is broken."""


def _canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":"), allow_nan=False)


def _event_body(event):
    return {
        "event_id": event.event_id,
        "event_type": event.event_type,
        "actor": event.actor,
        "subject_id": event.subject_id,
        "details": dict(event.details),
        "occurred_at": event.occurred_at,
        "previous_hash": event.previous_hash,
    }


class JsonlAuditLog:
    """Serialize audit appends and verify every link in the event hash chain."""

    def __init__(self, path):
        self.path = Path(path).expanduser()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        if not self.path.exists():
            descriptor = os.open(str(self.path), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            os.close(descriptor)
        try:
            os.chmod(str(self.path), 0o600)
        except OSError:
            # Some platforms do not implement POSIX permission bits.
            pass

    def _read_records(self):
        records = []
        try:
            with self.path.open("r", encoding="utf-8") as stream:
                for line_number, line in enumerate(stream, 1):
                    if not line.strip():
                        raise AuditIntegrityError("blank audit line at {}".format(line_number))
                    try:
                        record = json.loads(line)
                    except ValueError as exc:
                        raise AuditIntegrityError(
                            "invalid JSON at audit line {}".format(line_number)
                        ) from exc
                    if not isinstance(record, dict) or set(record) != {"event", "event_hash"}:
                        raise AuditIntegrityError(
                            "invalid audit record shape at line {}".format(line_number)
                        )
                    records.append(record)
        except OSError as exc:
            raise AuditIntegrityError("could not read audit log") from exc
        return records

    def verify(self):
        """Return record count and final digest, or raise on any chain break."""
        with self._lock:
            previous_hash = "0" * 64
            records = self._read_records()
            for index, record in enumerate(records, 1):
                event = record["event"]
                if not isinstance(event, dict) or event.get("previous_hash") != previous_hash:
                    raise AuditIntegrityError(
                        "audit chain predecessor mismatch at record {}".format(index)
                    )
                digest = hashlib.sha256(_canonical(event).encode("utf-8")).hexdigest()
                if record["event_hash"] != digest:
                    raise AuditIntegrityError(
                        "audit event digest mismatch at record {}".format(index)
                    )
                previous_hash = digest
            return {"records": len(records), "head_hash": previous_hash}

    def append(self, event):
        """Append an event only when its predecessor matches the verified log head."""
        if not isinstance(event, AuditEvent):
            raise TypeError("event must be an AuditEvent")
        with self._lock:
            state = self.verify()
            if event.previous_hash != state["head_hash"]:
                raise AuditIntegrityError("event previous_hash does not match current log head")
            body = _event_body(event)
            digest = hashlib.sha256(_canonical(body).encode("utf-8")).hexdigest()
            line = _canonical({"event": body, "event_hash": digest}) + "\n"
            descriptor = os.open(str(self.path), os.O_APPEND | os.O_WRONLY)
            try:
                with os.fdopen(descriptor, "a", encoding="utf-8") as stream:
                    stream.write(line)
                    stream.flush()
                    os.fsync(stream.fileno())
            except Exception:
                # fdopen owns the descriptor after successful construction.
                raise
            return {"event_id": event.event_id, "event_hash": digest}

    def list_events(self, *, limit=100):
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 10000:
            raise ValueError("limit must be between 1 and 10000")
        with self._lock:
            self.verify()
            records = self._read_records()
            return tuple(record["event"] for record in records[-limit:])
