"""Host-trusted optional remote-runner deployment and authorization contracts.

This module performs policy checks only. It does not authenticate tokens,
open network connections, resolve DNS, dispatch jobs, or accept endpoint
configuration from EDA requests or model-generated content. The host must
verify the remote identity with its authentication provider before constructing
HostAuthenticatedRemoteRunnerIdentity.
"""
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import re
from urllib.parse import urlsplit


REMOTE_RUNNER_SCHEMA_VERSION = "1.0"
_IDENTIFIER = re.compile(r"^[a-z0-9][a-z0-9._-]{0,127}$")
_HOSTNAME = re.compile(r"^[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?$")


def _text(value, field):
    if not isinstance(value, str) or not value or value.strip() != value:
        raise ValueError("{} must be a non-empty trimmed string".format(field))
    if any(ord(char) < 32 or ord(char) == 127 for char in value):
        raise ValueError("{} contains a control character".format(field))
    return value


def _identifier(value, field):
    value = _text(value, field)
    if not _IDENTIFIER.fullmatch(value):
        raise ValueError("{} must be a stable lowercase identifier".format(field))
    return value


def _unique_text(values, field, identifiers=False):
    if isinstance(values, str) or not isinstance(values, (tuple, list)) or not values:
        raise ValueError("{} must be a non-empty sequence".format(field))
    result = tuple(
        _identifier(item, field) if identifiers else _text(item, field)
        for item in values
    )
    if len(result) != len(set(result)):
        raise ValueError("{} must not contain duplicates".format(field))
    return result


def _utc_timestamp(value, field):
    value = _text(value, field)
    try:
        parsed = datetime.fromisoformat(value[:-1] + "+00:00" if value.endswith("Z") else value)
    except ValueError as exc:
        raise ValueError("{} must be an ISO-8601 UTC timestamp".format(field)) from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None or parsed.utcoffset().total_seconds() != 0:
        raise ValueError("{} must include a UTC timezone".format(field))
    return parsed.astimezone(timezone.utc)


def _endpoint_origin(value):
    value = _text(value, "endpoint_origin")
    try:
        parsed = urlsplit(value)
        port = parsed.port
    except ValueError as exc:
        raise ValueError("endpoint_origin must be a valid HTTPS origin") from exc
    host = parsed.hostname
    labels = host.split(".") if host else []
    valid_labels = bool(labels) and all(
        re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
        for label in labels
    )
    if (
        parsed.scheme != "https"
        or not host
        or parsed.username is not None
        or parsed.password is not None
        or parsed.path not in ("",)
        or parsed.query
        or parsed.fragment
        or not _HOSTNAME.fullmatch(host)
        or not valid_labels
        or "?" in value
        or "#" in value
        or host != host.lower()
        or host.endswith(".")
        or (port is not None and (port < 1 or port > 65535 or port == 443))
    ):
        raise ValueError(
            "endpoint_origin must be a canonical HTTPS origin without credentials, path, query or fragment"
        )
    expected_netloc = host if port is None else "{}:{}".format(host, port)
    if parsed.netloc != expected_netloc:
        raise ValueError("endpoint_origin must use a canonical host and port")
    return value


@dataclass(frozen=True)
class RemoteRunnerDeployment:
    """Host-configured remote deployment; disabled unless explicitly enabled."""

    deployment_id: str
    endpoint_origin: str
    allowed_runner_ids: tuple
    enabled: bool = False

    def __post_init__(self):
        object.__setattr__(self, "deployment_id", _identifier(self.deployment_id, "deployment_id"))
        object.__setattr__(self, "endpoint_origin", _endpoint_origin(self.endpoint_origin))
        object.__setattr__(
            self, "allowed_runner_ids",
            _unique_text(self.allowed_runner_ids, "allowed_runner_ids", identifiers=True),
        )
        if not isinstance(self.enabled, bool):
            raise TypeError("enabled must be a boolean")

    def as_dict(self):
        return {
            "deployment_id": self.deployment_id,
            "endpoint_origin": self.endpoint_origin,
            "allowed_runner_ids": list(self.allowed_runner_ids),
            "enabled": self.enabled,
        }


@dataclass(frozen=True)
class RemoteRunnerTrustPolicy:
    """Immutable host allowlists for authenticated remote runner identities."""

    policy_id: str
    audience: str
    allowed_issuers: tuple
    deployments: tuple
    required_scopes: tuple = ()
    schema_version: str = REMOTE_RUNNER_SCHEMA_VERSION

    def __post_init__(self):
        object.__setattr__(self, "policy_id", _identifier(self.policy_id, "policy_id"))
        object.__setattr__(self, "audience", _text(self.audience, "audience"))
        object.__setattr__(
            self, "allowed_issuers", _unique_text(self.allowed_issuers, "allowed_issuers")
        )
        if not isinstance(self.deployments, (tuple, list)) or not self.deployments:
            raise ValueError("deployments must be a non-empty sequence")
        deployments = tuple(self.deployments)
        if any(not isinstance(item, RemoteRunnerDeployment) for item in deployments):
            raise TypeError("deployments must contain RemoteRunnerDeployment values")
        ids = [item.deployment_id for item in deployments]
        if len(ids) != len(set(ids)):
            raise ValueError("deployment IDs must be unique")
        object.__setattr__(self, "deployments", deployments)
        scopes = () if self.required_scopes in ((), []) else _unique_text(
            self.required_scopes, "required_scopes", identifiers=True
        )
        object.__setattr__(self, "required_scopes", scopes)
        if self.schema_version != REMOTE_RUNNER_SCHEMA_VERSION:
            raise ValueError("unsupported remote runner schema_version")

    def deployment(self, deployment_id):
        """Return only a deployment explicitly present in this host policy."""
        deployment_id = _identifier(deployment_id, "deployment_id")
        for item in self.deployments:
            if item.deployment_id == deployment_id:
                return item
        raise KeyError(deployment_id)

    def as_dict(self):
        return {
            "schema_version": self.schema_version,
            "policy_id": self.policy_id,
            "audience": self.audience,
            "allowed_issuers": list(self.allowed_issuers),
            "deployments": [item.as_dict() for item in self.deployments],
            "required_scopes": list(self.required_scopes),
        }

    def digest(self):
        rendered = json.dumps(
            self.as_dict(), sort_keys=True, separators=(",", ":"), ensure_ascii=True
        )
        return hashlib.sha256(rendered.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class HostAuthenticatedRemoteRunnerIdentity:
    """Identity claims supplied only after host-side authentication succeeds.

    Constructing this record is not authentication. Hosts must verify signatures,
    issuer, audience, expiry, revocation and any transport binding with their
    authentication provider before passing the resulting claims to UEIF.
    """

    issuer: str
    subject: str
    audience: str
    deployment_id: str
    runner_id: str
    scopes: tuple
    issued_at: str
    expires_at: str

    def __post_init__(self):
        for name in ("issuer", "subject", "audience"):
            object.__setattr__(self, name, _text(getattr(self, name), name))
        for name in ("deployment_id", "runner_id"):
            object.__setattr__(self, name, _identifier(getattr(self, name), name))
        object.__setattr__(self, "scopes", _unique_text(self.scopes, "scopes", identifiers=True))
        issued = _utc_timestamp(self.issued_at, "issued_at")
        expires = _utc_timestamp(self.expires_at, "expires_at")
        if expires <= issued:
            raise ValueError("expires_at must be later than issued_at")

    def as_dict(self):
        return {
            "issuer": self.issuer,
            "subject": self.subject,
            "audience": self.audience,
            "deployment_id": self.deployment_id,
            "runner_id": self.runner_id,
            "scopes": list(self.scopes),
            "issued_at": self.issued_at,
            "expires_at": self.expires_at,
        }


@dataclass(frozen=True)
class RemoteRunnerAuthorization:
    """Policy decision for one identity and one allowlisted deployment."""

    policy_id: str
    policy_digest: str
    deployment_id: str
    runner_id: str
    endpoint_origin: str
    subject: str
    authorized_scopes: tuple
    identity_expires_at: str

    def as_dict(self):
        return {
            "policy_id": self.policy_id,
            "policy_digest": self.policy_digest,
            "deployment_id": self.deployment_id,
            "runner_id": self.runner_id,
            "endpoint_origin": self.endpoint_origin,
            "subject": self.subject,
            "authorized_scopes": list(self.authorized_scopes),
            "identity_expires_at": self.identity_expires_at,
        }


def authorize_remote_runner(policy, identity, now=None):
    """Authorize host-authenticated identity against exact deployment allowlists.

    No network operation occurs. The endpoint is taken only from trusted policy
    configuration, never from the identity, request, artifact or model output.
    """
    if not isinstance(policy, RemoteRunnerTrustPolicy):
        raise TypeError("policy must be a RemoteRunnerTrustPolicy")
    if not isinstance(identity, HostAuthenticatedRemoteRunnerIdentity):
        raise TypeError("identity must be a HostAuthenticatedRemoteRunnerIdentity")
    if identity.issuer not in policy.allowed_issuers:
        raise PermissionError("remote runner issuer is not allowlisted")
    if identity.audience != policy.audience:
        raise PermissionError("remote runner audience does not match policy")
    try:
        deployment = policy.deployment(identity.deployment_id)
    except KeyError as exc:
        raise PermissionError("remote runner deployment is not allowlisted") from exc
    if not deployment.enabled:
        raise PermissionError("remote runner deployment is disabled")
    if identity.runner_id not in deployment.allowed_runner_ids:
        raise PermissionError("remote runner ID is not allowlisted for deployment")
    missing_scopes = set(policy.required_scopes).difference(identity.scopes)
    if missing_scopes:
        raise PermissionError("remote runner identity lacks required scopes")
    current = datetime.now(timezone.utc) if now is None else now
    if not isinstance(current, datetime) or current.tzinfo is None or current.utcoffset() is None:
        raise ValueError("now must be a timezone-aware datetime")
    current = current.astimezone(timezone.utc)
    issued = _utc_timestamp(identity.issued_at, "issued_at")
    expires = _utc_timestamp(identity.expires_at, "expires_at")
    if issued > current:
        raise PermissionError("remote runner identity is not yet valid")
    if expires <= current:
        raise PermissionError("remote runner identity has expired")
    return RemoteRunnerAuthorization(
        policy_id=policy.policy_id,
        policy_digest=policy.digest(),
        deployment_id=deployment.deployment_id,
        runner_id=identity.runner_id,
        endpoint_origin=deployment.endpoint_origin,
        subject=identity.subject,
        authorized_scopes=tuple(sorted(set(identity.scopes))),
        identity_expires_at=identity.expires_at,
    )


__all__ = [
    "REMOTE_RUNNER_SCHEMA_VERSION",
    "RemoteRunnerDeployment",
    "RemoteRunnerTrustPolicy",
    "HostAuthenticatedRemoteRunnerIdentity",
    "RemoteRunnerAuthorization",
    "authorize_remote_runner",
]
