"""Append-only, secret-redacting UEIF provider installation audit storage."""
from datetime import datetime, timezone
import hashlib
import json
import os
import re
import uuid


_SENSITIVE_KEY = re.compile(
    r"(?:password|passwd|secret|token|api[_-]?key|private[_-]?key|authorization|cookie|credential)",
    re.IGNORECASE,
)
_INLINE_SECRET = re.compile(
    r"(?i)(bearer\s+)[A-Za-z0-9._~+/=-]+|"
    r"((?:password|passwd|secret|token|api[_-]?key|authorization)\s*[:=]\s*)[^\s,;]+"
)


def redact(value):
    """Return a bounded, JSON-safe copy with common secret fields redacted."""
    if isinstance(value, dict):
        return {
            str(key)[:128]: (
                "[REDACTED]" if _SENSITIVE_KEY.search(str(key))
                else redact(item)
            )
            for key, item in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [redact(item) for item in value[:100]]
    if isinstance(value, bytes):
        value = value.decode("utf-8", errors="replace")
    if isinstance(value, str):
        return _INLINE_SECRET.sub(
            lambda match: (match.group(1) or match.group(2) or "") + "[REDACTED]",
            value[:4096],
        )
    if value is None or isinstance(value, (bool, int, float)):
        return value
    return str(value)[:512]


class JsonlInstallAuditStore:
    """Host-configured append-only JSONL audit store.

    The path is supplied by trusted host configuration, never by a request.
    Files are created with owner-only permissions and opened without following
    a final-component symlink where the platform supports O_NOFOLLOW.
    """

    def __init__(self, path):
        if not isinstance(path, str) or not path.strip():
            raise ValueError("audit path must be a non-empty host-configured path")
        self.path = os.path.abspath(os.path.expanduser(path))

    @staticmethod
    def default_path():
        return os.path.join(
            os.path.expanduser("~"), ".purpleidiot", "ueif-install-audit.jsonl"
        )


    def read(self, limit=100):
        """Read recent records and verify each record's canonical digest."""
        if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 1000:
            raise ValueError("limit must be an integer between 1 and 1000")
        try:
            with open(self.path, "r", encoding="utf-8") as handle:
                lines = handle.readlines()[-limit:]
        except FileNotFoundError:
            return {"records": [], "integrity": "empty"}
        records = []
        for line in lines:
            try:
                record = json.loads(line)
                supplied_digest = record.pop("event_digest")
                canonical = json.dumps(
                    record, sort_keys=True, separators=(",", ":"), ensure_ascii=True
                )
                expected_digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
                record["event_digest"] = supplied_digest
                record["integrity"] = (
                    "verified" if supplied_digest == expected_digest else "failed"
                )
                records.append(record)
            except (ValueError, TypeError, KeyError):
                records.append({"integrity": "invalid_record"})
        overall = "verified" if all(
            item.get("integrity") == "verified" for item in records
        ) else "failed"
        return {"records": records, "integrity": overall}

    def append(self, event):
        if not isinstance(event, dict):
            raise TypeError("audit event must be a dictionary")
        safe_event = redact(event)
        safe_event.setdefault("event_id", uuid.uuid4().hex)
        safe_event.setdefault(
            "recorded_at",
            datetime.now(timezone.utc).isoformat(timespec="seconds"),
        )
        canonical = json.dumps(
            safe_event, sort_keys=True, separators=(",", ":"), ensure_ascii=True
        )
        if len(canonical.encode("utf-8")) > 16384:
            raise ValueError("audit event exceeds the maximum record size")
        safe_event["event_digest"] = hashlib.sha256(
            canonical.encode("utf-8")
        ).hexdigest()
        line = (
            json.dumps(safe_event, sort_keys=True, separators=(",", ":")) + "\n"
        ).encode("utf-8")
        parent = os.path.dirname(self.path)
        os.makedirs(parent, mode=0o700, exist_ok=True)
        flags = os.O_APPEND | os.O_CREAT | os.O_WRONLY
        flags |= getattr(os, "O_NOFOLLOW", 0)
        descriptor = os.open(self.path, flags, 0o600)
        try:
            if hasattr(os, "fchmod"):
                os.fchmod(descriptor, 0o600)
            written = os.write(descriptor, line)
            if written != len(line):
                raise OSError("audit record was not written completely")
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
        return safe_event["event_digest"]

    def read_verified(self):
        """Read records and verify each canonical record digest before returning."""
        records = []
        try:
            handle = open(self.path, "r", encoding="utf-8")
        except FileNotFoundError:
            return records
        with handle:
            for line_number, line in enumerate(handle, 1):
                if not line.strip():
                    continue
                try:
                    event = json.loads(line)
                    supplied_digest = event.pop("event_digest")
                    canonical = json.dumps(
                        event, sort_keys=True, separators=(",", ":"), ensure_ascii=True
                    )
                except (ValueError, KeyError, TypeError) as exc:
                    raise ValueError(
                        "invalid installation audit record at line {}".format(line_number)
                    ) from exc
                expected_digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
                if supplied_digest != expected_digest:
                    raise ValueError(
                        "installation audit digest mismatch at line {}".format(line_number)
                    )
                event["event_digest"] = supplied_digest
                records.append(event)
        return records


__all__ = ["JsonlInstallAuditStore", "redact"]
