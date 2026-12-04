"""Local persistence and API orchestration for Purple Idiot Studio."""

from pathlib import Path

from ..ai import AIService
from ..creative import (
    CharacterProfileStudio,
    CharacterWorkspaceController,
    CharacterRuntime,
    CreativeService,
    CreativeWorkspace,
    LocalFileSystemAssetStore,
)
from .visual_proposals import CharacterVisualProposalStudio

PROFILE_FIELDS = ("description", "appearance", "personality", "background", "role", "behaviour")


class StudioWorkspace:
    """Own one local Creative project and its persisted character authoring state."""

    def __init__(self, root_path, *, ai_service=None, visual_candidate_retention_seconds=7 * 24 * 60 * 60):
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
        self.ai_service = ai_service if ai_service is not None else AIService()
        self.visual_candidate_retention_seconds = visual_candidate_retention_seconds
        self.service = CreativeService(ai_service=self.ai_service)
        self.asset_storage = LocalFileSystemAssetStore(self.root_path / "assets")
        self._bind_runtime()

    def _bind_runtime(self):
        state_path = self.root_path / "character-studio.json"
        studio = CharacterProfileStudio(self.workspace.project, state_path=state_path)
        self.profile_studio = studio
        self.runtime = CharacterRuntime(self.workspace.project, studio=studio)
        self.controller = CharacterWorkspaceController(
            self.workspace.project, self.service, self.runtime
        )
        self.visual_studio = CharacterVisualProposalStudio(
            self.workspace.project, studio, self.ai_service.images, self.service,
            self.asset_storage,
            state_path=self.root_path / "visual-proposals.json",
            staging_dir=self.root_path / ".visual-candidates",
            retention_seconds=self.visual_candidate_retention_seconds,
            save_project=self.save,
        )

    def save(self):
        self.workspace.save()

    @staticmethod
    def visual_proposal_payload(proposal):
        return {
            "proposal_id": proposal.proposal_id,
            "character_id": proposal.character_id,
            "base_revision": proposal.base_revision,
            "correlation_id": proposal.correlation_id,
            "provider": proposal.provider,
            "model": proposal.model,
            "brief": proposal.brief,
            "settings": dict(proposal.settings),
            "status": proposal.status,
            "source_candidate_id": proposal.source_candidate_id,
            "created_at": proposal.created_at,
            "updated_at": proposal.updated_at,
            "error": proposal.error,
            "candidates": [
                {
                    "candidate_id": item.candidate_id,
                    "ordinal": item.ordinal,
                    "status": item.status,
                    "mime_type": item.mime_type,
                    "width": item.width,
                    "height": item.height,
                    "byte_size": item.byte_size,
                    "checksum_sha256": item.checksum_sha256,
                    "asset_id": item.asset_id,
                    "association_id": item.association_id,
                }
                for item in proposal.candidates
            ],
        }

    def create_visual_proposal(self, character_id, payload):
        if not isinstance(payload, dict):
            raise TypeError("visual proposal payload must be an object")
        allowed = {"brief", "count", "negative_prompt", "model", "width", "height", "source_candidate_id"}
        unknown = set(payload) - allowed
        if unknown:
            raise ValueError("unsupported visual proposal fields: " + ", ".join(sorted(unknown)))
        proposal = self.visual_studio.create(character_id, **payload)
        return self.visual_proposal_payload(proposal)

    def list_visual_proposals(self, character_id):
        return [self.visual_proposal_payload(item) for item in self.visual_studio.list(character_id)]

    def visual_preview(self, candidate_id):
        candidate = next(
            item for proposal in self.visual_studio.list()
            for item in proposal.candidates if item.candidate_id == candidate_id
        )
        if candidate.status == "staged":
            content = self.visual_studio.preview_path(candidate_id).read_bytes()
        elif candidate.status == "approved" and candidate.asset_id:
            with self.service.open_asset(
                self.workspace.project, self.asset_storage, candidate.asset_id
            ) as stream:
                content = stream.read()
        else:
            raise ValueError("candidate preview is no longer available")
        import hashlib
        asset_checksum = (
            next((item.checksum_sha256 for item in self.workspace.project.assets
                  if item.asset_id == candidate.asset_id), None)
            if candidate.status == "approved" else candidate.checksum_sha256
        )
        if (
            len(content) != candidate.byte_size
            or hashlib.sha256(content).hexdigest() != asset_checksum
        ):
            raise ValueError("candidate preview failed integrity verification")
        return content, candidate.mime_type

    def approve_visual_candidate(self, proposal_id, candidate_id):
        asset, association = self.visual_studio.approve(proposal_id, candidate_id)
        return {
            "asset_id": asset.asset_id,
            "association_id": association.association_id,
            "character_id": association.target_id,
            "purpose": association.purpose,
        }

    def reject_visual_candidate(self, proposal_id, candidate_id=None):
        return self.visual_proposal_payload(
            self.visual_studio.reject(proposal_id, candidate_id)
        )

    def cleanup_visual_proposals(self):
        return list(self.visual_studio.cleanup_expired())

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
            "image_generation": {
                "available": bool(self.ai_service.images.provider_names),
                "providers": list(self.ai_service.images.provider_names),
            },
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
