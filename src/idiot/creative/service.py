from .continuity import validate_continuity as _validate_continuity
from .scene_breakdown import validate_scene_breakdown as _validate_scene_breakdown
from .models import (
    AssetAssociation,
    AssetTargetType,
    Character,
    CharacterContinuityFact,
    CharacterRelationship,
    CreativeProject,
    Location,
    MediaAsset,
    Scene,
)
from .serialization import export_fountain, project_from_json, project_to_json
from .assets import validate_assets as _validate_assets


class CreativeService:
    def __init__(self, ai_service=None):
        self.ai = ai_service

    def create_project(self, title: str, *, format="screenplay"):
        return CreativeProject(title=title, format=format)

    def add_character(self, project: CreativeProject, name: str, description=""):
        return project.add_character(Character(name=name, description=description))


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
