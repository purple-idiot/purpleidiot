from .continuity import validate_continuity as _validate_continuity
from .scene_breakdown import validate_scene_breakdown as _validate_scene_breakdown
from .models import (
    AssetAssociation,
    AssetTargetType,
    Character,
    CharacterContinuityFact,
    CharacterRelationship,
    CreativeProject,
    EditSequence,
    Location,
    MediaAsset,
    Scene,
    TimelineClip,
    TimelineTime,
    TimelineTrack,
)
from .serialization import export_fountain, project_from_json, project_to_json
from .assets import validate_assets as _validate_assets
from .storage import StoredAsset
from .timeline_validation import validate_timeline as _validate_timeline
from ..exceptions import AssetStorageError, AssetStorageNotFoundError


class CreativeService:
    def __init__(self, ai_service=None):
        self.ai = ai_service

    def create_project(self, title: str, *, format="screenplay"):
        return CreativeProject(title=title, format=format)

    def add_character(
        self,
        project: CreativeProject,
        name: str,
        description="",
        *,
        appearance="",
        personality="",
        background="",
        role="",
        behaviour="",
    ):
        return project.add_character(Character(
            name=name,
            description=description,
            appearance=appearance,
            personality=personality,
            background=background,
            role=role,
            behaviour=behaviour,
        ))


    def add_relationship(
        self,
        project: CreativeProject,
        source_character_id: str,
        target_character_id: str,
        relationship_type,
        label: str,
        *,
        description="",
        directionality="directed",
    ):
        relationship = CharacterRelationship(
            source_character_id=source_character_id,
            target_character_id=target_character_id,
            relationship_type=relationship_type,
            label=label,
            description=description,
            directionality=directionality,
        )
        return project.add_relationship(relationship)






    @staticmethod
    def _require_asset_storage(storage):
        if not isinstance(getattr(storage, "provider_id", None), str) or not storage.provider_id.strip():
            raise TypeError("storage must expose a non-empty provider_id")
        for name in ("put", "open", "exists", "delete"):
            if not callable(getattr(storage, name, None)):
                raise TypeError("storage must implement {}".format(name))
        return storage.provider_id

    @staticmethod
    def _find_asset(project: CreativeProject, asset_id: str):
        for asset in project.assets:
            if asset.asset_id == asset_id:
                return asset
        raise ValueError("asset was not found")

    @staticmethod
    def _cleanup_failed_asset_write(storage, stored_asset):
        try:
            if not storage.delete(stored_asset.storage_key):
                raise AssetStorageError("stored object cleanup could not be confirmed")
        except Exception as cleanup_error:
            raise AssetStorageError(
                "asset metadata operation failed and stored object cleanup failed"
            ) from cleanup_error

    def import_asset(
        self,
        project: CreativeProject,
        storage,
        source,
        display_name: str,
        category,
        *,
        description="",
        tags=(),
        mime_type=None,
    ):
        provider_id = self._require_asset_storage(storage)
        stored = storage.put(source)
        if not isinstance(stored, StoredAsset):
            raise TypeError("storage.put must return a StoredAsset")
        try:
            asset = MediaAsset(
                display_name=display_name,
                category=category,
                description=description,
                tags=tuple(tags),
                mime_type=mime_type,
                byte_size=stored.byte_size,
                checksum_sha256=stored.checksum_sha256,
                storage_provider=provider_id,
                storage_key=stored.storage_key,
            )
            return project.add_asset(asset)
        except Exception:
            self._cleanup_failed_asset_write(storage, stored)
            raise

    def open_asset(self, project: CreativeProject, storage, asset_id: str):
        provider_id = self._require_asset_storage(storage)
        asset = self._find_asset(project, asset_id)
        if asset.storage_provider is None or asset.storage_key is None:
            raise AssetStorageNotFoundError("asset has no stored binary object")
        if asset.storage_provider != provider_id:
            raise AssetStorageError("asset belongs to a different storage provider")
        return storage.open(asset.storage_key)

    def replace_asset_content(
        self,
        project: CreativeProject,
        storage,
        asset_id: str,
        source,
    ):
        provider_id = self._require_asset_storage(storage)
        previous = self._find_asset(project, asset_id)
        stored = storage.put(source)
        if not isinstance(stored, StoredAsset):
            raise TypeError("storage.put must return a StoredAsset")
        try:
            updated = MediaAsset(
                asset_id=previous.asset_id,
                display_name=previous.display_name,
                category=previous.category,
                description=previous.description,
                tags=previous.tags,
                mime_type=previous.mime_type,
                byte_size=stored.byte_size,
                checksum_sha256=stored.checksum_sha256,
                storage_provider=provider_id,
                storage_key=stored.storage_key,
            )
            project.replace_asset_record(updated)
        except Exception:
            self._cleanup_failed_asset_write(storage, stored)
            raise
        return updated, previous

    def delete_asset(self, project: CreativeProject, storage, asset_id: str):
        provider_id = self._require_asset_storage(storage)
        asset = self._find_asset(project, asset_id)
        if any(item.asset_id == asset_id for item in project.asset_associations):
            raise ValueError("asset must be unassociated before deletion")
        if any(
            clip.asset_id == asset_id
            for sequence in project.sequences
            for track in sequence.tracks
            for clip in track.clips
        ):
            raise ValueError("asset must be detached from timeline clips before deletion")
        if asset.storage_provider is None or asset.storage_key is None:
            project.remove_asset_record(asset_id)
            return False
        if asset.storage_provider != provider_id:
            raise AssetStorageError("asset belongs to a different storage provider")
        if any(
            other.asset_id != asset_id
            and other.storage_provider == asset.storage_provider
            and other.storage_key == asset.storage_key
            for other in project.assets
        ):
            raise ValueError("stored object is shared by another project asset")
        if not storage.delete(asset.storage_key):
            raise AssetStorageNotFoundError("asset binary object was not found")
        project.remove_asset_record(asset_id)
        return True

    def delete_unreferenced_storage_object(
        self,
        project: CreativeProject,
        storage,
        storage_key: str,
    ):
        provider_id = self._require_asset_storage(storage)
        if any(
            asset.storage_provider == provider_id and asset.storage_key == storage_key
            for asset in project.assets
        ):
            raise ValueError("stored object is still referenced by a project asset")
        return storage.delete(storage_key)


    def validate_timeline(self, project: CreativeProject):
        return _validate_timeline(project)

    def create_sequence(
        self,
        project: CreativeProject,
        name: str,
        frame_rate_numerator: int,
        frame_rate_denominator: int = 1,
    ):
        return project.add_sequence(EditSequence(
            name=name,
            frame_rate_numerator=frame_rate_numerator,
            frame_rate_denominator=frame_rate_denominator,
        ))

    def add_timeline_track(
        self,
        project: CreativeProject,
        sequence_id: str,
        name: str,
        track_type,
    ):
        return project.add_track(
            sequence_id,
            TimelineTrack(name=name, track_type=track_type),
        )

    def insert_timeline_clip(
        self,
        project: CreativeProject,
        sequence_id: str,
        track_id: str,
        asset_id: str,
        timeline_start: TimelineTime,
        source_in: TimelineTime,
        source_out: TimelineTime,
        *,
        clip_id=None,
    ):
        values = {
            "asset_id": asset_id,
            "timeline_start": timeline_start,
            "source_in": source_in,
            "source_out": source_out,
        }
        if clip_id is not None:
            values["clip_id"] = clip_id
        return project.insert_clip(
            sequence_id,
            track_id,
            TimelineClip(**values),
        )

    def move_timeline_clip(
        self,
        project: CreativeProject,
        sequence_id: str,
        track_id: str,
        clip_id: str,
        timeline_start: TimelineTime,
    ):
        return project.move_clip(sequence_id, track_id, clip_id, timeline_start)

    def trim_timeline_clip(
        self,
        project: CreativeProject,
        sequence_id: str,
        track_id: str,
        clip_id: str,
        source_in: TimelineTime,
        source_out: TimelineTime,
    ):
        return project.trim_clip(
            sequence_id, track_id, clip_id, source_in, source_out
        )

    def remove_timeline_clip(
        self,
        project: CreativeProject,
        sequence_id: str,
        track_id: str,
        clip_id: str,
    ):
        return project.remove_clip(sequence_id, track_id, clip_id)

    def remove_timeline_track(
        self,
        project: CreativeProject,
        sequence_id: str,
        track_id: str,
    ):
        return project.remove_track(sequence_id, track_id)

    def remove_sequence(self, project: CreativeProject, sequence_id: str):
        return project.remove_sequence(sequence_id)

    def add_asset(
        self,
        project: CreativeProject,
        display_name: str,
        category,
        *,
        description="",
        tags=(),
        mime_type=None,
        byte_size=None,
        checksum_sha256=None,
        storage_provider=None,
        storage_key=None,
    ):
        asset = MediaAsset(
            display_name=display_name,
            category=category,
            description=description,
            tags=tuple(tags),
            mime_type=mime_type,
            byte_size=byte_size,
            checksum_sha256=checksum_sha256,
            storage_provider=storage_provider,
            storage_key=storage_key,
        )
        return project.add_asset(asset)

    def associate_asset(
        self,
        project: CreativeProject,
        asset_id: str,
        target_type,
        target_id: str,
        *,
        purpose="",
    ):
        association = AssetAssociation(
            asset_id=asset_id,
            target_type=target_type,
            target_id=target_id,
            purpose=purpose,
        )
        return project.add_asset_association(association)

    def remove_asset_association(self, project: CreativeProject, association_id: str):
        return project.remove_asset_association(association_id)

    def remove_asset_record(self, project: CreativeProject, asset_id: str):
        return project.remove_asset_record(asset_id)

    def validate_assets(self, project: CreativeProject):
        return _validate_assets(project)

    def validate_scene_breakdown(self, project: CreativeProject):
        return _validate_scene_breakdown(project)

    def validate_continuity(self, project: CreativeProject):
        return _validate_continuity(project)

    def add_continuity_fact(
        self,
        project: CreativeProject,
        character_id: str,
        scene_id: str,
        key: str,
        value: str,
        story_order: int,
    ):
        fact = CharacterContinuityFact(
            character_id=character_id,
            scene_id=scene_id,
            key=key,
            value=value,
            story_order=story_order,
        )
        return project.add_continuity_fact(fact)

    def add_location(self, project: CreativeProject, name: str, description=""):
        return project.add_location(Location(name=name, description=description))

    def add_scene(
        self,
        project: CreativeProject,
        heading: str,
        content: str,
        *,
        location_id=None,
        character_ids=(),
        elements=(),
        beats=(),
        shots=(),
    ):
        scene = Scene(
            heading=heading,
            content=content,
            location_id=location_id,
            character_ids=tuple(character_ids),
            elements=tuple(elements),
            beats=tuple(beats),
            shots=tuple(shots),
        )
        return project.add_scene(scene)

    def draft_scene(
        self,
        project: CreativeProject,
        brief: str,
        *,
        heading="Draft Scene",
        location_id=None,
        character_ids=(),
    ):
        if self.ai is None:
            from ..exceptions import ProviderNotConfiguredError

            raise ProviderNotConfiguredError("Creative requires an AI service")
        character_names = ", ".join(item.name for item in project.characters)
        location_names = ", ".join(item.name for item in project.locations)
        prompt = (
            f"Project: {project.title}\n"
            f"Format: {project.format}\n"
            f"Characters: {character_names or 'Not specified'}\n"
            f"Locations: {location_names or 'Not specified'}\n"
            f"Scene brief: {brief}"
        )
        response = self.ai.generate_text(
            prompt,
            system_prompt=(
                "You are a professional creative development assistant. "
                "Return a coherent scene draft suitable for the requested project format."
            ),
            metadata={"project_id": project.project_id, "project_format": project.format},
        )
        scene = Scene(
            heading=heading,
            content=response.text,
            location_id=location_id,
            character_ids=tuple(character_ids),
            metadata={"provider": response.provider, "model": response.model},
        )
        return project.add_scene(scene)

    def save_project(self, project: CreativeProject, *, indent=2):
        return project_to_json(project, indent=indent)

    def load_project(self, document: str):
        return project_from_json(document)

    def export_screenplay(self, project: CreativeProject):
        return export_fountain(project)
