"""Proposal and version workflow for canonical Creative character profiles."""

import json
import os
import tempfile
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from uuid import uuid4

from .models import Character, CreativeProject


PROFILE_FIELDS = (
    "description",
    "appearance",
    "personality",
    "background",
    "role",
    "behaviour",
)
_STUDIO_SCHEMA_VERSION = 1


class CharacterProposalError(ValueError):
    """Raised when a character profile proposal cannot be applied."""


@dataclass(frozen=True)
class CharacterProfileProposal:
    proposal_id: str
    character_id: str
    base_revision: int
    changes: dict
    status: str = "pending"


@dataclass(frozen=True)
class CharacterProfileVersion:
    version: int
    character_id: str
    profile: dict
    source: str = "accepted"


class CharacterProfileStudio:
    """Manage reviewable profile proposals and restorable accepted versions.

    State is in memory unless state_path is supplied. A state file stores only
    profile snapshots and proposal metadata; the CreativeProject remains the
    canonical source of current character data.
    """

    def __init__(self, project, *, state_path=None):
        if not isinstance(project, CreativeProject):
            raise TypeError("project must be a CreativeProject instance")
        self.project = project
        self.state_path = None if state_path is None else Path(state_path).expanduser()
        self._revisions = {}
        self._versions = {}
        self._proposals = {}
        for character in project.characters:
            self._revisions[character.character_id] = 1
            self._versions[character.character_id] = [
                CharacterProfileVersion(1, character.character_id, self._profile(character), "baseline")
            ]
        if self.state_path is not None:
            if self.state_path.is_file():
                self._load()
            else:
                # Persist the baseline immediately so a newly-created studio
                # is bound to its project even before the first proposal.
                self._persist()

    @staticmethod
    def _profile(character):
        return {name: getattr(character, name) for name in PROFILE_FIELDS}

    def _character(self, character_id):
        for character in self.project.characters:
            if character.character_id == character_id:
                return character
        raise CharacterProposalError("character was not found in this project")

    def _persist(self):
        if self.state_path is None:
            return
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "schema_version": _STUDIO_SCHEMA_VERSION,
            "project_id": self.project.project_id,
            "revisions": self._revisions,
            "versions": {
                key: [asdict(item) for item in value]
                for key, value in self._versions.items()
            },
            "proposals": {
                key: asdict(value) for key, value in self._proposals.items()
            },
        }
        handle = tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="\n",
            dir=str(self.state_path.parent),
            prefix="." + self.state_path.name + ".", suffix=".tmp", delete=False,
        )
        temporary = Path(handle.name)
        try:
            with handle:
                json.dump(payload, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(str(temporary), str(self.state_path))
        except Exception:
            try:
                temporary.unlink()
            except OSError:
                pass
            raise

    def _load(self):
        try:
            payload = json.loads(self.state_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise CharacterProposalError("character studio state is invalid") from exc
        if (
            not isinstance(payload, dict)
            or payload.get("schema_version") != _STUDIO_SCHEMA_VERSION
            or payload.get("project_id") != self.project.project_id
        ):
            raise CharacterProposalError("character studio state does not match this project")
        try:
            self._revisions = {str(k): int(v) for k, v in payload["revisions"].items()}
            self._versions = {
                key: [CharacterProfileVersion(**item) for item in items]
                for key, items in payload["versions"].items()
            }
            self._proposals = {
                key: CharacterProfileProposal(**item)
                for key, item in payload["proposals"].items()
            }
        except (KeyError, TypeError, ValueError) as exc:
            raise CharacterProposalError("character studio state has an invalid structure") from exc
        for character_id in self._revisions:
            self._character(character_id)

    def propose(self, character_id, **changes):
        self._character(character_id)
        if not changes:
            raise CharacterProposalError("proposal must contain at least one profile change")
        unknown = set(changes) - set(PROFILE_FIELDS)
        if unknown:
            raise CharacterProposalError("unsupported profile fields: " + ", ".join(sorted(unknown)))
        if any(not isinstance(value, str) for value in changes.values()):
            raise TypeError("proposed profile values must be strings")
        proposal = CharacterProfileProposal(
            proposal_id=str(uuid4()),
            character_id=character_id,
            base_revision=self._revisions.get(character_id, 1),
            changes=dict(changes),
        )
        self._proposals[proposal.proposal_id] = proposal
        try:
            self._persist()
        except Exception:
            self._proposals.pop(proposal.proposal_id, None)
            raise
        return proposal

    def preview(self, proposal_id):
        proposal = self._proposal(proposal_id)
        character = self._character(proposal.character_id)
        return replace(character, **proposal.changes)

    def _proposal(self, proposal_id):
        try:
            return self._proposals[proposal_id]
        except KeyError as exc:
            raise CharacterProposalError("proposal was not found") from exc

    def accept(self, proposal_id):
        proposal = self._proposal(proposal_id)
        if proposal.status != "pending":
            raise CharacterProposalError("only pending proposals can be accepted")
        if proposal.base_revision != self._revisions.get(proposal.character_id, 1):
            raise CharacterProposalError("proposal is stale; create a new proposal against the latest profile")
        current = self._character(proposal.character_id)
        history = self._versions.get(proposal.character_id, ())
        if history and self._profile(current) != history[-1].profile:
            raise CharacterProposalError(
                "canonical character profile changed outside Character Studio; reload and create a new proposal"
            )
        updated = replace(current, **proposal.changes)
        index = self.project.characters.index(current)
        old_revisions = self._revisions.copy()
        old_versions = {key: list(value) for key, value in self._versions.items()}
        old_proposals = self._proposals.copy()
        self.project.characters[index] = updated
        revision = self._revisions.get(proposal.character_id, 1) + 1
        self._revisions[proposal.character_id] = revision
        self._versions.setdefault(proposal.character_id, []).append(
            CharacterProfileVersion(revision, proposal.character_id, self._profile(updated))
        )
        self._proposals[proposal_id] = replace(proposal, status="accepted")
        try:
            self._persist()
        except Exception:
            self.project.characters[index] = current
            self._revisions = old_revisions
            self._versions = old_versions
            self._proposals = old_proposals
            raise
        return updated

    def reject(self, proposal_id):
        proposal = self._proposal(proposal_id)
        if proposal.status != "pending":
            raise CharacterProposalError("only pending proposals can be rejected")
        rejected = replace(proposal, status="rejected")
        self._proposals[proposal_id] = rejected
        try:
            self._persist()
        except Exception:
            self._proposals[proposal_id] = proposal
            raise
        return rejected

    def list_versions(self, character_id):
        self._character(character_id)
        return tuple(self._versions.get(character_id, ()))

    def restore(self, character_id, version):
        current = self._character(character_id)
        snapshots = self._versions.get(character_id, ())
        target = next((item for item in snapshots if item.version == version), None)
        if target is None:
            raise CharacterProposalError("character profile version was not found")
        restored = replace(current, **target.profile)
        index = self.project.characters.index(current)
        old_revisions = self._revisions.copy()
        old_versions = {key: list(value) for key, value in self._versions.items()}
        self.project.characters[index] = restored
        revision = self._revisions.get(character_id, 1) + 1
        self._revisions[character_id] = revision
        self._versions.setdefault(character_id, []).append(
            CharacterProfileVersion(revision, character_id, self._profile(restored), "restore")
        )
        try:
            self._persist()
        except Exception:
            self.project.characters[index] = current
            self._revisions = old_revisions
            self._versions = old_versions
            raise
        return restored
