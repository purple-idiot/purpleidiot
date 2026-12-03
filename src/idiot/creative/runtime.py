"""Provider-neutral contracts for live Creative character sessions.

These types describe the boundary between the Creative domain and an
application-owned host surface. They intentionally contain no UI or provider
implementations.
"""

from dataclasses import dataclass
from typing import Mapping, Optional, Protocol, Tuple
from types import MappingProxyType

from .character_studio import CharacterProfileStudio
from .models import CreativeProject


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

    def refresh_session(self) -> CharacterSessionSnapshot:
        """Return the latest snapshot for the active character session."""

    def propose(self, **changes):
        """Create a pending profile proposal for the active character."""

    def preview(self, proposal_id: str):
        """Return a non-canonical Character preview for a pending proposal."""

    def accept(self, proposal_id: str) -> CharacterSessionSnapshot:
        """Accept a proposal and return the updated session snapshot."""

    def reject(self, proposal_id: str) -> CharacterSessionSnapshot:
        """Reject a proposal and return the unchanged canonical snapshot."""

    def restore(self, version: int) -> CharacterSessionSnapshot:
        """Restore an accepted profile version as a new canonical revision."""



class CharacterRuntime:
    """Coordinate a character authoring session using Creative domain services.

    The runtime is provider-neutral. It delegates canonical profile mutations
    and version history to CharacterProfileStudio and never writes workspace
    files itself. The application remains responsible for saving its workspace.
    """

    def __init__(self, project, *, studio=None, host=None, capabilities=()):
        if not isinstance(project, CreativeProject):
            raise TypeError("project must be a CreativeProject instance")
        if studio is None:
            studio = CharacterProfileStudio(project)
        if not isinstance(studio, CharacterProfileStudio) or studio.project is not project:
            raise TypeError("studio must be a CharacterProfileStudio for this project")
        if host is not None:
            # Duck-typed adapters keep host integrations lightweight.
            for method in (
                "on_character_session_opened",
                "on_character_session_updated",
                "on_character_runtime_error",
            ):
                if not callable(getattr(host, method, None)):
                    raise TypeError("host must implement CharacterHostAdapter callbacks")
        capability_values = tuple(capabilities)
        if any(not isinstance(item, RuntimeCapability) for item in capability_values):
            raise TypeError("capabilities must contain RuntimeCapability values")
        names = [item.name for item in capability_values]
        if len(names) != len(set(names)):
            raise ValueError("capability names must be unique")
        if "profile_proposals" not in names:
            capability_values += (RuntimeCapability("profile_proposals", True),)
        if "image_generation" not in names:
            capability_values += (
                RuntimeCapability("image_generation", False, "No image generation provider is configured"),
            )
        self.project = project
        self.studio = studio
        self.host = host
        self.capabilities = capability_values
        self._active_character_id = None

    def _find_character(self, character_id):
        if not isinstance(character_id, str) or not character_id.strip():
            raise ValueError("character_id must be a non-empty string")
        for character in self.project.characters:
            if character.character_id == character_id:
                return character
        raise CharacterNotFoundError("character was not found in the active Creative project")

    def _require_session(self, character_id=None):
        active = self._active_character_id
        if active is None:
            raise CharacterSessionError("open a character session before using runtime operations")
        if character_id is not None and character_id != active:
            raise CharacterSessionError("operation character does not match the active session")
        return self._find_character(active)

    def _snapshot(self, character_id):
        character = self._find_character(character_id)
        versions = self.studio.list_versions(character_id)
        proposals = tuple(
            CharacterProposalSummary(
                proposal_id=item.proposal_id,
                character_id=item.character_id,
                base_revision=item.base_revision,
                status=item.status,
                changed_fields=tuple(sorted(item.changes)),
            )
            for item in self.studio.list_proposals(character_id)
        )
        return CharacterSessionSnapshot(
            project_id=self.project.project_id,
            character_id=character.character_id,
            character_name=character.name,
            profile=self.studio.profile_snapshot(character_id),
            revision=self.studio.revision(character_id),
            versions=tuple(item.version for item in versions),
            proposals=proposals,
            capabilities=self.capabilities,
        )

    def _notify(self, callback_name, value):
        if self.host is not None:
            getattr(self.host, callback_name)(value)

    def open_session(self, character_id):
        self._find_character(character_id)
        self._active_character_id = character_id
        snapshot = self._snapshot(character_id)
        self._notify("on_character_session_opened", snapshot)
        return snapshot

    def refresh_session(self):
        character = self._require_session()
        return self._snapshot(character.character_id)

    def propose(self, **changes):
        character = self._require_session()
        return self.studio.propose(character.character_id, **changes)

    def preview(self, proposal_id):
        self._require_session()
        proposal = self.studio.get_proposal(proposal_id)
        self._require_session(proposal.character_id)
        return self.studio.preview(proposal_id)

    def accept(self, proposal_id):
        self._require_session()
        proposal = self.studio.get_proposal(proposal_id)
        self._require_session(proposal.character_id)
        self.studio.accept(proposal_id)
        snapshot = self._snapshot(proposal.character_id)
        self._notify("on_character_session_updated", snapshot)
        return snapshot

    def reject(self, proposal_id):
        self._require_session()
        proposal = self.studio._proposal(proposal_id)
        self._require_session(proposal.character_id)
        self.studio.reject(proposal_id)
        return self._snapshot(proposal.character_id)

    def restore(self, version):
        character = self._require_session()
        self.studio.restore(character.character_id, version)
        snapshot = self._snapshot(character.character_id)
        self._notify("on_character_session_updated", snapshot)
        return snapshot
