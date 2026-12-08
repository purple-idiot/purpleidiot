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
from ..eda import ArtifactRef, DesignRef, PayloadRef, ProjectManifest


SCHEMA_VERSION = "1.0"
_MAX_PAYLOAD_BYTES = 2 * 1024 * 1024
_MAX_NATIVE_ARTIFACT_BYTES = 64 * 1024 * 1024
_MAX_PROJECT_ARTIFACTS = 32
_ARTIFACT_LOCATION = re.compile(r"^workspace://eda/artifacts/([0-9a-f]{64})\.([a-z0-9_]{1,16})$")


class EDAStudioProjectNotFoundError(LookupError):
    """Raised when an EDA workbench project is not present."""


class EDAStudioAdapterNotFoundError(LookupError):
    """Raised when a host-configured EDA adapter is unavailable."""


class EDAStudioJobNotFoundError(LookupError):
    """Raised when an EDA workbench job is not present."""


class EDAStudioEngineeringLoopNotFoundError(LookupError):
    """Raised when a durable engineering loop is not present."""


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
        self.artifact_root = self.root_path / "artifacts"
        self.payload_root.mkdir(parents=True, exist_ok=True)
        self.artifact_root.mkdir(parents=True, exist_ok=True)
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
            if len(manifest.artifacts) > _MAX_PROJECT_ARTIFACTS:
                raise ValueError("EDA project exceeds the native artifact limit")
            for artifact in manifest.artifacts:
                match = _ARTIFACT_LOCATION.fullmatch(artifact.location)
                if artifact.role != "input" or match is None or match.group(1) != artifact.sha256:
                    raise ValueError("EDA native artifact reference is invalid")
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

    def _store_native_artifact(self, content, suffix):
        if not isinstance(content, bytes):
            raise TypeError("native artifact content must be bytes")
        if not content or len(content) > _MAX_NATIVE_ARTIFACT_BYTES:
            raise ValueError("native artifact must be between 1 byte and 64 MiB")
        if not isinstance(suffix, str) or not re.fullmatch(r"[a-z0-9_]{1,16}", suffix):
            raise ValueError("native artifact suffix must be a safe lowercase extension")
        digest = hashlib.sha256(content).hexdigest()
        destination = self.artifact_root / (digest + "." + suffix)
        if destination.exists() or destination.is_symlink():
            if destination.is_symlink() or destination.resolve().parent != self.artifact_root.resolve():
                raise ValueError("EDA native artifact reference escapes the workspace")
            existing = destination.read_bytes()
            if hashlib.sha256(existing).hexdigest() != digest:
                raise ValueError("existing EDA native artifact failed digest verification")
            return digest, destination
        fd, temporary = tempfile.mkstemp(prefix=".eda-artifact-", suffix=".tmp", dir=str(self.artifact_root))
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(content)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, destination)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)
        return digest, destination

    def attach_native_artifact(
        self, project_id, artifact_id, media_type, content, suffix,
    ):
        """Attach immutable native bytes from trusted host code, never a client path."""
        project_id = self._text(project_id, "project_id")
        artifact_id = self._text(artifact_id, "artifact_id")
        media_type = self._text(media_type, "media_type")
        if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9.+-]{0,127}/[a-zA-Z0-9][a-zA-Z0-9.+-]{0,127}", media_type):
            raise ValueError("media_type must be a valid type/subtype token")
        with self._lock:
            data = self._read()
            record = data["projects"].get(project_id)
            if record is None:
                raise EDAStudioProjectNotFoundError("EDA workbench project was not found")
            manifest = ProjectManifest.from_dict(record["manifest"])
            digest, destination = self._store_native_artifact(content, suffix)
            location = "workspace://eda/artifacts/{}.{}".format(digest, suffix)
            artifact = ArtifactRef(
                artifact_id, "input", media_type, location, digest, len(content),
            )
            existing = next((item for item in manifest.artifacts if item.artifact_id == artifact_id), None)
            if existing is not None:
                if existing != artifact:
                    raise ValueError("native artifact ID is already bound to different content")
                return artifact.as_dict()
            if len(manifest.artifacts) >= _MAX_PROJECT_ARTIFACTS:
                raise ValueError("EDA project has reached the native artifact limit")
            updated = replace(manifest, artifacts=manifest.artifacts + (artifact,))
            record["manifest"] = updated.as_dict()
            self._write(data)
        return artifact.as_dict()

    def read_native_artifact(self, project_id, artifact_id):
        """Read one attached artifact after workspace containment and digest checks."""
        project = self.get_project(project_id)
        manifest = ProjectManifest.from_dict(project["manifest"])
        artifact = next(
            (item for item in manifest.artifacts if item.artifact_id == artifact_id),
            None,
        )
        if artifact is None:
            raise EDAStudioProjectNotFoundError("native artifact was not found in this project")
        match = _ARTIFACT_LOCATION.fullmatch(artifact.location)
        if match is None or match.group(1) != artifact.sha256:
            raise ValueError("native artifact location is invalid")
        path = self.artifact_root / (match.group(1) + "." + match.group(2))
        if path.is_symlink() or path.resolve().parent != self.artifact_root.resolve():
            raise ValueError("EDA native artifact reference escapes the workspace")
        try:
            content = path.read_bytes()
        except OSError as exc:
            raise ValueError("EDA native artifact is unavailable") from exc
        if (
            not content or len(content) > _MAX_NATIVE_ARTIFACT_BYTES
            or len(content) != artifact.size_bytes
            or hashlib.sha256(content).hexdigest() != artifact.sha256
        ):
            raise ValueError("EDA native artifact failed integrity verification")
        return content

    def resolve_native_artifact_path(self, artifact):
        """Trusted adapter resolver for a content-addressed native artifact URI."""
        if not isinstance(artifact, ArtifactRef):
            raise TypeError("artifact must be an ArtifactRef")
        match = _ARTIFACT_LOCATION.fullmatch(artifact.location)
        if match is None or match.group(1) != artifact.sha256:
            raise ValueError("adapter artifact location is invalid")
        path = self.artifact_root / (match.group(1) + "." + match.group(2))
        if path.is_symlink() or path.resolve().parent != self.artifact_root.resolve():
            raise ValueError("EDA native artifact reference escapes the workspace")
        try:
            content = path.read_bytes()
        except OSError as exc:
            raise ValueError("EDA native artifact is unavailable") from exc
        if (
            not content or len(content) > _MAX_NATIVE_ARTIFACT_BYTES
            or len(content) != artifact.size_bytes
            or hashlib.sha256(content).hexdigest() != artifact.sha256
        ):
            raise ValueError("EDA native artifact failed integrity verification")
        return str(path)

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


class EDAStudioJobStore:
    """Atomic local persistence for UEIF jobs, requests, results and provenance."""

    SCHEMA_VERSION = "1.0"

    def __init__(self, root_path):
        from ..eda import EDAJob

        self.root_path = Path(root_path).expanduser()
        self.root_path.mkdir(parents=True, exist_ok=True)
        self.registry_path = self.root_path / "jobs.json"
        self._lock = threading.RLock()
        self._job_type = EDAJob
        if not self.registry_path.exists():
            self._write({
                "schema_version": self.SCHEMA_VERSION,
                "jobs": {}, "requests": {}, "results": {}, "provenance": {},
            })
        self._read()

    def _read(self):
        try:
            data = json.loads(self.registry_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError("EDA job registry is unreadable") from exc
        if not isinstance(data, dict) or data.get("schema_version") != self.SCHEMA_VERSION:
            raise ValueError("unsupported EDA job registry schema")
        for key in ("jobs", "requests", "results", "provenance"):
            if not isinstance(data.get(key), dict):
                raise ValueError("EDA job registry {} index is invalid".format(key))
        for job_id, record in data["jobs"].items():
            if not isinstance(record, dict) or record.get("job_id") != job_id:
                raise ValueError("EDA job record identity is invalid")
            self._job_type(**record)
        return data

    def _write(self, data):
        rendered = json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n"
        fd, temporary = tempfile.mkstemp(prefix=".eda-jobs-", suffix=".json", dir=str(self.root_path))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                stream.write(rendered)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, self.registry_path)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)

    def create(self, job):
        if not isinstance(job, self._job_type):
            raise TypeError("job must be an EDAJob")
        with self._lock:
            data = self._read()
            if job.job_id in data["jobs"]:
                raise ValueError("job_id is already stored")
            data["jobs"][job.job_id] = job.as_dict()
            self._write(data)
        return job

    def get(self, job_id):
        if not isinstance(job_id, str) or not job_id.strip():
            raise ValueError("job_id must be a non-empty string")
        with self._lock:
            record = self._read()["jobs"].get(job_id.strip())
        if record is None:
            raise KeyError(job_id)
        return self._job_type(**record)

    def update(self, job):
        if not isinstance(job, self._job_type):
            raise TypeError("job must be an EDAJob")
        with self._lock:
            data = self._read()
            existing = data["jobs"].get(job.job_id)
            if existing is None:
                raise KeyError(job.job_id)
            previous = self._job_type(**existing)
            if (
                previous.request_id != job.request_id
                or previous.request_digest != job.request_digest
                or previous.adapter_id != job.adapter_id
                or previous.created_at != job.created_at
            ):
                raise ValueError("job identity fields cannot be changed")
            data["jobs"][job.job_id] = job.as_dict()
            self._write(data)
        return job

    def list(self):
        with self._lock:
            records = list(self._read()["jobs"].values())
        records.sort(key=lambda item: (item["updated_at"], item["created_at"]), reverse=True)
        return [self._job_type(**item) for item in records]

    def save_request(self, request):
        with self._lock:
            data = self._read()
            existing = data["requests"].get(request.request_id)
            rendered = request.as_dict()
            if existing is not None and existing != rendered:
                raise ValueError("request identity is already stored with different content")
            data["requests"][request.request_id] = rendered
            self._write(data)

    def get_request(self, request_id):
        from ..eda import ArtifactRef, DesignRef, EDARequest

        with self._lock:
            value = self._read()["requests"].get(request_id)
        if value is None:
            raise KeyError(request_id)
        return EDARequest(
            request_id=value["request_id"],
            project_id=value["project_id"],
            design_ref=DesignRef(**value["design_ref"]),
            operation=value["operation"],
            input_artifacts=tuple(ArtifactRef(**item) for item in value.get("input_artifacts", [])),
            options=value.get("options", {}),
            idempotency_key=value.get("idempotency_key"),
            schema_version=value.get("schema_version", "1.0"),
        )

    def save_result(self, result):
        with self._lock:
            data = self._read()
            data["results"][result.request_digest] = result.as_dict()
            self._write(data)

    def get_result(self, request_digest):
        from ..eda import ArtifactRef, EDAResult

        with self._lock:
            value = self._read()["results"].get(request_digest)
        if value is None:
            return None
        return EDAResult(
            request_digest=value["request_digest"],
            adapter_id=value["adapter_id"],
            adapter_version=value["adapter_version"],
            tool_name=value["tool_name"],
            tool_version=value["tool_version"],
            status=value["status"],
            summary=value["summary"],
            output_artifacts=tuple(ArtifactRef(**item) for item in value.get("output_artifacts", [])),
            error_code=value.get("error_code"),
            provider_metadata=value.get("provider_metadata", {}),
            schema_version=value.get("schema_version", "1.0"),
        )

    def save_provenance(self, record):
        with self._lock:
            data = self._read()
            data["provenance"][record.job_id] = record.as_dict()
            self._write(data)

    def get_provenance(self, job_id):
        with self._lock:
            return self._read()["provenance"].get(job_id)


class EDAStudioWorkspace:
    """Studio facade joining project onboarding, adapter execution and evidence."""

    def __init__(
        self, root_path, tacto_workspace, adapters=(),
        engineering_policies=(), approval_authorizer=None,
    ):
        from ..eda import AdapterRegistry, EDAService
        from ..ai.engineering import EngineeringActionRegistry
        from ..ai.engineering_loop import EngineeringLoopCoordinator
        from ..ai.sqlite_engineering_loop_store import SQLiteEngineeringLoopStore

        self.root_path = Path(root_path).expanduser()
        self.tacto_workspace = tacto_workspace
        self.projects = EDAStudioProjectStore(self.root_path)
        self.adapter_registry = AdapterRegistry()
        for adapter in adapters:
            self.register_adapter(adapter)
        self.job_store = EDAStudioJobStore(self.root_path / "jobs")
        self.eda_service = EDAService(self.adapter_registry, self.job_store)
        self.engineering_action_registry = EngineeringActionRegistry(
            self.adapter_registry, approval_authorizer=approval_authorizer,
        )
        for policy in engineering_policies:
            self.engineering_action_registry.register_policy(policy)
        self.engineering_loop_store = SQLiteEngineeringLoopStore(
            self.root_path / "engineering-loops.sqlite3",
            owner_id="studio-local",
        )
        self.engineering_loop_coordinator = EngineeringLoopCoordinator(
            self.engineering_action_registry, self.eda_service,
            self.engineering_loop_store,
        )

    def register_adapter(self, adapter, replace=False):
        """Register an adapter instance supplied explicitly by trusted host code."""
        return self.adapter_registry.register(adapter, replace=replace)

    def list_tools(self):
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

    def diagnostics(self):
        """Report host configuration coverage without executing any provider."""
        tools = self.list_tools()["tools"]
        policies = self.engineering_action_registry.list_policies()
        by_adapter = {}
        for policy in policies:
            by_adapter.setdefault(policy.adapter_id, set()).add(policy.operation)
        adapters = []
        warnings = []
        for tool in tools:
            configured = sorted(by_adapter.get(tool["adapter_id"], set()))
            missing = sorted(set(tool["operations"]) - set(configured))
            adapters.append({
                "adapter_id": tool["adapter_id"],
                "tool_name": tool["tool_name"],
                "tool_version": tool["tool_version"],
                "adapter_version": tool["adapter_version"],
                "declared_operations": tool["operations"],
                "policy_operations": configured,
                "operations_without_policy": missing,
            })
            if missing:
                warnings.append(
                    "{} has no registered engineering policy for: {}".format(
                        tool["adapter_id"], ", ".join(missing),
                    )
                )
        if not tools:
            warnings.append("No EDA adapters are configured by the trusted Studio host.")
        return {
            "status": "configured" if tools and not warnings else "incomplete",
            "adapter_count": len(tools),
            "policy_count": len(policies),
            "adapters": adapters,
            "warnings": warnings,
            "mode": "configuration-only; no provider executable or job was invoked",
        }

    @staticmethod
    def _contains_request_secret(value):
        sensitive_key = re.compile(
            r"(?i)(?:^|[_-])(api[_-]?key|access[_-]?token|refresh[_-]?token|password|secret|authorization)(?:$|[_-])"
        )
        sensitive_value = re.compile(
            r"(?i)\b(?:bearer\s+[A-Za-z0-9._~+/-]+=*|(?:api[_-]?key|access[_-]?token|refresh[_-]?token|password|secret|authorization)\s*[:=]\s*[^\s,;]+)"
        )
        if isinstance(value, dict):
            return any(
                (isinstance(key, str) and sensitive_key.search(key))
                or EDAStudioWorkspace._contains_request_secret(item)
                for key, item in value.items()
            )
        if isinstance(value, (list, tuple)):
            return any(EDAStudioWorkspace._contains_request_secret(item) for item in value)
        if isinstance(value, str):
            return bool(sensitive_value.search(value))
        return False

    def _build_request(self, project_id, payload):
        from ..eda import ArtifactRef, EDARequest

        if not isinstance(payload, dict):
            raise TypeError("adapter selection must be an object")
        allowed = {"adapter_id", "operation", "output_format", "options", "artifact_ids"}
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
        reserved = {"ueif_input_format", "ueif_input_formats", "ueif_artifact_ids", "ueif_output_format", "ueif_payload_ref"}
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
        if self._contains_request_secret(options):
            raise ValueError(
                "request options must not contain credentials; configure secrets in trusted host adapter code"
            )

        project = self.projects.get_project(project_id)
        try:
            adapter = self.adapter_registry.get(adapter_id)
        except KeyError as exc:
            raise EDAStudioAdapterNotFoundError("configured EDA adapter was not found") from exc
        capabilities = adapter.capabilities
        if operation not in capabilities.operations:
            raise ValueError("selected adapter does not support the requested operation")
        payload_ref = project["manifest"]["payload_ref"]
        manifest = ProjectManifest.from_dict(project["manifest"])
        selected_ids = payload.get("artifact_ids")
        if selected_ids is None:
            selected_artifacts = ()
        else:
            if (
                not isinstance(selected_ids, list) or not selected_ids
                or len(selected_ids) > _MAX_PROJECT_ARTIFACTS
                or any(not isinstance(item, str) or not item.strip() for item in selected_ids)
                or len(selected_ids) != len(set(selected_ids))
            ):
                raise ValueError("artifact_ids must be a non-empty list of unique registered artifact IDs")
            by_id = {item.artifact_id: item for item in manifest.artifacts}
            if any(item not in by_id for item in selected_ids):
                raise ValueError("one or more selected native artifacts are not registered to this project")
            selected_artifacts = tuple(by_id[item] for item in selected_ids)

        if selected_artifacts:
            input_artifacts = selected_artifacts
            input_bytes = tuple(
                self.projects.read_native_artifact(project_id, item.artifact_id)
                for item in selected_artifacts
            )
            input_formats = tuple(item.media_type for item in selected_artifacts)
        else:
            payload_bytes = self.projects.read_payload(project_id)
            input_format = payload_ref["media_type"]
            input_artifacts = (ArtifactRef(
                "source-" + project["payload_sha256"][:24],
                "input", input_format, payload_ref["uri"],
                project["payload_sha256"], len(payload_bytes),
            ),)
            input_bytes = (payload_bytes,)
            input_formats = (input_format,)

        if capabilities.input_formats and any(
            item not in capabilities.input_formats for item in input_formats
        ):
            raise ValueError("selected adapter does not support one or more project input formats")
        if output_format is not None and output_format not in capabilities.output_formats:
            raise ValueError("selected adapter does not support the requested output format")

        request_options = dict(options)
        request_options["ueif_input_format"] = input_formats[0]
        request_options["ueif_input_formats"] = list(input_formats)
        request_options["ueif_artifact_ids"] = [item.artifact_id for item in input_artifacts]
        request_options["ueif_output_format"] = output_format
        request_options["ueif_payload_ref"] = payload_ref
        request = EDARequest(
            request_id=uuid.uuid4().hex,
            project_id=project["project_id"],
            design_ref=DesignRef(**project["manifest"]["design_ref"]),
            operation=operation,
            input_artifacts=tuple(input_artifacts),
            options=request_options,
        )
        return project, adapter, request, input_artifacts, input_bytes, output_format

    def validate_selection(self, project_id, payload):
        project, adapter, request, input_artifact, payload_bytes, output_format = self._build_request(project_id, payload)
        try:
            adapter.validate(request)
        except Exception as exc:
            from ..eda.jobs import normalize_adapter_error
            code, message = normalize_adapter_error(exc)
            raise EDAStudioAdapterValidationError(code, message) from exc
        return {
            "valid": True,
            "project_id": project["project_id"],
            "adapter_id": adapter.capabilities.adapter_id,
            "operation": request.operation,
            "input_format": input_artifact[0].media_type,
            "input_formats": [item.media_type for item in input_artifact],
            "artifact_ids": [item.artifact_id for item in input_artifact],
            "output_format": output_format,
            "request_digest": request.digest(),
            "submitted": False,
        }

    def submit_selection(self, project_id, payload):
        project, adapter, request, input_artifact, payload_bytes, output_format = self._build_request(project_id, payload)
        self.job_store.save_request(request)
        job = self.eda_service.submit(request, adapter.capabilities.adapter_id, uuid.uuid4().hex)
        if job.terminal:
            job = self._finalize_job(job)
        return self._job_summary(job)

    def list_engineering_policies(self):
        return {"policies": [
            {
                "adapter_id": item.adapter_id,
                "operation": item.operation,
                "allowed_domains": list(item.allowed_domains),
                "accepted_input_media_types": list(item.accepted_input_media_types),
                "approval_required": item.approval_required,
                "policy_digest": item.digest(),
            }
            for item in self.engineering_action_registry.list_policies()
        ]}

    def list_engineering_loops(self, project_id=None):
        return {"runs": [
            run.as_dict() for run in self.engineering_loop_store.list(project_id=project_id)
        ]}

    def _require_engineering_loop(self, run_id):
        try:
            return self.engineering_loop_coordinator.get(run_id)
        except KeyError as exc:
            raise EDAStudioEngineeringLoopNotFoundError(
                "EDA engineering loop was not found"
            ) from exc

    def get_engineering_loop(self, run_id):
        return self._require_engineering_loop(run_id).as_dict()

    def start_engineering_loop(self, project_id, payload):
        if not isinstance(payload, dict):
            raise TypeError("engineering loop request must be an object")
        allowed = {"run_id", "adapter_id", "operation", "output_format", "options"}
        unknown = set(payload) - allowed
        if unknown:
            raise ValueError("unsupported engineering loop fields: " + ", ".join(sorted(unknown)))
        run_id = self._required_text(payload.get("run_id"), "run_id")
        selection = {key: value for key, value in payload.items() if key != "run_id"}
        project, adapter, request, input_artifact, payload_bytes, output_format = self._build_request(
            project_id, selection,
        )
        self.job_store.save_request(request)
        run = self.engineering_loop_coordinator.start(
            run_id, request, adapter.capabilities.adapter_id,
        )
        return run.as_dict()

    def approve_engineering_loop(self, run_id, payload):
        if not isinstance(payload, dict) or set(payload) != {"reviewer_id"}:
            raise ValueError("approval requires exactly reviewer_id")
        reviewer = self._required_text(payload.get("reviewer_id"), "reviewer_id")
        return self.engineering_loop_coordinator.approve(run_id, reviewer).as_dict()

    def reject_engineering_loop(self, run_id, payload):
        if not isinstance(payload, dict) or set(payload) != {"reviewer_id"}:
            raise ValueError("rejection requires exactly reviewer_id")
        reviewer = self._required_text(payload.get("reviewer_id"), "reviewer_id")
        return self.engineering_loop_coordinator.reject(run_id, reviewer).as_dict()

    def execute_engineering_loop(self, run_id):
        run = self.engineering_loop_coordinator.execute(run_id)
        if run.current_step.job_id:
            job = self._require_job(run.current_step.job_id)
            if job.terminal:
                self._finalize_job(job)
        return run.as_dict()

    def refresh_engineering_loop(self, run_id):
        run = self.engineering_loop_coordinator.refresh(run_id)
        if run.state == "awaiting_assessment":
            job = self._require_job(run.current_step.job_id)
            if job.terminal:
                self._finalize_job(job)
        return run.as_dict()

    def assess_engineering_loop(self, run_id, payload):
        from ..ai.engineering_loop import EngineeringAssessment, EngineeringFinding

        if not isinstance(payload, dict):
            raise TypeError("assessment must be an object")
        allowed = {"assessment_id", "outcome", "summary", "findings"}
        if set(payload) - allowed or not {"assessment_id", "outcome", "summary"}.issubset(payload):
            raise ValueError("assessment requires assessment_id, outcome and summary; only findings are optional")
        findings_value = payload.get("findings", [])
        if not isinstance(findings_value, list) or len(findings_value) > 500:
            raise ValueError("findings must be a list of at most 500 items")
        findings = []
        for item in findings_value:
            if not isinstance(item, dict) or set(item) - {
                "finding_id", "code", "severity", "message", "evidence_artifact_ids",
            } or not {"finding_id", "code", "severity", "message"}.issubset(item):
                raise ValueError("each finding must contain only its typed fields")
            if self._contains_request_secret(item):
                raise ValueError("finding content must not contain credentials")
            evidence_ids = item.get("evidence_artifact_ids", [])
            if not isinstance(evidence_ids, list):
                raise TypeError("evidence_artifact_ids must be a list")
            findings.append(EngineeringFinding(
                item["finding_id"], item["code"], item["severity"],
                item["message"], tuple(evidence_ids),
            ))
        if self._contains_request_secret(payload.get("summary", "")):
            raise ValueError("assessment summary must not contain credentials")
        run = self._require_engineering_loop(run_id)
        result = self.job_store.get_result(run.current_step.request_digest)
        if result is None:
            raise ValueError("the exact provider result is not yet available for assessment")
        assessment = EngineeringAssessment(
            payload["assessment_id"], run.current_step.request_digest,
            result.digest(), payload["outcome"], payload["summary"], tuple(findings),
        )
        return self.engineering_loop_coordinator.assess(
            run_id, result, assessment,
        ).as_dict()

    def propose_engineering_loop_correction(self, run_id, payload):
        if not isinstance(payload, dict):
            raise TypeError("correction request must be an object")
        allowed = {"project_id", "adapter_id", "operation", "output_format", "options"}
        unknown = set(payload) - allowed
        if unknown or not {"project_id", "adapter_id", "operation"}.issubset(payload):
            raise ValueError("correction requires project_id, adapter_id and operation")
        project_id = self._required_text(payload["project_id"], "project_id")
        selection = {key: value for key, value in payload.items() if key != "project_id"}
        project, adapter, request, input_artifact, payload_bytes, output_format = self._build_request(
            project_id, selection,
        )
        self.job_store.save_request(request)
        return self.engineering_loop_coordinator.propose_correction(
            run_id, request, adapter.capabilities.adapter_id,
        ).as_dict()

    def engineering_loop_review_package(self, run_id):
        run = self._require_engineering_loop(run_id)
        results = {}
        for step in run.steps:
            if step.result_digest:
                result = self.job_store.get_result(step.request_digest)
                if result is None:
                    raise ValueError("a recorded provider result is unavailable from the Studio job store")
                results[step.iteration] = result
        return self.engineering_loop_coordinator.build_review_package(
            run_id, results,
        )

    def engineering_loop_events(self, run_id):
        self._require_engineering_loop(run_id)
        return {"events": self.engineering_loop_store.events(run_id)}

    def close(self):
        self.engineering_loop_store.close()

    def _require_job(self, job_id):
        try:
            return self.job_store.get(job_id)
        except KeyError as exc:
            raise EDAStudioJobNotFoundError("EDA workbench job was not found") from exc

    def _require_adapter(self, adapter_id):
        try:
            return self.adapter_registry.get(adapter_id)
        except KeyError as exc:
            raise EDAStudioAdapterNotFoundError(
                "the job's adapter must be explicitly configured by the Studio host"
            ) from exc

    def refresh_job(self, job_id):
        existing = self._require_job(job_id)
        if not existing.terminal:
            self._require_adapter(existing.adapter_id)
        job = self.eda_service.refresh(job_id)
        if job.terminal:
            job = self._finalize_job(job)
        return self._job_detail(job)

    def cancel_job(self, job_id):
        existing = self._require_job(job_id)
        if not existing.terminal:
            self._require_adapter(existing.adapter_id)
        job = self.eda_service.cancel(job_id)
        if job.terminal:
            job = self._finalize_job(job)
        return self._job_detail(job)

    def list_jobs(self):
        return {"jobs": [self._job_summary(job) for job in self.job_store.list()]}

    def get_job(self, job_id):
        return self._job_detail(self._require_job(job_id))

    @staticmethod
    def _safe_provider_summary(value):
        rendered = " ".join(str(value or "").split())
        rendered = re.sub(
            r"(?i)\b(api[_-]?key|access[_-]?token|refresh[_-]?token|password|secret|authorization)\b(\s*[:=]\s*|\s+)(?:Bearer\s+)?[^\s,;]+",
            r"\1=[REDACTED]", rendered,
        )
        rendered = re.sub(r"(?i)\bbearer\s+[A-Za-z0-9._~+/-]+=*", "Bearer [REDACTED]", rendered)
        rendered = re.sub(r"(https?://[^\s?]+)\?[^\s]+", r"\1?[REDACTED]", rendered)
        return rendered[:1024] or "Provider completed without a summary."

    @staticmethod
    def _safe_error_code(value):
        return value if isinstance(value, str) and re.fullmatch(r"[a-z][a-z0-9_.-]{0,63}", value) else "provider_error"

    def _finalize_job(self, job):
        from ..eda import (
            ArtifactRef, EDAResult, ProjectManifest, build_provenance_record,
            verify_artifact_bytes,
        )

        result = self.job_store.get_result(job.request_digest)
        if result is not None and self.job_store.get_provenance(job.job_id) is not None:
            return job
        request = self.job_store.get_request(job.request_id)
        adapter = self._require_adapter(job.adapter_id)
        capabilities = adapter.capabilities
        provider_artifacts = ()
        result_reader = getattr(adapter, "result", None)
        if result is None and job.state == "succeeded" and callable(result_reader):
            try:
                candidate = result_reader(job.provider_job_id)
                if (
                    isinstance(candidate, EDAResult)
                    and candidate.request_digest == job.request_digest
                    and candidate.adapter_id == job.adapter_id
                    and candidate.adapter_version == capabilities.adapter_version
                    and candidate.tool_name == capabilities.tool_name
                    and candidate.tool_version == capabilities.tool_version
                    and candidate.status == job.state
                ):
                    provider_artifacts = tuple(candidate.output_artifacts)
                    safe_outputs = []
                    for artifact in provider_artifacts:
                        safe_id = "artifact-" + hashlib.sha256(
                            artifact.artifact_id.encode("utf-8")
                        ).hexdigest()[:24]
                        media_type = artifact.media_type
                        if not re.fullmatch(r"[A-Za-z0-9.+-]+/[A-Za-z0-9.+-]+", media_type):
                            media_type = "application/octet-stream"
                        safe_outputs.append(ArtifactRef(
                            safe_id, artifact.role, media_type,
                            "artifact://" + safe_id,
                            artifact.sha256, artifact.size_bytes,
                        ))
                    # Do not persist provider metadata, raw artifact IDs or
                    # external locations: these may contain credentials or signed URLs.
                    result = EDAResult(
                        candidate.request_digest, capabilities.adapter_id,
                        capabilities.adapter_version, capabilities.tool_name,
                        capabilities.tool_version, candidate.status,
                        self._safe_provider_summary(candidate.summary),
                        tuple(safe_outputs),
                        self._safe_error_code(candidate.error_code) if candidate.error_code else None,
                        {},
                    )
            except Exception:
                result = None
        if result is None:
            summary = {
                "succeeded": "Provider reported success; structured result was unavailable.",
                "failed": self._safe_provider_summary(job.error_message or "Provider reported a failed job."),
                "cancelled": "Provider confirmed job cancellation.",
                "unknown": "Provider job state is unknown.",
            }.get(job.state, "Provider job reached a terminal state.")
            result = EDAResult(
                request.digest(), capabilities.adapter_id,
                capabilities.adapter_version, capabilities.tool_name,
                capabilities.tool_version, job.state, summary,
                error_code=self._safe_error_code(job.error_code) if job.state == "failed" else None,
                provider_metadata={},
            )
        if job.result_digest != result.digest():
            from ..eda import transition_job
            job = transition_job(job, job.state, result_digest=result.digest())
            job = self.job_store.update(job)
        self.job_store.save_result(result)

        project = self.projects.get_project(request.project_id)
        manifest = ProjectManifest.from_dict(project["manifest"])
        verifications = [
            verify_artifact_bytes(
                request.input_artifacts[0],
                self.projects.read_payload(project["project_id"]),
            )
        ]
        artifact_reader = getattr(adapter, "read_artifact", None)
        original_by_safe_id = {
            "artifact-" + hashlib.sha256(item.artifact_id.encode("utf-8")).hexdigest()[:24]: item
            for item in provider_artifacts
        }
        for artifact in result.output_artifacts:
            original = original_by_safe_id.get(artifact.artifact_id)
            if original is not None and callable(artifact_reader):
                try:
                    content = artifact_reader(original)
                    verifications.append(verify_artifact_bytes(artifact, content))
                except Exception:
                    pass
        provenance = build_provenance_record(
            manifest, request, result, job, uuid.uuid4().hex,
            verifications=tuple(verifications),
        )
        self.job_store.save_provenance(provenance)
        return job

    def _job_summary(self, job):
        result = self.job_store.get_result(job.request_digest)
        provenance = self.job_store.get_provenance(job.job_id)
        public_job = job.as_dict()
        # Provider-scoped identifiers are retained only for host-side polling/cancel.
        public_job.pop("provider_job_id", None)
        public_job["provider_job_id_present"] = bool(job.provider_job_id)
        return {
            **public_job,
            "operation": self.job_store.get_request(job.request_id).operation,
            "result_status": result.status if result else None,
            "artifact_count": len(result.output_artifacts) if result else 0,
            "provenance_id": provenance.get("provenance_id") if provenance else None,
        }

    def _job_detail(self, job):
        summary = self._job_summary(job)
        stored_result = self.job_store.get_result(job.request_digest)
        summary["result"] = self._public_result(stored_result) if stored_result else None
        summary["provenance"] = self.job_store.get_provenance(job.job_id)
        return summary

    def get_job_evidence(self, job_id):
        job = self._require_job(job_id)
        result = self.job_store.get_result(job.request_digest)
        return {
            "job_id": job.job_id,
            "result": self._public_result(result) if result else None,
            "provenance": self.job_store.get_provenance(job.job_id),
        }

    @staticmethod
    def _public_result(result):
        if result is None:
            return None
        value = result.as_dict()
        value.pop("provider_metadata", None)
        return value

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

    def attach_native_artifact(self, project_id, artifact_id, media_type, content, suffix):
        """Trusted in-process host hook; deliberately not exposed as a path-based HTTP API."""
        return self.projects.attach_native_artifact(
            project_id, artifact_id, media_type, content, suffix,
        )

    def resolve_native_artifact_path(self, artifact):
        return self.projects.resolve_native_artifact_path(artifact)


__all__ = [
    "SCHEMA_VERSION",
    "EDAStudioProjectNotFoundError",
    "EDAStudioAdapterNotFoundError",
    "EDAStudioJobNotFoundError",
    "EDAStudioEngineeringLoopNotFoundError",
    "EDAStudioAdapterValidationError",
    "EDAStudioProjectStore",
    "EDAStudioJobStore",
    "EDAStudioWorkspace",
]
