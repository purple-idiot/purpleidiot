"""Q11.5 local adapter inventory and explicit selection records.

This store manages metadata and operator intent only. It never imports plugin
code, resolves credentials, connects to providers, or dispatches operations.
"""
from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import tempfile
import threading
import uuid


SCHEMA_VERSION = "1.0"
ADAPTER_KINDS = frozenset({"qpu", "instrument", "foundry", "mes", "other"})
ADAPTER_STATES = frozenset({"offline", "configured", "blocked", "disabled"})
OPERATIONS = frozenset({
    "discover", "read_status", "submit_job", "cancel_job",
    "read_results", "export_evidence", "layout_export",
})


def _now():
    return datetime.now(timezone.utc).isoformat()


def _text(value, name, limit=160):
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > limit:
        raise ValueError("{} must be a non-empty string of at most {} characters".format(name, limit))
    return value.strip()


class QuentingAdapterNotFoundError(LookupError):
    """Raised when an adapter record does not exist."""


class QuentingAdapterStore:
    """Atomic local registry for declared adapter metadata and permissions."""

    def __init__(self, root_path):
        self.root_path = Path(root_path).expanduser()
        self.root_path.mkdir(parents=True, exist_ok=True)
        self.registry_path = self.root_path / "adapters.json"
        self._lock = threading.RLock()
        if not self.registry_path.exists():
            self._write({"schema_version": SCHEMA_VERSION, "adapters": {}, "selected": None})
        self._read()

    def _read(self):
        try:
            data = json.loads(self.registry_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError("Quenting adapter registry is unreadable") from exc
        if (not isinstance(data, dict) or data.get("schema_version") != SCHEMA_VERSION
                or not isinstance(data.get("adapters"), dict)
                or (data.get("selected") is not None and not isinstance(data.get("selected"), str))):
            raise ValueError("unsupported Quenting adapter registry schema")
        return data

    def _write(self, data):
        payload = json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n"
        fd, temporary = tempfile.mkstemp(prefix=".adapters-", suffix=".json", dir=str(self.root_path))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, self.registry_path)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)

    @staticmethod
    def _public(record):
        return json.loads(json.dumps(record, ensure_ascii=False, allow_nan=False))

    def list_adapters(self):
        with self._lock:
            data = self._read()
            records = [self._public(item) for item in data["adapters"].values()]
            records.sort(key=lambda item: (item["display_name"].casefold(), item["adapter_id"]))
            return {"selected_adapter_id": data["selected"], "adapters": records}

    def get_adapter(self, adapter_id):
        with self._lock:
            record = self._read()["adapters"].get(adapter_id)
            if record is None:
                raise QuentingAdapterNotFoundError("Quenting adapter was not found")
            return self._public(record)

    def register_adapter(self, payload):
        if not isinstance(payload, dict):
            raise TypeError("adapter payload must be an object")
        allowed = {"adapter_id", "display_name", "kind", "version", "package_name",
                   "state", "capabilities", "permissions", "credential_reference"}
        unknown = set(payload) - allowed
        if unknown:
            raise ValueError("unsupported adapter fields: " + ", ".join(sorted(unknown)))
        adapter_id = _text(payload.get("adapter_id"), "adapter_id", 100)
        if any(ch not in "abcdefghijklmnopqrstuvwxyz0123456789._-" for ch in adapter_id):
            raise ValueError("adapter_id must use lowercase letters, digits, dot, underscore or hyphen")
        display_name = _text(payload.get("display_name"), "display_name")
        kind = payload.get("kind")
        if kind not in ADAPTER_KINDS:
            raise ValueError("kind must be one of: " + ", ".join(sorted(ADAPTER_KINDS)))
        version = _text(payload.get("version", "unversioned"), "version", 80)
        package_name = payload.get("package_name", "")
        if not isinstance(package_name, str) or len(package_name) > 200:
            raise ValueError("package_name must be a string of at most 200 characters")
        state = payload.get("state", "offline")
        if state not in ADAPTER_STATES:
            raise ValueError("state must be offline, configured, blocked or disabled")
        capabilities = payload.get("capabilities", [])
        permissions = payload.get("permissions", [])
        if not isinstance(capabilities, list) or any(not isinstance(x, str) or not x.strip() for x in capabilities):
            raise ValueError("capabilities must be a list of non-empty strings")
        if len(set(capabilities)) != len(capabilities):
            raise ValueError("capabilities must not contain duplicates")
        if not isinstance(permissions, list) or any(x not in OPERATIONS for x in permissions):
            raise ValueError("permissions contain an unsupported operation")
        if len(set(permissions)) != len(permissions):
            raise ValueError("permissions must not contain duplicates")
        credential_reference = payload.get("credential_reference")
        if credential_reference is not None:
            credential_reference = _text(credential_reference, "credential_reference", 200)
        now = _now()
        record = {
            "schema_version": SCHEMA_VERSION, "adapter_id": adapter_id,
            "display_name": display_name, "kind": kind, "version": version,
            "package_name": package_name, "state": state,
            "capabilities": sorted(capabilities), "permissions": sorted(permissions),
            "credential_reference": credential_reference,
            "created_at": now, "updated_at": now,
        }
        with self._lock:
            data = self._read()
            if adapter_id in data["adapters"]:
                raise ValueError("adapter_id is already registered")
            data["adapters"][adapter_id] = record
            self._write(data)
        return self._public(record)

    def update_adapter(self, adapter_id, payload):
        if not isinstance(payload, dict):
            raise TypeError("adapter update must be an object")
        allowed = {"display_name", "state", "capabilities", "permissions", "credential_reference"}
        if set(payload) - allowed:
            raise ValueError("adapter update contains unsupported fields")
        with self._lock:
            data = self._read()
            record = data["adapters"].get(adapter_id)
            if record is None:
                raise QuentingAdapterNotFoundError("Quenting adapter was not found")
            if "display_name" in payload:
                record["display_name"] = _text(payload["display_name"], "display_name")
            if "state" in payload:
                if payload["state"] not in ADAPTER_STATES:
                    raise ValueError("unsupported adapter state")
                record["state"] = payload["state"]
            if "capabilities" in payload:
                values = payload["capabilities"]
                if not isinstance(values, list) or any(not isinstance(x, str) or not x.strip() for x in values):
                    raise ValueError("capabilities must be a list of non-empty strings")
                if len(set(values)) != len(values):
                    raise ValueError("capabilities must not contain duplicates")
                record["capabilities"] = sorted(values)
            if "permissions" in payload:
                values = payload["permissions"]
                if not isinstance(values, list) or any(x not in OPERATIONS for x in values):
                    raise ValueError("permissions contain an unsupported operation")
                if len(set(values)) != len(values):
                    raise ValueError("permissions must not contain duplicates")
                record["permissions"] = sorted(values)
            if "credential_reference" in payload:
                value = payload["credential_reference"]
                record["credential_reference"] = None if value is None else _text(value, "credential_reference", 200)
            record["updated_at"] = _now()
            self._write(data)
            return self._public(record)

    def select_adapter(self, adapter_id):
        with self._lock:
            data = self._read()
            record = data["adapters"].get(adapter_id)
            if record is None:
                raise QuentingAdapterNotFoundError("Quenting adapter was not found")
            if record["state"] != "configured":
                raise ValueError("only explicitly configured adapters can be selected")
            data["selected"] = adapter_id
            self._write(data)
            return {"selected_adapter_id": adapter_id, "adapter": self._public(record)}

    def clear_selection(self):
        with self._lock:
            data = self._read()
            data["selected"] = None
            self._write(data)
            return {"selected_adapter_id": None}

    def release_gate(self):
        with self._lock:
            data = self._read()
            selected = data["adapters"].get(data["selected"]) if data["selected"] else None
            checks = [
                {"id": "adapter_inventory", "status": "pass", "detail": "Adapter metadata registry is readable."},
                {"id": "explicit_selection", "status": "pass" if selected else "blocked",
                 "detail": "A configured adapter is explicitly selected." if selected else "No configured adapter is selected."},
                {"id": "adapter_state", "status": "pass" if selected and selected["state"] == "configured" else "blocked",
                 "detail": "Selected adapter is marked configured." if selected else "No selected adapter is available."},
                {"id": "permissions", "status": "pass" if selected and selected["permissions"] else "blocked",
                 "detail": "Selected adapter has explicit operation permissions." if selected and selected["permissions"] else "No explicit operation permissions are granted."},
                {"id": "credential_reference", "status": "pass" if selected and selected["credential_reference"] else "blocked",
                 "detail": "Opaque credential reference is present." if selected and selected["credential_reference"] else "Credential reference is not configured; this may be valid for offline adapters."},
            ]
            # Credential reference is informational and not a universal blocker:
            # the selected adapter's declared permissions remain the gate.
            checks[-1]["status"] = "info"
            blockers = [item for item in checks if item["status"] == "blocked"]
            return {
                "schema_version": SCHEMA_VERSION,
                "status": "blocked" if blockers else "ready_for_operator_review",
                "checks": checks,
                "selected_adapter_id": data["selected"],
                "limitations": [
                    "This is a local metadata and permission completeness gate, not a security certification.",
                    "No plugin code is imported, no credentials are resolved and no provider is contacted.",
                    "Accessibility, API and security test suites are reported separately by CI.",
                ],
            }
