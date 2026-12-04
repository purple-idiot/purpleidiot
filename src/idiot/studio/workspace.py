"""Local persistence and API orchestration for Purple Idiot Studio."""

from pathlib import Path

from ..creative import (
    CharacterProfileStudio,
    CharacterWorkspaceController,
    CharacterRuntime,
    CreativeService,
    CreativeWorkspace,
)

PROFILE_FIELDS = ("description", "appearance", "personality", "background", "role", "behaviour")


class StudioWorkspace:
    """Own one local Creative project and its persisted character authoring state."""

    def __init__(self, root_path):
        self.root_path = Path(root_path).expanduser()
        self.root_path.mkdir(parents=True, exist_ok=True)
        if (self.root_path / "workspace.json").is_file():
            self.workspace = CreativeWorkspace.open(self.root_path)
        else:
            if any(self.root_path.iterdir()):
                raise ValueError("Studio data directory exists but is not a Creative workspace")
            service = CreativeService()
            project = service.create_project("My Creative Project", format="film")
            self.workspace = CreativeWorkspace.create(project, self.root_path)
        self.service = CreativeService()
        self._bind_runtime()

    def _bind_runtime(self):
        state_path = self.root_path / "character-studio.json"
        studio = CharacterProfileStudio(self.workspace.project, state_path=state_path)
        self.runtime = CharacterRuntime(self.workspace.project, studio=studio)
        self.controller = CharacterWorkspaceController(
            self.workspace.project, self.service, self.runtime
        )

    def save(self):
        self.workspace.save()

    def project_payload(self):
        project = self.workspace.project
        return {
            "project_id": project.project_id,
            "title": project.title,
            "format": project.format,
            "characters": [
                {"character_id": item.character_id, "name": item.name}
                for item in project.characters
            ],
            "active_character_id": self.runtime._active_character_id,
            "capabilities": [
                {"name": item.name, "available": item.available, "reason": item.reason}
                for item in self.runtime.capabilities
            ],
        }

    @staticmethod
    def snapshot_payload(snapshot):
        return {
            "project_id": snapshot.project_id,
            "character_id": snapshot.character_id,
            "character_name": snapshot.character_name,
            "profile": dict(snapshot.profile),
            "revision": snapshot.revision,
            "versions": list(snapshot.versions),
            "proposals": [
                {
                    "proposal_id": item.proposal_id,
                    "base_revision": item.base_revision,
                    "status": item.status,
                    "changed_fields": list(item.changed_fields),
                }
                for item in snapshot.proposals
            ],
            "capabilities": [
                {"name": item.name, "available": item.available, "reason": item.reason}
                for item in snapshot.capabilities
            ],
        }

    def create_character(self, payload):
        name = payload.get("name", "")
        profile = {key: payload.get(key, "") for key in PROFILE_FIELDS}
        if not isinstance(name, str) or not name.strip():
            raise ValueError("character name is required")
        if any(not isinstance(value, str) for value in profile.values()):
            raise ValueError("character profile values must be strings")
        snapshot = self.controller.create_character(name.strip(), **profile)
        self.save()
        return self.snapshot_payload(snapshot)

    def open_character(self, character_id):
        return self.snapshot_payload(self.controller.open_character(character_id))

    def propose(self, character_id, payload):
        snapshot = self.controller.open_character(character_id)
        changes = {key: value for key, value in payload.items() if key in PROFILE_FIELDS}
        if not changes:
            raise ValueError("provide at least one supported profile field")
        if any(not isinstance(value, str) for value in changes.values()):
            raise ValueError("profile changes must be strings")
        proposal = self.controller.propose(**changes)
        return {
            "proposal_id": proposal.proposal_id,
            "character_id": proposal.character_id,
            "base_revision": proposal.base_revision,
            "status": proposal.status,
            "changed_fields": sorted(proposal.changes),
            "snapshot": self.snapshot_payload(snapshot),
        }

    def preview(self, proposal_id):
        character = self.controller.preview(proposal_id)
        return {
            "character_id": character.character_id,
            "name": character.name,
            "profile": {key: getattr(character, key) for key in PROFILE_FIELDS},
        }

    def accept(self, proposal_id):
        snapshot = self.controller.accept(proposal_id)
        self.save()
        return self.snapshot_payload(snapshot)

    def reject(self, proposal_id):
        snapshot = self.controller.reject(proposal_id)
        return self.snapshot_payload(snapshot)

    def restore(self, character_id, version):
        if isinstance(version, bool) or not isinstance(version, int) or version < 1:
            raise ValueError("version must be a positive integer")
        self.controller.open_character(character_id)
        snapshot = self.controller.restore(version)
        self.save()
        return self.snapshot_payload(snapshot)
