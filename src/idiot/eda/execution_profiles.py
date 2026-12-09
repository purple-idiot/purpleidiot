"""Trusted host-configured local execution profiles for UEIF.

Profiles are declarative configuration. Registering or enabling a profile does
not launch a process, resolve an executable, inspect a filesystem path, or grant
authority to request/client/model supplied values.
"""
from dataclasses import dataclass
from datetime import datetime, timezone
import ntpath
import posixpath
import re
from typing import Tuple


EXECUTION_PROFILE_SCHEMA_VERSION = "1.0"
_PROFILE_ID = re.compile(r"^[a-z0-9][a-z0-9._-]{0,63}$")
_EXECUTABLE_ID = re.compile(r"^[a-z0-9][a-z0-9._-]{0,63}$")
_PROFILE_STATES = frozenset(("configured", "enabled", "disabled"))


def _text(value, field):
    if not isinstance(value, str) or not value or value.strip() != value:
        raise ValueError("{} must be a non-empty trimmed string".format(field))
    if any(ord(char) < 32 or ord(char) == 127 for char in value):
        raise ValueError("{} contains a control character".format(field))
    return value


def _absolute_host_path(value, field):
    value = _text(value, field)
    if not (posixpath.isabs(value) or ntpath.isabs(value)):
        raise ValueError("{} must be an absolute host path".format(field))
    # Reject traversal rather than silently normalizing a trusted host setting.
    parts = value.replace("\\", "/").split("/")
    if ".." in parts:
        raise ValueError("{} must not contain parent traversal".format(field))
    return value


@dataclass(frozen=True)
class LocalExecutable:
    """One explicitly trusted executable location; never a command or shell line."""

    executable_id: str
    path: str

    def __post_init__(self):
        executable_id = _text(self.executable_id, "executable_id")
        if not _EXECUTABLE_ID.fullmatch(executable_id):
            raise ValueError("executable_id must be a stable lowercase identifier")
        object.__setattr__(self, "path", _absolute_host_path(self.path, "executable path"))

    def to_dict(self):
        return {"executable_id": self.executable_id, "path": self.path}


@dataclass(frozen=True)
class LocalExecutionProfile:
    """Immutable local runner configuration supplied by trusted host code."""

    profile_id: str
    display_name: str
    platform: str
    working_directory: str
    executables: Tuple[LocalExecutable, ...]
    schema_version: str = EXECUTION_PROFILE_SCHEMA_VERSION

    def __post_init__(self):
        profile_id = _text(self.profile_id, "profile_id")
        if not _PROFILE_ID.fullmatch(profile_id):
            raise ValueError("profile_id must be a stable lowercase identifier")
        object.__setattr__(self, "display_name", _text(self.display_name, "display_name"))
        object.__setattr__(self, "platform", _text(self.platform, "platform"))
        object.__setattr__(
            self, "working_directory",
            _absolute_host_path(self.working_directory, "working_directory"),
        )
        if self.schema_version != EXECUTION_PROFILE_SCHEMA_VERSION:
            raise ValueError("unsupported execution profile schema_version")
        if not isinstance(self.executables, (tuple, list)) or not self.executables:
            raise ValueError("executables must be a non-empty sequence")
        executables = tuple(self.executables)
        if any(not isinstance(item, LocalExecutable) for item in executables):
            raise TypeError("executables must contain LocalExecutable values")
        ids = [item.executable_id for item in executables]
        if len(set(ids)) != len(ids):
            raise ValueError("executable_id values must be unique within a profile")
        object.__setattr__(self, "executables", executables)

    def executable(self, executable_id):
        """Resolve an executable only by its host-configured stable identifier."""
        if not isinstance(executable_id, str) or not executable_id.strip():
            raise ValueError("executable_id must be a non-empty string")
        for item in self.executables:
            if item.executable_id == executable_id.strip():
                return item
        raise KeyError(executable_id)

    def to_dict(self):
        return {
            "schema_version": self.schema_version,
            "profile_id": self.profile_id,
            "display_name": self.display_name,
            "platform": self.platform,
            "working_directory": self.working_directory,
            "executables": [item.to_dict() for item in self.executables],
        }


@dataclass(frozen=True)
class ExecutionProfileRecord:
    """Immutable profile lifecycle snapshot."""

    profile: LocalExecutionProfile
    state: str
    created_at: str
    updated_at: str

    def __post_init__(self):
        if not isinstance(self.profile, LocalExecutionProfile):
            raise TypeError("profile must be a LocalExecutionProfile")
        if self.state not in _PROFILE_STATES:
            raise ValueError("unsupported execution profile state")
        object.__setattr__(self, "created_at", _text(self.created_at, "created_at"))
        object.__setattr__(self, "updated_at", _text(self.updated_at, "updated_at"))

    def to_dict(self):
        return {
            "profile": self.profile.to_dict(),
            "state": self.state,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


class LocalExecutionProfileRegistry:
    """In-memory lifecycle registry for profiles explicitly supplied by a host.

    This registry is process-local and non-durable. Hosts own persistence,
    authorization, filesystem/executable verification and process supervision.
    """

    def __init__(self, clock=None):
        self._profiles = {}
        self._clock = clock or (lambda: datetime.now(timezone.utc).isoformat())

    def _timestamp(self):
        return _text(self._clock(), "clock timestamp")

    def register(self, profile):
        """Register a profile in the configured state; never enable implicitly."""
        if not isinstance(profile, LocalExecutionProfile):
            raise TypeError("profile must be a LocalExecutionProfile")
        if profile.profile_id in self._profiles:
            raise ValueError("profile_id is already registered: {}".format(profile.profile_id))
        now = self._timestamp()
        record = ExecutionProfileRecord(profile, "configured", now, now)
        self._profiles[profile.profile_id] = record
        return record

    def enable(self, profile_id):
        """Explicitly enable a configured or disabled host profile."""
        record = self.get(profile_id)
        if record.state == "enabled":
            return record
        updated = ExecutionProfileRecord(
            record.profile, "enabled", record.created_at, self._timestamp()
        )
        self._profiles[record.profile.profile_id] = updated
        return updated

    def disable(self, profile_id):
        """Disable an enabled profile without deleting its configuration."""
        record = self.get(profile_id)
        if record.state == "disabled":
            return record
        updated = ExecutionProfileRecord(
            record.profile, "disabled", record.created_at, self._timestamp()
        )
        self._profiles[record.profile.profile_id] = updated
        return updated

    def remove(self, profile_id):
        """Remove a profile only when it is not enabled."""
        record = self.get(profile_id)
        if record.state == "enabled":
            raise ValueError("enabled execution profiles must be disabled before removal")
        return self._profiles.pop(record.profile.profile_id)

    def get(self, profile_id):
        if not isinstance(profile_id, str) or not profile_id.strip():
            raise ValueError("profile_id must be a non-empty string")
        return self._profiles[profile_id.strip()]

    def list_profiles(self):
        """Return lifecycle snapshots in deterministic profile-ID order."""
        return tuple(self._profiles[key] for key in sorted(self._profiles))

    def __len__(self):
        return len(self._profiles)


__all__ = [
    "EXECUTION_PROFILE_SCHEMA_VERSION",
    "LocalExecutable",
    "LocalExecutionProfile",
    "ExecutionProfileRecord",
    "LocalExecutionProfileRegistry",
]
