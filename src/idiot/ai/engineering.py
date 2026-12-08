"""Typed, approval-gated AI-to-UEIF engineering action boundary.

Models may propose EDARequest values, but trusted hosts register operation policies,
resolve adapters and decide which operations require human approval. Execution always
flows through EDAService; this module never launches tools or interprets filesystem paths.
"""
import hashlib
import json
import re
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from typing import Tuple
from urllib.parse import urlsplit

from .schema_validation import BuiltinJSONSchemaValidator
from ..eda.contracts import EDARequest
from ..eda.jobs import EDAService
from ..eda.registry import AdapterRegistry


_STATES = frozenset((
    "pending_approval", "approved", "rejected", "executing",
    "submitted", "execution_failed",
))
_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")


def _text(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("{} must be a non-empty string".format(label))
    return value.strip()


def _json_object(value, label):
    if not isinstance(value, dict):
        raise TypeError("{} must be a JSON object".format(label))
    try:
        return json.loads(json.dumps(
            value, sort_keys=True, separators=(",", ":"), allow_nan=False
        ))
    except (TypeError, ValueError) as exc:
        raise ValueError("{} must contain finite JSON-compatible data".format(label)) from exc


def _digest(value):
    rendered = json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False
    )
    return hashlib.sha256(rendered.encode("utf-8")).hexdigest()


def _now():
    return datetime.now(timezone.utc).isoformat()


@dataclass(frozen=True)
class EngineeringOperationPolicy:
    """Trusted host policy for one adapter operation; never model-authored."""

    adapter_id: str
    operation: str
    options_schema: dict
    allowed_domains: Tuple[str, ...] = ()
    accepted_input_media_types: Tuple[str, ...] = ()
    allowed_location_schemes: Tuple[str, ...] = ("workspace", "artifact")
    max_input_artifacts: int = 16
    approval_required: bool = True

    def __post_init__(self):
        for name in ("adapter_id", "operation"):
            object.__setattr__(self, name, _text(getattr(self, name), name))
        schema = _json_object(self.options_schema, "options_schema")
        if schema.get("type") != "object":
            raise ValueError("options_schema must declare type 'object'")
        if schema.get("additionalProperties") is not False:
            raise ValueError("options_schema must reject additional properties")
        BuiltinJSONSchemaValidator().validate_schema(schema)
        object.__setattr__(self, "options_schema", schema)
        for name in (
            "allowed_domains", "accepted_input_media_types", "allowed_location_schemes"
        ):
            values = tuple(_text(item, name) for item in getattr(self, name))
            if len(values) != len(set(values)):
                raise ValueError("{} must not contain duplicates".format(name))
            object.__setattr__(self, name, values)
        if not self.allowed_domains:
            raise ValueError("allowed_domains must explicitly list permitted design domains")
        if not self.allowed_location_schemes:
            raise ValueError("allowed_location_schemes must not be empty")
        if isinstance(self.max_input_artifacts, bool) or not isinstance(
            self.max_input_artifacts, int
        ) or self.max_input_artifacts < 0:
            raise ValueError("max_input_artifacts must be a non-negative integer")
        if not isinstance(self.approval_required, bool):
            raise TypeError("approval_required must be a boolean")

    def as_dict(self):
        return {
            "adapter_id": self.adapter_id,
            "operation": self.operation,
            "options_schema": self.options_schema,
            "allowed_domains": list(self.allowed_domains),
            "accepted_input_media_types": list(self.accepted_input_media_types),
            "allowed_location_schemes": list(self.allowed_location_schemes),
            "max_input_artifacts": self.max_input_artifacts,
            "approval_required": self.approval_required,
        }

    def digest(self):
        return _digest(self.as_dict())


@dataclass(frozen=True)
class EngineeringActionProposal:
    """Immutable proposal lifecycle record bound to one exact request digest."""

    proposal_id: str
    adapter_id: str
    request: EDARequest
    request_digest: str
    policy_digest: str
    state: str
    created_at: str
    approved_by: str = ""
    job_id: str = ""
    error_message: str = ""

    def __post_init__(self):
        for name in ("proposal_id", "adapter_id", "created_at"):
            object.__setattr__(self, name, _text(getattr(self, name), name))
        if not _ID.fullmatch(self.proposal_id):
            raise ValueError("proposal_id contains unsupported characters")
        if not isinstance(self.request, EDARequest):
            raise TypeError("request must be an EDARequest")
        if self.request.digest() != self.request_digest:
            raise ValueError("request_digest does not match request")
        for name in ("request_digest", "policy_digest"):
            value = getattr(self, name)
            if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value):
                raise ValueError("{} must be a lowercase SHA-256 digest".format(name))
        if self.state not in _STATES:
            raise ValueError("unsupported proposal state")
        for name in ("approved_by", "job_id", "error_message"):
            value = getattr(self, name)
            if value != "":
                object.__setattr__(self, name, _text(value, name))
        if len(self.error_message) > 512:
            raise ValueError("error_message exceeds 512 characters")

    def as_dict(self):
        return {
            "proposal_id": self.proposal_id,
            "adapter_id": self.adapter_id,
            "request_digest": self.request_digest,
            "policy_digest": self.policy_digest,
            "state": self.state,
            "created_at": self.created_at,
            "approved_by": self.approved_by,
            "job_id": self.job_id,
            "error_message": self.error_message,
        }


class EngineeringActionRegistry:
    """Validate proposals, enforce approvals and dispatch only through EDAService.

    Policies and adapter instances are supplied by trusted host code. The in-memory
    proposal store is suitable for tests and single-process hosts; production hosts
    should provide durable approval/audit persistence before enabling execution.
    """

    def __init__(self, adapter_registry, clock=None, schema_validator=None, approval_authorizer=None):
        if not isinstance(adapter_registry, AdapterRegistry):
            raise TypeError("adapter_registry must be an AdapterRegistry")
        self.adapter_registry = adapter_registry
        self.clock = clock or _now
        self.validator = schema_validator or BuiltinJSONSchemaValidator()
        if approval_authorizer is not None and not callable(approval_authorizer):
            raise TypeError("approval_authorizer must be callable when supplied")
        self.approval_authorizer = approval_authorizer
        if not callable(getattr(self.validator, "validate_schema", None)) or not callable(
            getattr(self.validator, "validate", None)
        ):
            raise TypeError("schema_validator must implement validate_schema and validate")
        self._policies = {}
        self._proposals = {}

    def register_policy(self, policy):
        if not isinstance(policy, EngineeringOperationPolicy):
            raise TypeError("policy must be an EngineeringOperationPolicy")
        adapter = self.adapter_registry.get(policy.adapter_id)
        if policy.operation not in adapter.capabilities.operations:
            raise ValueError("adapter does not declare the policy operation")
        key = (policy.adapter_id, policy.operation)
        if key in self._policies:
            raise ValueError("engineering operation policy is already registered")
        self.validator.validate_schema(policy.options_schema)
        self._policies[key] = policy
        return policy

    def list_policies(self):
        return tuple(self._policies[key] for key in sorted(self._policies))

    def as_ai_tool(self, request_schema, request_decoder, name="ueif.propose_engineering_action"):
        """Build a guarded AI Tool that can propose, but never approve or execute, actions.

        request_decoder is trusted host code that converts the JSON request envelope
        into an EDARequest. The gateway applies its own policy checks after decoding.
        """
        if not callable(request_decoder):
            raise TypeError("request_decoder must be a trusted callable")
        name = _text(name, "tool name")
        self.validator.validate_schema(request_schema)
        if request_schema.get("type") != "object" or request_schema.get("additionalProperties") is not False:
            raise ValueError("request_schema must be a closed JSON object schema")
        parameters = {
            "type": "object",
            "properties": {
                "adapter_id": {"type": "string", "minLength": 1},
                "proposal_id": {"type": "string", "minLength": 1},
                "request": request_schema,
            },
            "required": ["adapter_id", "proposal_id", "request"],
            "additionalProperties": False,
        }

        def handler(adapter_id, proposal_id, request):
            typed_request = request_decoder(request)
            proposal = self.propose(typed_request, adapter_id, proposal_id)
            return proposal.as_dict()

        from .agents import Tool
        return Tool(
            name=name,
            description="Propose a typed engineering action through the trusted UEIF policy gate. This tool cannot approve or execute actions.",
            handler=handler,
            required_arguments=("adapter_id", "proposal_id", "request"),
            allowed_arguments=("adapter_id", "proposal_id", "request"),
            parameters=parameters,
        )
    def propose(self, request, adapter_id, proposal_id):
        """Validate and store a model/user proposal without causing provider side effects."""
        if not isinstance(request, EDARequest):
            raise TypeError("request must be an EDARequest")
        adapter_id = _text(adapter_id, "adapter_id")
        proposal_id = _text(proposal_id, "proposal_id")
        if not _ID.fullmatch(proposal_id):
            raise ValueError("proposal_id contains unsupported characters")
        if proposal_id in self._proposals:
            raise ValueError("proposal_id is already registered")
        policy = self._policies.get((adapter_id, request.operation))
        if policy is None:
            raise ValueError("no trusted policy is registered for this adapter operation")
        if policy.allowed_domains and request.design_ref.domain not in policy.allowed_domains:
            raise ValueError("design domain is not allowed by the operation policy")
        if len(request.input_artifacts) > policy.max_input_artifacts:
            raise ValueError("request exceeds the operation input artifact limit")
        if request.input_artifacts and not policy.accepted_input_media_types:
            raise ValueError("operation policy must explicitly allow input media types")
        for artifact in request.input_artifacts:
            if artifact.media_type not in policy.accepted_input_media_types:
                raise ValueError("input artifact media type is not allowed")
            scheme = urlsplit(artifact.location).scheme.lower()
            if scheme not in policy.allowed_location_schemes:
                raise ValueError("input artifact location scheme is not allowed")
        self.validator.validate(request.options, policy.options_schema)
        state = "pending_approval" if policy.approval_required else "approved"
        proposal = EngineeringActionProposal(
            proposal_id=proposal_id,
            adapter_id=adapter_id,
            request=request,
            request_digest=request.digest(),
            policy_digest=policy.digest(),
            state=state,
            created_at=_text(self.clock(), "clock timestamp"),
        )
        self._proposals[proposal_id] = proposal
        return proposal

    def get(self, proposal_id):
        return self._proposals[_text(proposal_id, "proposal_id")]

    def _authorize_reviewer(self, proposal, actor):
        actor = _text(actor, "reviewer identity")
        if self.approval_authorizer is None or not self.approval_authorizer(proposal, actor):
            raise PermissionError("reviewer is not authorized by the trusted host")
        return actor

    def approve(self, proposal_id, approved_by):
        proposal = self.get(proposal_id)
        if proposal.state != "pending_approval":
            raise ValueError("only pending proposals can be approved")
        approved_by = self._authorize_reviewer(proposal, approved_by)
        updated = replace(proposal, state="approved", approved_by=approved_by)
        self._proposals[proposal_id] = updated
        return updated

    def reject(self, proposal_id, rejected_by):
        proposal = self.get(proposal_id)
        if proposal.state != "pending_approval":
            raise ValueError("only pending proposals can be rejected")
        self._authorize_reviewer(proposal, rejected_by)
        updated = replace(proposal, state="rejected")
        self._proposals[proposal_id] = updated
        return updated

    def execute(self, proposal_id, job_id, eda_service):
        """Submit an approved proposal through the existing UEIF job service only."""
        proposal = self.get(proposal_id)
        if not isinstance(eda_service, EDAService):
            raise TypeError("eda_service must be an EDAService")
        if eda_service.registry is not self.adapter_registry:
            raise ValueError("EDAService must use this registry's exact adapter registry")
        if proposal.request.digest() != proposal.request_digest:
            raise ValueError("proposal request changed after validation")
        if proposal.state == "submitted":
            return eda_service.get_job(proposal.job_id)
        if proposal.state != "approved":
            raise ValueError("proposal must be approved before execution")
        policy = self._policies.get((proposal.adapter_id, proposal.request.operation))
        if policy is None or policy.digest() != proposal.policy_digest:
            raise ValueError("trusted operation policy changed after proposal")
        job_id = _text(job_id, "job_id")
        executing = replace(proposal, state="executing")
        self._proposals[proposal_id] = executing
        try:
            job = eda_service.submit(proposal.request, proposal.adapter_id, job_id)
        except Exception as exc:
            # Do not persist provider/host exception text; it may contain secrets or paths.
            message = "UEIF dispatch failed; inspect trusted host diagnostics."
            failed = replace(
                executing, state="execution_failed", error_message=message
            )
            self._proposals[proposal_id] = failed
            raise
        submitted = replace(executing, state="submitted", job_id=job.job_id)
        self._proposals[proposal_id] = submitted
        return job


__all__ = [
    "EngineeringOperationPolicy",
    "EngineeringActionProposal",
    "EngineeringActionRegistry",
]
