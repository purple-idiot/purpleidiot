"""Provider-neutral contracts for live Creative character sessions.

These types describe the boundary between the Creative domain and an
application-owned host surface. They intentionally contain no UI or provider
implementations.
"""

from dataclasses import dataclass
from typing import Mapping, Optional, Protocol, Tuple
from types import MappingProxyType


class CharacterRuntimeError(Exception):
    """Base error raised by a character runtime implementation."""


class CharacterNotFoundError(CharacterRuntimeError):
    """The requested character does not belong to the active project."""


class CharacterCapabilityUnavailableError(CharacterRuntimeError):
    """An optional runtime capability is not available in the current host."""


class CharacterSessionError(CharacterRuntimeError):
    """A character session could not be opened or refreshed."""


@dataclass(frozen=True)
class RuntimeCapability:
    """Availability of one named, provider-neutral runtime capability."""

    name: str
    available: bool
    reason: Optional[str] = None

    def __post_init__(self):
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("capability name must not be empty")
        if not isinstance(self.available, bool):
            raise TypeError("capability availability must be a boolean")
        if self.reason is not None and not isinstance(self.reason, str):
            raise TypeError("capability reason must be a string or None")
        if self.available and self.reason:
            raise ValueError("available capabilities must not include an unavailable reason")


@dataclass(frozen=True)
class CharacterProposalSummary:
    """Read-only proposal metadata suitable for a host surface."""

    proposal_id: str
    character_id: str
    base_revision: int
    status: str
    changed_fields: Tuple[str, ...]

    def __post_init__(self):
        for name in ("proposal_id", "character_id"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError("{} must not be empty".format(name))
        if isinstance(self.base_revision, bool) or not isinstance(self.base_revision, int) or self.base_revision < 1:
            raise ValueError("base_revision must be a positive integer")
        if self.status not in ("pending", "accepted", "rejected"):
            raise ValueError("unsupported proposal status")
        fields = tuple(self.changed_fields)
        if any(not isinstance(item, str) or not item.strip() for item in fields):
            raise ValueError("changed_fields must contain non-empty strings")
        object.__setattr__(self, "changed_fields", fields)


@dataclass(frozen=True)
class CharacterSessionSnapshot:
    """Immutable view of one character's canonical state and authoring options.

    The profile is copied into a read-only mapping so host code cannot mutate
    project state by retaining or editing a reference from the snapshot.
    """

    project_id: str
    character_id: str
    character_name: str
    profile: Mapping[str, str]
    revision: int
    versions: Tuple[int, ...] = ()
    proposals: Tuple[CharacterProposalSummary, ...] = ()
    capabilities: Tuple[RuntimeCapability, ...] = ()

    def __post_init__(self):
        for name in ("project_id", "character_id", "character_name"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError("{} must not be empty".format(name))
        if isinstance(self.revision, bool) or not isinstance(self.revision, int) or self.revision < 1:
            raise ValueError("revision must be a positive integer")
        if not isinstance(self.profile, Mapping):
            raise TypeError("profile must be a mapping")
        profile = dict(self.profile)
        if any(not isinstance(key, str) or not isinstance(value, str) for key, value in profile.items()):
            raise TypeError("profile keys and values must be strings")
        versions = tuple(self.versions)
        if any(isinstance(item, bool) or not isinstance(item, int) or item < 1 for item in versions):
            raise ValueError("versions must contain positive integers")
        proposals = tuple(self.proposals)
        if any(not isinstance(item, CharacterProposalSummary) for item in proposals):
            raise TypeError("proposals must contain CharacterProposalSummary values")
        capabilities = tuple(self.capabilities)
        if any(not isinstance(item, RuntimeCapability) for item in capabilities):
            raise TypeError("capabilities must contain RuntimeCapability values")
        object.__setattr__(self, "profile", MappingProxyType(profile))
        object.__setattr__(self, "versions", versions)
        object.__setattr__(self, "proposals", proposals)
        object.__setattr__(self, "capabilities", capabilities)


class CharacterHostAdapter(Protocol):
    """Callbacks implemented by an application-owned visual/audio host."""

    def on_character_session_opened(self, snapshot: CharacterSessionSnapshot) -> None:
        """Present or focus the host surface for a newly opened character."""

    def on_character_session_updated(self, snapshot: CharacterSessionSnapshot) -> None:
        """Refresh the host surface after an accepted state transition."""

    def on_character_runtime_error(self, error: CharacterRuntimeError) -> None:
        """Present a typed runtime failure without depending on provider details."""


class CharacterRuntimeService(Protocol):
    """Provider-neutral operations expected from a character runtime service."""

    def open_session(self, character_id: str) -> CharacterSessionSnapshot:
        """Open a read-only snapshot for a character in the active project."""
