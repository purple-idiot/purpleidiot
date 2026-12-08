"""Local EDA workbench project onboarding and manifest persistence.

The store keeps neutral UEIF manifests and domain payload snapshots under the
Studio EDA workspace. It never executes providers or accepts arbitrary paths.
"""
from __future__ import annotations

from datetime import datetime, timezone
from dataclasses import replace
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
import threading
import uuid

from ..quenting.netlist import Netlist
from ..quenting.ueif import build_quenting_project_manifest, serialize_quenting_netlist
from ..tacto.ueif import build_tacto_project_manifest, serialize_tacto_product_document
from ..eda import DesignRef, PayloadRef, ProjectManifest


SCHEMA_VERSION = "1.0"
_MAX_PAYLOAD_BYTES = 2 * 1024 * 1024


class EDAStudioProjectNotFoundError(LookupError):
    """Raised when an EDA workbench project is not present."""


class EDAStudioAdapterNotFoundError(LookupError):
    """Raised when a host-configured EDA adapter is unavailable."""


class EDAStudioAdapterValidationError(ValueError):
    """Raised when a selected adapter rejects a request."""

    def __init__(self, code, message):
        self.code = code
        super().__init__(message)


class EDAStudioProjectStore:
    """Atomic local registry for neutral project manifests and source references."""

    def __init__(self, root_path):
        self.root_path = Path(root_path).expanduser()
        self.payload_root = self.root_path / "payloads"
        self.payload_root.mkdir(parents=True, exist_ok=True)
        self.root_path.mkdir(parents=True, exist_ok=True)
        self.registry_path = self.root_path / "projects.json"
        self._lock = threading.RLock()
        if not self.registry_path.exists():
            self._write({"schema_version": SCHEMA_VERSION, "projects": {}, "source_index": {}})
        self._read()

    def _read(self):
        try:
            data = json.loads(self.registry_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError("EDA workbench project registry is unreadable") from exc
        if (
            not isinstance(data, dict)
            or data.get("schema_version") != SCHEMA_VERSION
            or not isinstance(data.get("projects"), dict)
            or not isinstance(data.get("source_index"), dict)
        ):
            raise ValueError("unsupported EDA workbench project registry schema")
        for project_id, record in data["projects"].items():
            if not isinstance(record, dict) or record.get("project_id") != project_id:
                raise ValueError("EDA workbench project record identity is invalid")
            digest = record.get("payload_sha256")
            if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
                raise ValueError("EDA workbench payload digest is invalid")
            manifest = ProjectManifest.from_dict(record.get("manifest"))
            if manifest.project_id != project_id:
                raise ValueError("EDA workbench manifest project identity is invalid")
            if manifest.design_ref.domain != record.get("domain"):
                raise ValueError("EDA workbench manifest domain does not match its source")
            if manifest.payload_ref.uri != "workspace://eda/payloads/{}.json".format(digest):
                raise ValueError("EDA workbench manifest payload reference is invalid")
            domain = self._text(record.get("domain"), "domain")
            source_id = self._text(record.get("source_id"), "source_id")
            source_revision = self._text(record.get("source_revision"), "source_revision")
            if (
                manifest.design_ref.design_id != source_id
                or manifest.design_ref.revision != source_revision
                or (
                    manifest.design_ref.content_digest
                    and manifest.design_ref.content_digest != digest
                )
            ):
                raise ValueError("EDA workbench manifest source identity or digest is invalid")
            source_key = self._source_key(domain, source_id, source_revision)
            if record.get("source_key") != source_key:
                raise ValueError("EDA workbench source identity is invalid")
        for source_key, project_id in data["source_index"].items():
            if project_id not in data["projects"]:
                raise ValueError("EDA workbench source index contains an invalid project reference")
            if data["projects"][project_id].get("source_key") != source_key:
                raise ValueError("EDA workbench source index does not match its project")
        return data

    def _write(self, data):
        payload = json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n"
        fd, temporary = tempfile.mkstemp(prefix=".eda-projects-", suffix=".json", dir=str(self.root_path))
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
    def _text(value, field, limit=160):
        if not isinstance(value, str) or not value.strip() or len(value.strip()) > limit:
            raise ValueError("{} must be a non-empty string of at most {} characters".format(field, limit))
        return value.strip()

    @staticmethod
    def _source_key(domain, source_id, revision):
        return json.dumps([domain, source_id, revision], separators=(",", ":"), ensure_ascii=True)

    def _store_payload(self, content):
        if not isinstance(content, bytes):
            raise TypeError("payload content must be bytes")
        if not content or len(content) > _MAX_PAYLOAD_BYTES:
            raise ValueError("domain payload must be between 1 byte and 2 MiB")
        digest = hashlib.sha256(content).hexdigest()
        destination = self.payload_root / (digest + ".json")
        if destination.exists() or destination.is_symlink():
            if destination.is_symlink() or destination.resolve().parent != self.payload_root.resolve():
                raise ValueError("EDA payload reference escapes the workspace")
            existing = destination.read_bytes()
            if hashlib.sha256(existing).hexdigest() != digest:
                raise ValueError("existing EDA payload failed digest verification")
            return digest
        fd, temporary = tempfile.mkstemp(prefix=".eda-payload-", suffix=".tmp", dir=str(self.payload_root))
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(content)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, destination)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)
        return digest

    def _persist_manifest(self, manifest, source_domain, source_id, payload_bytes):
        if not isinstance(manifest, ProjectManifest):
            raise TypeError("manifest must be a UEIF ProjectManifest")
        digest = hashlib.sha256(payload_bytes).hexdigest()
        if manifest.payload_ref.uri != "workspace://eda/payloads/{}.json".format(digest):
            raise ValueError("manifest payload reference does not match supplied payload bytes")
        if manifest.design_ref.content_digest and manifest.design_ref.content_digest != digest:
            raise ValueError("manifest design digest does not match supplied payload bytes")
        source_key = self._source_key(source_domain, source_id, manifest.design_ref.revision)
        now = datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
        record = {
            "schema_version": SCHEMA_VERSION,
            "project_id": manifest.project_id,
            "name": manifest.name,
            "domain": source_domain,
            "source_id": source_id,
            "source_revision": manifest.design_ref.revision,
            "source_key": source_key,
            "payload_sha256": digest,
            "manifest": manifest.as_dict(),
            "created_at": now,
        }
        with self._lock:
            data = self._read()
            existing = data["source_index"].get(source_key)
            if existing is not None:
                existing_record = data["projects"][existing]
                if existing_record["payload_sha256"] != digest:
                    raise ValueError(
                        "source revision is already onboarded with different content"
                    )
                return self._public(existing_record)
            if manifest.project_id in data["projects"]:
                raise ValueError("UEIF project_id is already registered")
            self._store_payload(payload_bytes)
            data["projects"][manifest.project_id] = record
            data["source_index"][source_key] = manifest.project_id
            self._write(data)
        return self._public(record)

    @staticmethod
    def _public(record):
        return {
            "schema_version": record["schema_version"],
            "project_id": record["project_id"],
            "name": record["name"],
            "domain": record["domain"],
            "source_id": record["source_id"],
            "source_revision": record["source_revision"],
            "payload_sha256": record["payload_sha256"],
            "manifest": record["manifest"],
            "created_at": record["created_at"],
        }

    def onboard_tacto_product(self, tacto_workspace, product_id, metadata=None):
        """Snapshot a TACTO Product through its domain-owned UEIF bridge."""
        product_id = self._text(product_id, "product_id")
        if metadata is not None and not isinstance(metadata, dict):
            raise TypeError("metadata must be an object")
        try:
            product = tacto_workspace.workspace.load_product(product_id)
        except FileNotFoundError as exc:
            raise EDAStudioProjectNotFoundError("TACTO product was not found") from exc
        payload_bytes = serialize_tacto_product_document(product)
        digest = hashlib.sha256(payload_bytes).hexdigest()
        payload_ref = PayloadRef(
            "tacto.product-definition.v1",
            "workspace://eda/payloads/{}.json".format(digest),
        )
        manifest = build_tacto_project_manifest(
            product, payload_ref, metadata=metadata,
        )
        # A UEIF project identifies one immutable design revision, not the
        # long-lived TACTO product record shared by all of its revisions.
        manifest = replace(manifest, project_id=uuid.uuid4().hex)
        return self._persist_manifest(
            manifest, "tacto.product", product.product_id, payload_bytes,
        )

    def onboard_quenting_netlist(self, payload):
        """Import one explicit Quenting logical netlist JSON document."""
        if not isinstance(payload, dict):
            raise TypeError("Quenting onboarding payload must be an object")
        allowed = {"design_id", "revision", "netlist", "metadata"}
        unknown = set(payload) - allowed
        if unknown:
            raise ValueError("unsupported Quenting onboarding fields: " + ", ".join(sorted(unknown)))
        design_id = self._text(payload.get("design_id"), "design_id")
        revision = self._text(payload.get("revision"), "revision")
        metadata = payload.get("metadata")
        if metadata is not None and not isinstance(metadata, dict):
            raise TypeError("metadata must be an object")
        netlist_document = payload.get("netlist")
        netlist = Netlist.from_dict(netlist_document)
        payload_bytes = serialize_quenting_netlist(netlist)
        digest = hashlib.sha256(payload_bytes).hexdigest()
        payload_ref = PayloadRef(
            "quenting.logical-netlist.v1",
            "workspace://eda/payloads/{}.json".format(digest),
        )
        manifest = build_quenting_project_manifest(
            netlist=netlist,
            project_id=uuid.uuid4().hex,
            design_id=design_id,
            design_revision=revision,
            payload_ref=payload_ref,
            metadata=metadata,
        )
        return self._persist_manifest(
            manifest, "quenting.quantum", design_id, payload_bytes,
        )

    def list_projects(self):
        with self._lock:
            data = self._read()
            records = [self._public(item) for item in data["projects"].values()]
        records.sort(key=lambda item: (item["created_at"], item["project_id"]), reverse=True)
        return {"projects": [
            {key: value for key, value in item.items() if key != "manifest"}
            for item in records
        ]}

    def get_project(self, project_id):
        project_id = self._text(project_id, "project_id")
        with self._lock:
            record = self._read()["projects"].get(project_id)
            if record is None:
                raise EDAStudioProjectNotFoundError("EDA workbench project was not found")
            return self._public(record)

    def read_payload(self, project_id):
        """Return a verified payload snapshot for trusted in-process host services."""
        project = self.get_project(project_id)
        digest = project["payload_sha256"]
        path = self.payload_root / (digest + ".json")
        if path.is_symlink() or path.resolve().parent != self.payload_root.resolve():
            raise ValueError("EDA project payload reference escapes the workspace")
        try:
            content = path.read_bytes()
        except OSError as exc:
            raise ValueError("EDA project payload is unavailable") from exc
        if len(content) > _MAX_PAYLOAD_BYTES or hashlib.sha256(content).hexdigest() != digest:
            raise ValueError("EDA project payload failed integrity verification")
        return content


class EDAStudioWorkspace:
    """Studio facade joining TACTO source access to the neutral EDA project store."""

    def __init__(self, root_path, tacto_workspace, adapters=()):
        from ..eda import AdapterRegistry

        self.root_path = Path(root_path).expanduser()
        self.tacto_workspace = tacto_workspace
        self.projects = EDAStudioProjectStore(self.root_path)
        self.adapter_registry = AdapterRegistry()
        for adapter in adapters:
            self.register_adapter(adapter)

    def register_adapter(self, adapter, replace=False):
        """Register an adapter instance supplied explicitly by trusted host code."""
        return self.adapter_registry.register(adapter, replace=replace)

    def list_tools(self):
        """Expose a browser-safe, provider-neutral capability summary."""
        return {"tools": [
            {
                "adapter_id": item.adapter_id,
                "adapter_version": item.adapter_version,
                "tool_name": item.tool_name,
                "tool_version": item.tool_version,
                "operations": list(item.operations),
                "input_formats": list(item.input_formats),
                "output_formats": list(item.output_formats),
            }
            for item in self.adapter_registry.list_capabilities()
        ]}

    def validate_selection(self, project_id, payload):
        """Validate one explicit adapter selection without submitting a provider job."""
        from ..eda import EDARequest

        if not isinstance(payload, dict):
            raise TypeError("adapter selection must be an object")
        allowed = {"adapter_id", "operation", "output_format", "options"}
        unknown = set(payload) - allowed
        if unknown:
            raise ValueError("unsupported adapter selection fields: " + ", ".join(sorted(unknown)))
        adapter_id = self._required_text(payload.get("adapter_id"), "adapter_id")
        operation = self._required_text(payload.get("operation"), "operation")
        output_format = payload.get("output_format")
        if output_format is not None:
            output_format = self._required_text(output_format, "output_format")
        options = payload.get("options", {})
        if not isinstance(options, dict):
            raise TypeError("options must be an object")
        reserved = {"ueif_input_format", "ueif_output_format", "ueif_payload_ref"}
        if reserved.intersection(options):
            raise ValueError("options must not override reserved UEIF request fields")
        try:
            options_bytes = json.dumps(
                options, sort_keys=True, separators=(",", ":"),
                ensure_ascii=True, allow_nan=False,
            ).encode("utf-8")
        except (TypeError, ValueError) as exc:
            raise ValueError("options must contain finite JSON-compatible data") from exc
        if len(options_bytes) > 64 * 1024:
            raise ValueError("adapter request options exceed 64 KiB")
        project = self.projects.get_project(project_id)
        try:
            adapter = self.adapter_registry.get(adapter_id)
        except KeyError as exc:
            raise EDAStudioAdapterNotFoundError("configured EDA adapter was not found") from exc
        capabilities = adapter.capabilities
        if operation not in capabilities.operations:
            raise ValueError("selected adapter does not support the requested operation")
        payload_ref = project["manifest"]["payload_ref"]
        input_format = payload_ref["media_type"]
        if capabilities.input_formats and input_format not in capabilities.input_formats:
            raise ValueError("selected adapter does not support this project's input format")
        if output_format is not None and output_format not in capabilities.output_formats:
            raise ValueError("selected adapter does not support the requested output format")
        request_options = dict(options)
        request_options["ueif_input_format"] = input_format
        request_options["ueif_output_format"] = output_format
        request_options["ueif_payload_ref"] = payload_ref
        request = EDARequest(
            request_id=uuid.uuid4().hex,
            project_id=project["project_id"],
            design_ref=DesignRef(**project["manifest"]["design_ref"]),
            operation=operation,
            options=request_options,
        )
        try:
            adapter.validate(request)
        except Exception as exc:
            from ..eda.jobs import normalize_adapter_error
            code, message = normalize_adapter_error(exc)
            raise EDAStudioAdapterValidationError(code, message) from exc
        return {
            "valid": True,
            "project_id": project["project_id"],
            "adapter_id": capabilities.adapter_id,
            "operation": operation,
            "input_format": input_format,
            "output_format": output_format,
            "request_digest": request.digest(),
            "submitted": False,
        }

    @staticmethod
    def _required_text(value, field):
        if not isinstance(value, str) or not value.strip() or len(value.strip()) > 160:
            raise ValueError("{} must be a non-empty string of at most 160 characters".format(field))
        return value.strip()

    def list_tacto_products(self):
        return {"products": self.tacto_workspace.products()}

    def list_projects(self):
        return self.projects.list_projects()

    def get_project(self, project_id):
        return self.projects.get_project(project_id)

    def onboard_tacto_product(self, product_id, metadata=None):
        return self.projects.onboard_tacto_product(
            self.tacto_workspace, product_id, metadata,
        )

    def onboard_quenting_netlist(self, payload):
        return self.projects.onboard_quenting_netlist(payload)


__all__ = [
    "SCHEMA_VERSION",
    "EDAStudioProjectNotFoundError",
    "EDAStudioAdapterNotFoundError",
    "EDAStudioAdapterValidationError",
    "EDAStudioProjectStore",
    "EDAStudioWorkspace",
]
