"""Deterministic verification plans and explicit test-profile contracts.

These records describe what a host must verify and the exact provider/tool/input
contract required. They do not resolve executables, install providers or execute
checks; those remain trusted-host responsibilities.
"""
from dataclasses import dataclass
from typing import Mapping, Optional, Tuple

from .contracts import ArtifactRef, _canonical_digest, _json_mapping, _text
from .providers import get_provider_manifest
from .revisions import RevisionNodeRef
from .verification import VerificationCheckRef


VERIFICATION_PLAN_SCHEMA_VERSION = "1.0"


@dataclass(frozen=True)
class VerificationInputRequirement:
    """A named input slot with accepted media types and cardinality."""

    input_key: str
    media_types: Tuple[str, ...]
    min_count: int = 1
    max_count: Optional[int] = None

    def __post_init__(self):
        object.__setattr__(self, "input_key", _text(self.input_key, "input_key"))
        if isinstance(self.media_types, str):
            raise TypeError("media_types must be a sequence of strings")
        try:
            values = tuple(_text(item, "media_type") for item in self.media_types)
        except TypeError as exc:
            raise TypeError("media_types must be a sequence of strings") from exc
        if not values or len(values) != len(set(values)):
            raise ValueError("media_types must be non-empty and unique")
        object.__setattr__(self, "media_types", values)
        if isinstance(self.min_count, bool) or not isinstance(self.min_count, int) or self.min_count < 0:
            raise ValueError("min_count must be a non-negative integer")
        if self.max_count is not None:
            if isinstance(self.max_count, bool) or not isinstance(self.max_count, int) or self.max_count < self.min_count:
                raise ValueError("max_count must be an integer greater than or equal to min_count")

    def as_dict(self):
        return {
            "input_key": self.input_key,
            "media_types": list(self.media_types),
            "min_count": self.min_count,
            "max_count": self.max_count,
        }


@dataclass(frozen=True)
class VerificationTestProfile:
    """Immutable, provider-pinned test definition with a content-derived identity."""

    check_ref: VerificationCheckRef
    provider_id: str
    adapter_id: str
    adapter_version: str
    tool_name: str
    tool_version: str
    operation: str
    input_requirements: Tuple[VerificationInputRequirement, ...]
    configuration: dict = None
    schema_version: str = VERIFICATION_PLAN_SCHEMA_VERSION

    def __post_init__(self):
        if not isinstance(self.check_ref, VerificationCheckRef):
            raise TypeError("check_ref must be a VerificationCheckRef")
        if self.schema_version != VERIFICATION_PLAN_SCHEMA_VERSION:
            raise ValueError("unsupported verification plan schema version")
        for name in (
            "provider_id", "adapter_id", "adapter_version", "tool_name",
            "tool_version", "operation",
        ):
            object.__setattr__(self, name, _text(getattr(self, name), name))
        if self.check_ref.tool_ref and self.check_ref.tool_ref != self.provider_id:
            raise ValueError("check_ref.tool_ref must match provider_id")
        if self.check_ref.tool_version and self.check_ref.tool_version != self.tool_version:
            raise ValueError("check_ref.tool_version must match the pinned tool_version")

        manifest = get_provider_manifest(self.provider_id)
        if self.tool_name != manifest.display_name:
            raise ValueError("tool_name must match the selected provider manifest")
        if self.adapter_id not in manifest.adapter_ids:
            raise ValueError("adapter_id is not declared by the selected provider")
        if self.operation not in manifest.supported_operations:
            raise ValueError("operation is not declared by the selected provider")

        requirements = tuple(self.input_requirements)
        if not requirements or any(
            not isinstance(item, VerificationInputRequirement) for item in requirements
        ):
            raise ValueError("input_requirements must contain at least one typed requirement")
        keys = [item.input_key for item in requirements]
        if len(keys) != len(set(keys)):
            raise ValueError("input requirement keys must be unique")
        object.__setattr__(self, "input_requirements", requirements)
        object.__setattr__(
            self, "configuration",
            _json_mapping({} if self.configuration is None else self.configuration, "configuration"),
        )

    def identity_payload(self):
        return {
            "schema_version": self.schema_version,
            "check_ref": self.check_ref.as_dict(),
            "provider_id": self.provider_id,
            "adapter_id": self.adapter_id,
            "adapter_version": self.adapter_version,
            "tool_name": self.tool_name,
            "tool_version": self.tool_version,
            "operation": self.operation,
            "input_requirements": [item.as_dict() for item in self.input_requirements],
            "configuration": self.configuration,
        }

    @property
    def profile_id(self):
        return "vprof-" + _canonical_digest(self.identity_payload())

    def digest(self):
        return _canonical_digest(self.identity_payload())

    def as_dict(self):
        data = self.identity_payload()
        data["profile_id"] = self.profile_id
        return data

    def validate_input_bindings(self, bindings):
        """Validate named ArtifactRef inputs without opening or executing them."""
        if not isinstance(bindings, Mapping):
            raise TypeError("bindings must be a mapping of input_key to ArtifactRef sequence")
        expected = {item.input_key: item for item in self.input_requirements}
        unknown = set(bindings) - set(expected)
        if unknown:
            raise ValueError("unknown input binding keys: {}".format(", ".join(sorted(unknown))))
        seen_artifact_ids = set()
        errors = []
        for key, requirement in expected.items():
            raw = bindings.get(key, ())
            if isinstance(raw, ArtifactRef):
                values = (raw,)
            else:
                if isinstance(raw, (str, bytes)):
                    raise TypeError("input binding '{}' must contain ArtifactRef values".format(key))
                try:
                    values = tuple(raw)
                except TypeError as exc:
                    raise TypeError("input binding '{}' must be a sequence".format(key)) from exc
            if any(not isinstance(item, ArtifactRef) for item in values):
                raise TypeError("input binding '{}' must contain ArtifactRef values".format(key))
            if len(values) < requirement.min_count:
                errors.append("{} requires at least {} artifact(s)".format(key, requirement.min_count))
            if requirement.max_count is not None and len(values) > requirement.max_count:
                errors.append("{} allows at most {} artifact(s)".format(key, requirement.max_count))
            for artifact in values:
                if artifact.role != "input":
                    errors.append("{} contains a non-input artifact".format(key))
                if artifact.media_type not in requirement.media_types:
                    errors.append("{} does not accept media type {}".format(key, artifact.media_type))
                if artifact.artifact_id in seen_artifact_ids:
                    errors.append("artifact IDs cannot be reused across input bindings")
                seen_artifact_ids.add(artifact.artifact_id)
        if errors:
            raise ValueError("; ".join(errors))
        return True


@dataclass(frozen=True)
class VerificationPlan:
    """A revision-bound, immutable collection of verification test profiles."""

    plan_id: str
    domain: str
    target_revision: RevisionNodeRef
    profiles: Tuple[VerificationTestProfile, ...]
    schema_version: str = VERIFICATION_PLAN_SCHEMA_VERSION

    def __post_init__(self):
        object.__setattr__(self, "plan_id", _text(self.plan_id, "plan_id"))
        object.__setattr__(self, "domain", _text(self.domain, "domain"))
        if self.schema_version != VERIFICATION_PLAN_SCHEMA_VERSION:
            raise ValueError("unsupported verification plan schema version")
        if not isinstance(self.target_revision, RevisionNodeRef):
            raise TypeError("target_revision must be a RevisionNodeRef")
        if self.domain != self.target_revision.domain:
            raise ValueError("plan domain must match target_revision.domain")
        profiles = tuple(self.profiles)
        if not profiles or any(not isinstance(item, VerificationTestProfile) for item in profiles):
            raise ValueError("profiles must contain at least one VerificationTestProfile")
        if any(item.check_ref.domain != self.domain for item in profiles):
            raise ValueError("all profile checks must belong to the plan domain")
        identities = [item.profile_id for item in profiles]
        if len(identities) != len(set(identities)):
            raise ValueError("profile identities must be unique")
        object.__setattr__(self, "profiles", profiles)

    def as_dict(self):
        return {
            "schema_version": self.schema_version,
            "plan_id": self.plan_id,
            "domain": self.domain,
            "target_revision": self.target_revision.as_dict(),
            "profiles": [item.as_dict() for item in self.profiles],
        }

    def digest(self):
        return _canonical_digest(self.as_dict())


__all__ = [
    "VERIFICATION_PLAN_SCHEMA_VERSION",
    "VerificationInputRequirement",
    "VerificationTestProfile",
    "VerificationPlan",
]
