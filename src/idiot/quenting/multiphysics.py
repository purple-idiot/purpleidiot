"""Provider-neutral multiphysics and packaging analysis adapter contracts.

No electromagnetic, optical, thermal or package solver is bundled. Results
are provider assertions tied to explicit, content-addressed design inputs.
"""
import hashlib
import json
import re
from dataclasses import dataclass, field
from typing import Protocol, runtime_checkable

MULTIPHYSICS_SCHEMA_VERSION = "1.0"
_ANALYSES = frozenset(("electromagnetic", "optical", "thermal", "packaging"))
_STATUSES = frozenset(("completed", "failed", "cancelled", "unknown"))
_SHA256 = re.compile(r"^[0-9a-f]{64}$")


def _text(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("{} must be a non-empty string".format(label))
    return value.strip()


def _mapping(value, label):
    if not isinstance(value, dict):
        raise TypeError("{} must be a dictionary".format(label))
    try:
        return json.loads(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     allow_nan=False))
    except (TypeError, ValueError) as exc:
        raise ValueError("{} must contain finite JSON-compatible data".format(label)) from exc


def _digest(value, label):
    if not isinstance(value, str) or not _SHA256.fullmatch(value):
        raise ValueError("{} must be a lowercase SHA-256 digest".format(label))
    return value


def _hash(value):
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"),
                         ensure_ascii=True, allow_nan=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class MultiphysicsArtifact:
    """Provider-reported output reference; bytes are not fetched or verified."""

    name: str
    role: str
    location: str
    media_type: str
    sha256: str

    def __post_init__(self):
        for key in ("name", "role", "location", "media_type"):
            object.__setattr__(self, key, _text(getattr(self, key), key))
        if self.role not in ("report", "log", "field_data", "package_report"):
            raise ValueError("unsupported artifact role")
        _digest(self.sha256, "artifact sha256")

    def as_dict(self):
        return {key: getattr(self, key) for key in
                ("name", "role", "location", "media_type", "sha256")}


@dataclass(frozen=True)
class MultiphysicsRequest:
    """Immutable analysis request bound to exact geometry, PDK and optional stackup."""

    analysis_id: str
    analysis_kind: str
    design_id: str
    design_revision: str
    geometry_digest: str
    pdk_manifest_digest: str
    inputs: dict
    provenance: dict
    package_profile: dict = field(default_factory=dict)
    schema_version: str = MULTIPHYSICS_SCHEMA_VERSION

    def __post_init__(self):
        for key in ("analysis_id", "design_id", "design_revision"):
            object.__setattr__(self, key, _text(getattr(self, key), key))
        if self.schema_version != MULTIPHYSICS_SCHEMA_VERSION:
            raise ValueError("unsupported multiphysics schema version")
        if self.analysis_kind not in _ANALYSES:
            raise ValueError("unsupported analysis_kind")
        _digest(self.geometry_digest, "geometry_digest")
        _digest(self.pdk_manifest_digest, "pdk_manifest_digest")
        inputs = _mapping(self.inputs, "inputs")
        provenance = _mapping(self.provenance, "provenance")
        profile = _mapping(self.package_profile, "package_profile")
        if not provenance:
            raise ValueError("provenance must not be empty")
        if self.analysis_kind == "packaging" and not profile:
            raise ValueError("packaging analysis requires an explicit package_profile")
        if self.analysis_kind != "packaging" and profile:
            raise ValueError("package_profile is only valid for packaging analysis")
        object.__setattr__(self, "inputs", inputs)
        object.__setattr__(self, "provenance", provenance)
        object.__setattr__(self, "package_profile", profile)

    def as_dict(self):
        return {
            "schema_version": self.schema_version,
            "analysis_id": self.analysis_id,
            "analysis_kind": self.analysis_kind,
            "design_id": self.design_id,
            "design_revision": self.design_revision,
            "geometry_digest": self.geometry_digest,
            "pdk_manifest_digest": self.pdk_manifest_digest,
            "inputs": self.inputs,
            "provenance": self.provenance,
            "package_profile": self.package_profile,
        }

    def digest(self):
        return _hash(self.as_dict())


@dataclass(frozen=True)
class MultiphysicsCapabilities:
    """Declared support and required input names for one selected tool adapter."""

    adapter_id: str
    adapter_version: str
    tool_name: str
    tool_version: str
    analysis_kinds: tuple
    required_inputs: dict = field(default_factory=dict)
    schema_version: str = MULTIPHYSICS_SCHEMA_VERSION
    metadata: dict = field(default_factory=dict)

    def __post_init__(self):
        for key in ("adapter_id", "adapter_version", "tool_name", "tool_version"):
            object.__setattr__(self, key, _text(getattr(self, key), key))
        if self.schema_version != MULTIPHYSICS_SCHEMA_VERSION:
            raise ValueError("unsupported capability schema version")
        kinds = tuple(self.analysis_kinds)
        if not kinds or len(set(kinds)) != len(kinds) or any(k not in _ANALYSES for k in kinds):
            raise ValueError("analysis_kinds must be unique supported analysis names")
        required = _mapping(self.required_inputs, "required_inputs")
        if any(k not in kinds for k in required):
            raise ValueError("required_inputs contains an unsupported analysis kind")
        for kind, names in required.items():
            if not isinstance(names, list) or any(not isinstance(n, str) or not n.strip() for n in names):
                raise ValueError("required input names must be non-empty strings")
            if len(set(names)) != len(names):
                raise ValueError("required input names must be unique")
        object.__setattr__(self, "analysis_kinds", kinds)
        object.__setattr__(self, "required_inputs", required)
        object.__setattr__(self, "metadata", _mapping(self.metadata, "metadata"))

    def as_dict(self):
        return {
            "schema_version": self.schema_version, "adapter_id": self.adapter_id,
            "adapter_version": self.adapter_version, "tool_name": self.tool_name,
            "tool_version": self.tool_version, "analysis_kinds": sorted(self.analysis_kinds),
            "required_inputs": self.required_inputs, "metadata": self.metadata,
        }


@runtime_checkable
class MultiphysicsAdapter(Protocol):
    @property
    def capabilities(self):
        ...

    def run(self, request):
        ...


@dataclass(frozen=True)
class MultiphysicsResult:
    """Tool assertion with report/log references and exact request identity."""

    analysis_kind: str
    adapter_id: str
    adapter_version: str
    tool_name: str
    tool_version: str
    request_digest: str
    status: str
    artifacts: tuple
    summary: str
    metadata: dict = field(default_factory=dict)
    schema_version: str = MULTIPHYSICS_SCHEMA_VERSION

    def __post_init__(self):
        for key in ("adapter_id", "adapter_version", "tool_name", "tool_version", "summary"):
            object.__setattr__(self, key, _text(getattr(self, key), key))
        if self.schema_version != MULTIPHYSICS_SCHEMA_VERSION:
            raise ValueError("unsupported result schema version")
        if self.analysis_kind not in _ANALYSES or self.status not in _STATUSES:
            raise ValueError("unsupported analysis kind or result status")
        _digest(self.request_digest, "request_digest")
        artifacts = tuple(self.artifacts)
        if any(not isinstance(a, MultiphysicsArtifact) for a in artifacts):
            raise TypeError("artifacts must contain MultiphysicsArtifact values")
        if self.status == "completed" and not any(a.role in ("report", "package_report") for a in artifacts):
            raise ValueError("completed analyses require a report artifact")
        if not any(a.role == "log" for a in artifacts):
            raise ValueError("results require a reproducibility log artifact")
        object.__setattr__(self, "artifacts", artifacts)
        object.__setattr__(self, "metadata", _mapping(self.metadata, "metadata"))

    def as_dict(self):
        return {
            "schema_version": self.schema_version, "analysis_kind": self.analysis_kind,
            "adapter_id": self.adapter_id, "adapter_version": self.adapter_version,
            "tool_name": self.tool_name, "tool_version": self.tool_version,
            "request_digest": self.request_digest, "status": self.status,
            "artifacts": [a.as_dict() for a in self.artifacts],
            "summary": self.summary, "metadata": self.metadata,
        }

    def digest(self):
        return _hash(self.as_dict())


@dataclass(frozen=True)
class MultiphysicsReport:
    accepted: bool
    passed: bool
    analysis_id: str
    analysis_kind: str
    request_digest: str
    result_digest: str
    status: str
    adapter_id: str
    tool_name: str
    tool_version: str
    artifacts: tuple
    errors: tuple
    warnings: tuple

    def as_dict(self):
        return {
            "schema_version": MULTIPHYSICS_SCHEMA_VERSION, "accepted": self.accepted,
            "passed": self.passed, "analysis_id": self.analysis_id,
            "analysis_kind": self.analysis_kind, "request_digest": self.request_digest,
            "result_digest": self.result_digest, "status": self.status,
            "adapter_id": self.adapter_id, "tool_name": self.tool_name,
            "tool_version": self.tool_version,
            "artifacts": [a.as_dict() for a in self.artifacts],
            "errors": list(self.errors), "warnings": list(self.warnings),
            "scope": "provider_reported_analysis_not_independent_physical_or_package_qualification",
        }


class MultiphysicsRunner:
    """Invoke one caller-selected adapter; reject unsupported or mismatched results."""

    def run(self, request, adapter):
        if not isinstance(request, MultiphysicsRequest):
            raise TypeError("request must be a MultiphysicsRequest")
        errors = []
        caps = getattr(adapter, "capabilities", None)
        if not isinstance(caps, MultiphysicsCapabilities):
            errors.append("invalid_adapter_capabilities")
            return self._report(request, None, errors)
        if request.analysis_kind not in caps.analysis_kinds:
            errors.append("unsupported_analysis_kind")
            return self._report(request, caps, errors)
        missing = set(caps.required_inputs.get(request.analysis_kind, ())) - set(request.inputs)
        if missing:
            errors.append("missing_required_inputs:" + ",".join(sorted(missing)))
            return self._report(request, caps, errors)
        try:
            result = adapter.run(request)
        except Exception as exc:
            errors.append("adapter_exception:" + type(exc).__name__)
            return self._report(request, caps, errors)
        if not isinstance(result, MultiphysicsResult):
            errors.append("invalid_result_type")
            return self._report(request, caps, errors)
        if result.analysis_kind != request.analysis_kind:
            errors.append("analysis_kind_mismatch")
        if result.request_digest != request.digest():
            errors.append("request_digest_mismatch")
        if (result.adapter_id, result.adapter_version, result.tool_name, result.tool_version) != (
                caps.adapter_id, caps.adapter_version, caps.tool_name, caps.tool_version):
            errors.append("adapter_identity_mismatch")
        if result.status != "completed":
            errors.append("analysis_not_completed")
        return self._report(request, caps, errors, result)

    @staticmethod
    def _report(request, caps, errors, result=None):
        artifacts = result.artifacts if result else ()
        passed = not errors and result is not None and result.status == "completed"
        return MultiphysicsReport(
            accepted=not errors and result is not None, passed=passed,
            analysis_id=request.analysis_id, analysis_kind=request.analysis_kind,
            request_digest=request.digest(), result_digest=result.digest() if result else "",
            status=result.status if result else "unknown",
            adapter_id=result.adapter_id if result else (caps.adapter_id if caps else ""),
            tool_name=result.tool_name if result else (caps.tool_name if caps else ""),
            tool_version=result.tool_version if result else (caps.tool_version if caps else ""),
            artifacts=artifacts, errors=tuple(errors),
            warnings=("Provider-reported output is not independently validated; no physical solver or package qualification is included.",),
        )
