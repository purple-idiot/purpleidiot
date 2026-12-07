"""Provider-neutral DRC/LVS execution contracts and reproducible evidence.

This module defines an explicit adapter boundary. It does not implement a DRC
or LVS engine, load vendor tools, or imply that a provider result is foundry
sign-off. Only caller-selected adapters are executed.
"""
import hashlib
import json
import re
from dataclasses import dataclass, field
from typing import Protocol, runtime_checkable

from .design_rules import DesignRuleDeck, validate_design_rule_deck
from .pdk import PDKManifest, validate_pdk_manifest


EDA_ADAPTER_SCHEMA_VERSION = "1.0"
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_OPERATIONS = frozenset(("drc", "lvs"))
_STATUSES = frozenset(("passed", "violations", "failed", "cancelled", "unknown"))


def _text(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("{} must be a non-empty string".format(label))
    return value.strip()


def _digest(value, label):
    if not isinstance(value, str) or not _SHA256.fullmatch(value):
        raise ValueError("{} must be a lowercase SHA-256 digest".format(label))
    return value


def _json_mapping(value, label):
    if not isinstance(value, dict):
        raise TypeError("{} must be a dictionary".format(label))
    try:
        return json.loads(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     allow_nan=False))
    except (TypeError, ValueError) as exc:
        raise ValueError("{} must contain finite JSON-compatible data".format(label)) from exc


def _canonical_digest(value):
    rendered = json.dumps(value, sort_keys=True, separators=(",", ":"),
                           ensure_ascii=True, allow_nan=False)
    return hashlib.sha256(rendered.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class EDAArtifact:
    """Immutable reference to a provider-produced report or log artifact."""

    name: str
    role: str
    location: str
    media_type: str
    sha256: str

    def __post_init__(self):
        for name in ("name", "role", "location", "media_type"):
            object.__setattr__(self, name, _text(getattr(self, name), name))
        if self.role not in ("report", "log"):
            raise ValueError("artifact role must be report or log")
        _digest(self.sha256, "artifact sha256")

    def as_dict(self):
        return {
            "name": self.name, "role": self.role, "location": self.location,
            "media_type": self.media_type, "sha256": self.sha256,
        }


@dataclass(frozen=True)
class EDARunRequest:
    """Fully identified DRC/LVS request with immutable input digests."""

    run_id: str
    operation: str
    design_id: str
    design_revision: str
    pdk_manifest: PDKManifest
    layout_digest: str
    netlist_digest: str = ""
    rule_deck: object = None
    options: dict = field(default_factory=dict)
    schema_version: str = EDA_ADAPTER_SCHEMA_VERSION

    def __post_init__(self):
        for name in ("run_id", "design_id", "design_revision"):
            object.__setattr__(self, name, _text(getattr(self, name), name))
        if self.schema_version != EDA_ADAPTER_SCHEMA_VERSION:
            raise ValueError("unsupported EDA request schema version")
        if self.operation not in _OPERATIONS:
            raise ValueError("operation must be drc or lvs")
        if not isinstance(self.pdk_manifest, PDKManifest):
            raise TypeError("pdk_manifest must be a PDKManifest")
        pdk_report = validate_pdk_manifest(self.pdk_manifest)
        if not pdk_report.passed:
            raise ValueError("PDK manifest is invalid")
        _digest(self.layout_digest, "layout_digest")
        if self.operation == "lvs":
            _digest(self.netlist_digest, "netlist_digest")
        elif self.netlist_digest:
            _digest(self.netlist_digest, "netlist_digest")
        if self.operation == "drc":
            if not isinstance(self.rule_deck, DesignRuleDeck):
                raise TypeError("DRC requests require a DesignRuleDeck")
            report = validate_design_rule_deck(self.rule_deck, self.pdk_manifest)
            if not report.passed:
                raise ValueError("DRC rule deck does not validate against the supplied PDK")
        elif self.rule_deck is not None:
            if not isinstance(self.rule_deck, DesignRuleDeck):
                raise TypeError("rule_deck must be a DesignRuleDeck or None")
            report = validate_design_rule_deck(self.rule_deck, self.pdk_manifest)
            if not report.passed:
                raise ValueError("rule deck does not validate against the supplied PDK")
        object.__setattr__(self, "options", _json_mapping(self.options, "options"))

    def as_dict(self):
        return {
            "schema_version": self.schema_version,
            "run_id": self.run_id,
            "operation": self.operation,
            "design_id": self.design_id,
            "design_revision": self.design_revision,
            "pdk_id": self.pdk_manifest.pdk_id,
            "pdk_revision": self.pdk_manifest.revision,
            "pdk_manifest_digest": self.pdk_manifest.digest(),
            "layout_digest": self.layout_digest,
            "netlist_digest": self.netlist_digest,
            "rule_deck_digest": self.rule_deck.digest() if self.rule_deck else "",
            "options": self.options,
        }

    def digest(self):
        return _canonical_digest(self.as_dict())


@dataclass(frozen=True)
class EDAAdapterCapabilities:
    """Declared adapter and underlying tool identity/capabilities."""

    adapter_id: str
    adapter_version: str
    tool_name: str
    tool_version: str
    operations: tuple
    schema_version: str = EDA_ADAPTER_SCHEMA_VERSION
    metadata: dict = field(default_factory=dict)

    def __post_init__(self):
        for name in ("adapter_id", "adapter_version", "tool_name", "tool_version"):
            object.__setattr__(self, name, _text(getattr(self, name), name))
        if self.schema_version != EDA_ADAPTER_SCHEMA_VERSION:
            raise ValueError("unsupported adapter capability schema version")
        operations = tuple(self.operations)
        if not operations or any(item not in _OPERATIONS for item in operations):
            raise ValueError("operations must contain drc and/or lvs")
        if len(set(operations)) != len(operations):
            raise ValueError("adapter operations must be unique")
        object.__setattr__(self, "operations", operations)
        object.__setattr__(self, "metadata", _json_mapping(self.metadata, "adapter metadata"))

    def as_dict(self):
        return {
            "schema_version": self.schema_version,
            "adapter_id": self.adapter_id,
            "adapter_version": self.adapter_version,
            "tool_name": self.tool_name,
            "tool_version": self.tool_version,
            "operations": sorted(self.operations),
            "metadata": self.metadata,
        }


@runtime_checkable
class EDAAdapter(Protocol):
    """Adapter implemented by a user-selected external EDA provider."""

    @property
    def capabilities(self):
        ...

    def run(self, request):
        ...


@dataclass(frozen=True)
class EDARunResult:
    """Provider assertion plus content-addressed report/log references."""

    operation: str
    adapter_id: str
    adapter_version: str
    tool_name: str
    tool_version: str
    request_digest: str
    status: str
    violation_count: int
    report_artifacts: tuple
    log_artifacts: tuple
    summary: str = ""
    metadata: dict = field(default_factory=dict)
    schema_version: str = EDA_ADAPTER_SCHEMA_VERSION

    def __post_init__(self):
        for name in ("adapter_id", "adapter_version", "tool_name", "tool_version"):
            object.__setattr__(self, name, _text(getattr(self, name), name))
        if self.schema_version != EDA_ADAPTER_SCHEMA_VERSION:
            raise ValueError("unsupported EDA result schema version")
        if self.operation not in _OPERATIONS:
            raise ValueError("result operation must be drc or lvs")
        if self.status not in _STATUSES:
            raise ValueError("unsupported EDA result status")
        _digest(self.request_digest, "request_digest")
        if (isinstance(self.violation_count, bool) or
                not isinstance(self.violation_count, int) or self.violation_count < 0):
            raise ValueError("violation_count must be a non-negative integer")
        reports = tuple(self.report_artifacts)
        logs = tuple(self.log_artifacts)
        if any(not isinstance(item, EDAArtifact) or item.role != "report" for item in reports):
            raise TypeError("report_artifacts must contain report EDAArtifact values")
        if any(not isinstance(item, EDAArtifact) or item.role != "log" for item in logs):
            raise TypeError("log_artifacts must contain log EDAArtifact values")
        if self.status in ("passed", "violations") and not reports:
            raise ValueError("completed DRC/LVS results require at least one report artifact")
        if not logs:
            raise ValueError("provider results require at least one reproducibility log artifact")
        if self.status == "passed" and self.violation_count != 0:
            raise ValueError("passed result cannot report violations")
        if self.status == "violations" and self.violation_count < 1:
            raise ValueError("violations result must report a positive violation count")
        object.__setattr__(self, "report_artifacts", reports)
        object.__setattr__(self, "log_artifacts", logs)
        object.__setattr__(self, "summary", _text(self.summary, "summary"))
        object.__setattr__(self, "metadata", _json_mapping(self.metadata, "result metadata"))

    def as_dict(self):
        return {
            "schema_version": self.schema_version,
            "operation": self.operation,
            "adapter_id": self.adapter_id,
            "adapter_version": self.adapter_version,
            "tool_name": self.tool_name,
            "tool_version": self.tool_version,
            "request_digest": self.request_digest,
            "status": self.status,
            "violation_count": self.violation_count,
            "report_artifacts": [item.as_dict() for item in self.report_artifacts],
            "log_artifacts": [item.as_dict() for item in self.log_artifacts],
            "summary": self.summary,
            "metadata": self.metadata,
        }

    def digest(self):
        return _canonical_digest(self.as_dict())


@dataclass(frozen=True)
class EDARunIssue:
    code: str
    message: str

    def as_dict(self):
        return {"code": self.code, "message": self.message}


@dataclass(frozen=True)
class EDARunReport:
    accepted: bool
    passed: bool
    run_id: str
    operation: str
    request_digest: str
    status: str
    adapter_id: str
    adapter_version: str
    tool_name: str
    tool_version: str
    result_digest: str
    violation_count: int
    report_artifacts: tuple
    log_artifacts: tuple
    errors: tuple
    warnings: tuple

    def as_dict(self):
        return {
            "schema_version": EDA_ADAPTER_SCHEMA_VERSION,
            "accepted": self.accepted,
            "passed": self.passed,
            "run_id": self.run_id,
            "operation": self.operation,
            "request_digest": self.request_digest,
            "status": self.status,
            "adapter_id": self.adapter_id,
            "adapter_version": self.adapter_version,
            "tool_name": self.tool_name,
            "tool_version": self.tool_version,
            "result_digest": self.result_digest,
            "violation_count": self.violation_count,
            "report_artifacts": [item.as_dict() for item in self.report_artifacts],
            "log_artifacts": [item.as_dict() for item in self.log_artifacts],
            "errors": [item.as_dict() for item in self.errors],
            "warnings": list(self.warnings),
            "scope": "provider_reported_software_execution_contract_not_independent_foundry_signoff",
        }


class EDARunner:
    """Run exactly one explicitly supplied adapter and validate its result."""

    def run(self, request, adapter):
        if not isinstance(request, EDARunRequest):
            raise TypeError("request must be an EDARunRequest")
        errors = []
        empty = ()
        caps = getattr(adapter, "capabilities", None)
        if not isinstance(caps, EDAAdapterCapabilities):
            errors.append(EDARunIssue(
                "invalid_adapter_capabilities",
                "selected adapter must expose EDAAdapterCapabilities",
            ))
            return self._report(request, False, None, errors)
        if request.operation not in caps.operations:
            errors.append(EDARunIssue(
                "unsupported_operation",
                "selected adapter does not declare support for {}".format(request.operation),
            ))
            return self._report(request, False, None, errors)
        run_method = getattr(adapter, "run", None)
        if not callable(run_method):
            errors.append(EDARunIssue("missing_run_method", "selected adapter has no callable run(request)"))
            return self._report(request, False, None, errors)
        try:
            result = run_method(request)
        except Exception as exc:
            errors.append(EDARunIssue(
                "adapter_execution_failed",
                "selected adapter raised {}: {}".format(type(exc).__name__, str(exc)[:300]),
            ))
            return self._report(request, False, None, errors)
        if not isinstance(result, EDARunResult):
            errors.append(EDARunIssue(
                "invalid_adapter_result", "adapter must return an EDARunResult",
            ))
            return self._report(request, False, None, errors)
        expected = {
            "operation": request.operation,
            "adapter_id": caps.adapter_id,
            "adapter_version": caps.adapter_version,
            "tool_name": caps.tool_name,
            "tool_version": caps.tool_version,
            "request_digest": request.digest(),
        }
        for field_name, expected_value in expected.items():
            if getattr(result, field_name) != expected_value:
                errors.append(EDARunIssue(
                    "result_identity_mismatch",
                    "{} does not match the selected adapter/request".format(field_name),
                ))
        if errors:
            return self._report(request, False, result, errors)
        warnings = (
            "Provider identity, tool version, status and artifact digests are adapter-reported; "
            "artifact bytes and tool execution are not independently authenticated.",
            "A provider-reported pass is not independent foundry sign-off or manufacturing qualification.",
        )
        return self._report(request, True, result, errors, warnings)

    @staticmethod
    def _report(request, accepted, result, errors, warnings=()):
        status = result.status if result is not None else "failed"
        passed = bool(accepted and result is not None and result.status == "passed")
        return EDARunReport(
            accepted, passed, request.run_id, request.operation, request.digest(),
            status, result.adapter_id if result else "",
            result.adapter_version if result else "",
            result.tool_name if result else "", result.tool_version if result else "",
            result.digest() if result else "", result.violation_count if result else 0,
            result.report_artifacts if result else (),
            result.log_artifacts if result else (), tuple(errors), tuple(warnings),
        )
