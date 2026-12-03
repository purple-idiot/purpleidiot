import json

from .models import (
    AssetAssociation,
    AssetTargetType,
    Character,
    CharacterRelationship,
    CharacterContinuityFact,
    EditSequence,
    CreativeProject,
    Location,
    MediaAsset,
    MediaAssetCategory,
    TimelineClip,
    TimelineTime,
    TimelineTrack,
    TimelineTrackType,
    Scene,
    SceneBeat,
    Shot,
    ShotType,
    StoryboardPanel,
    ScreenplayElement,
    ScreenplayElementType,
)

_SCHEMA_VERSION = 9
_SUPPORTED_SCHEMA_VERSIONS = (1, 2, 3, 4, 5, 6, 7, 8, 9)


def project_to_dict(project):
    if not isinstance(project, CreativeProject):
        raise TypeError("project must be a CreativeProject instance")
    return {
        "schema_version": _SCHEMA_VERSION,
        "project": {
            "project_id": project.project_id,
            "title": project.title,
            "format": project.format,
            "characters": [
                {"character_id": item.character_id, "name": item.name, "description": item.description, "appearance": item.appearance, "personality": item.personality, "background": item.background, "role": item.role, "behaviour": item.behaviour}
                for item in project.characters
            ],
            "relationships": [
                {
                    "relationship_id": item.relationship_id,
                    "source_character_id": item.source_character_id,
                    "target_character_id": item.target_character_id,
                    "relationship_type": item.relationship_type.value,
                    "label": item.label,
                    "description": item.description,
                    "directionality": item.directionality.value,
                }
                for item in project.relationships
            ],
            "continuity_facts": [
                {
                    "fact_id": item.fact_id,
                    "character_id": item.character_id,
                    "scene_id": item.scene_id,
                    "key": item.key,
                    "value": item.value,
                    "story_order": item.story_order,
                }
                for item in project.continuity_facts
            ],
            "assets": [
                {
                    "asset_id": item.asset_id,
                    "display_name": item.display_name,
                    "category": item.category.value,
                    "description": item.description,
                    "tags": list(item.tags),
                    "mime_type": item.mime_type,
                    "byte_size": item.byte_size,
                    "checksum_sha256": item.checksum_sha256,
                    "storage_provider": item.storage_provider,
                    "storage_key": item.storage_key,
                }
                for item in project.assets
            ],
            "asset_associations": [
                {
                    "association_id": item.association_id,
                    "asset_id": item.asset_id,
                    "target_type": item.target_type.value,
                    "target_id": item.target_id,
                    "purpose": item.purpose,
                }
                for item in project.asset_associations
            ],
            "sequences": [
                {
                    "sequence_id": sequence.sequence_id,
                    "name": sequence.name,
                    "frame_rate_numerator": sequence.frame_rate_numerator,
                    "frame_rate_denominator": sequence.frame_rate_denominator,
                    "tracks": [
                        {
                            "track_id": track.track_id,
                            "name": track.name,
                            "track_type": track.track_type.value,
                            "gain_db": track.gain_db,
                            "pan": track.pan,
                            "muted": track.muted,
                            "clips": [
                                {
                                    "clip_id": clip.clip_id,
                                    "asset_id": clip.asset_id,
                                    "timeline_start": {
                                        "numerator": clip.timeline_start.numerator,
                                        "denominator": clip.timeline_start.denominator,
                                    },
                                    "source_in": {
                                        "numerator": clip.source_in.numerator,
                                        "denominator": clip.source_in.denominator,
                                    },
                                    "source_out": {
                                        "numerator": clip.source_out.numerator,
                                        "denominator": clip.source_out.denominator,
                                    },
                                    "gain_db": clip.gain_db,
                                    "pan": clip.pan,
                                    "fade_in": None if clip.fade_in is None else {
                                        "numerator": clip.fade_in.numerator,
                                        "denominator": clip.fade_in.denominator,
                                    },
                                    "fade_out": None if clip.fade_out is None else {
                                        "numerator": clip.fade_out.numerator,
                                        "denominator": clip.fade_out.denominator,
                                    },
                                }
                                for clip in track.clips
                            ],
                        }
                        for track in sequence.tracks
                    ],
                }
                for sequence in project.sequences
            ],
            "locations": [
                {"location_id": item.location_id, "name": item.name, "description": item.description}
                for item in project.locations
            ],
            "scenes": [
                {
                    "scene_id": item.scene_id,
                    "heading": item.heading,
                    "content": item.content,
                    "location_id": item.location_id,
                    "character_ids": list(item.character_ids),
                    "metadata": dict(item.metadata),
                    "elements": [
                        {
                            "kind": element.kind.value,
                            "text": element.text,
                            "character_id": element.character_id,
                        }
                        for element in item.elements
                    ],
                    "beats": [
                        {
                            "beat_id": beat.beat_id,
                            "description": beat.description,
                            "purpose": beat.purpose,
                            "character_ids": list(beat.character_ids),
                        }
                        for beat in item.beats
                    ],
                    "shots": [
                        {
                            "shot_id": shot.shot_id,
                            "shot_type": shot.shot_type.value,
                            "description": shot.description,
                            "framing": shot.framing,
                            "camera_angle": shot.camera_angle,
                            "camera_movement": shot.camera_movement,
                            "beat_id": shot.beat_id,
                            "storyboard_panels": [
                                {
                                    "panel_id": panel.panel_id,
                                    "visual_description": panel.visual_description,
                                    "notes": panel.notes,
                                }
                                for panel in shot.storyboard_panels
                            ],
                        }
                        for shot in item.shots
                    ],
                }
                for item in project.scenes
            ],
        },
    }


def project_from_dict(data):
    if not isinstance(data, dict):
        raise ValueError("unsupported Creative project document")
    schema_version = data.get("schema_version")
    if (
        isinstance(schema_version, bool)
        or not isinstance(schema_version, int)
        or schema_version not in _SUPPORTED_SCHEMA_VERSIONS
    ):
        raise ValueError("unsupported Creative project document")
    payload = data.get("project")
    if not isinstance(payload, dict):
        raise ValueError("project document must contain a project object")
    required = ("project_id", "title", "format", "characters", "locations", "scenes")
    if any(key not in payload for key in required):
        raise ValueError("project document is missing required fields")
    if any(
        not isinstance(payload[key], list)
        for key in ("characters", "locations", "scenes")
    ):
        raise ValueError("project characters, locations, and scenes must be arrays")

    project = CreativeProject(
        project_id=payload["project_id"],
        title=payload["title"],
        format=payload["format"],
    )
    for item in payload["characters"]:
        project.add_character(Character(
            character_id=item["character_id"],
            name=item["name"],
            description=item.get("description", ""),
            appearance=item.get("appearance", ""),
            personality=item.get("personality", ""),
            background=item.get("background", ""),
            role=item.get("role", ""),
            behaviour=item.get("behaviour", ""),
        ))

    if schema_version >= 3:
        raw_relationships = payload.get("relationships")
        if not isinstance(raw_relationships, list):
            raise ValueError("version-3 projects must contain a relationships array")
        for item in raw_relationships:
            if not isinstance(item, dict):
                raise ValueError("character relationships must be objects")
            project.add_relationship(CharacterRelationship(
                relationship_id=item["relationship_id"],
                source_character_id=item["source_character_id"],
                target_character_id=item["target_character_id"],
                relationship_type=item["relationship_type"],
                label=item["label"],
                description=item.get("description", ""),
                directionality=item.get("directionality", "directed"),
            ))
    for item in payload["locations"]:
        project.add_location(Location(
            location_id=item["location_id"],
            name=item["name"],
            description=item.get("description", ""),
        ))
    for item in payload["scenes"]:
        elements = ()
        if schema_version >= 2:
            raw_elements = item.get("elements")
            if not isinstance(raw_elements, list):
                raise ValueError("version-2 scenes must contain an elements array")
            parsed_elements = []
            for raw_element in raw_elements:
                if not isinstance(raw_element, dict) or "kind" not in raw_element:
                    raise ValueError("screenplay elements must be objects with a kind")
                parsed_elements.append(ScreenplayElement(
                    kind=raw_element["kind"],
                    text=raw_element.get("text", ""),
                    character_id=raw_element.get("character_id"),
                ))
            elements = tuple(parsed_elements)
        beats = ()
        shots = ()
        if schema_version >= 5:
            raw_beats = item.get("beats")
            raw_shots = item.get("shots")
            if not isinstance(raw_beats, list) or not isinstance(raw_shots, list):
                raise ValueError("version-5 scenes must contain beats and shots arrays")
            parsed_beats = []
            for raw_beat in raw_beats:
                if not isinstance(raw_beat, dict):
                    raise ValueError("scene beats must be objects")
                parsed_beats.append(SceneBeat(
                    beat_id=raw_beat["beat_id"],
                    description=raw_beat["description"],
                    purpose=raw_beat.get("purpose", ""),
                    character_ids=tuple(raw_beat.get("character_ids", ())),
                ))
            parsed_shots = []
            for raw_shot in raw_shots:
                if not isinstance(raw_shot, dict):
                    raise ValueError("scene shots must be objects")
                raw_panels = raw_shot.get("storyboard_panels")
                if not isinstance(raw_panels, list):
                    raise ValueError("shots must contain a storyboard_panels array")
                panels = []
                for raw_panel in raw_panels:
                    if not isinstance(raw_panel, dict):
                        raise ValueError("storyboard panels must be objects")
                    panels.append(StoryboardPanel(
                        panel_id=raw_panel["panel_id"],
                        visual_description=raw_panel["visual_description"],
                        notes=raw_panel.get("notes", ""),
                    ))
                parsed_shots.append(Shot(
                    shot_id=raw_shot["shot_id"],
                    shot_type=raw_shot["shot_type"],
                    description=raw_shot["description"],
                    framing=raw_shot.get("framing", ""),
                    camera_angle=raw_shot.get("camera_angle", ""),
                    camera_movement=raw_shot.get("camera_movement", ""),
                    beat_id=raw_shot.get("beat_id"),
                    storyboard_panels=tuple(panels),
                ))
            beats = tuple(parsed_beats)
            shots = tuple(parsed_shots)
        project.add_scene(Scene(
            scene_id=item["scene_id"],
            heading=item["heading"],
            content=item["content"],
            location_id=item.get("location_id"),
            character_ids=tuple(item.get("character_ids", ())),
            metadata=item.get("metadata", {}),
            elements=elements,
            beats=beats,
            shots=shots,
        ))

    if schema_version >= 4:
        raw_facts = payload.get("continuity_facts")
        if not isinstance(raw_facts, list):
            raise ValueError("version-4 projects must contain a continuity_facts array")
        for item in raw_facts:
            if not isinstance(item, dict):
                raise ValueError("continuity facts must be objects")
            project.add_continuity_fact(CharacterContinuityFact(
                fact_id=item["fact_id"],
                character_id=item["character_id"],
                scene_id=item["scene_id"],
                key=item["key"],
                value=item["value"],
                story_order=item["story_order"],
            ))

    if schema_version >= 6:
        raw_assets = payload.get("assets")
        raw_associations = payload.get("asset_associations")
        if not isinstance(raw_assets, list) or not isinstance(raw_associations, list):
            raise ValueError("version-6 projects must contain assets and asset_associations arrays")
        for item in raw_assets:
            if not isinstance(item, dict):
                raise ValueError("media assets must be objects")
            project.add_asset(MediaAsset(
                asset_id=item["asset_id"],
                display_name=item["display_name"],
                category=item["category"],
                description=item.get("description", ""),
                tags=tuple(item.get("tags", ())),
                mime_type=item.get("mime_type"),
                byte_size=item.get("byte_size"),
                checksum_sha256=item.get("checksum_sha256"),
                storage_provider=item.get("storage_provider"),
                storage_key=item.get("storage_key"),
            ))
        for item in raw_associations:
            if not isinstance(item, dict):
                raise ValueError("asset associations must be objects")
            project.add_asset_association(AssetAssociation(
                association_id=item["association_id"],
                asset_id=item["asset_id"],
                target_type=item["target_type"],
                target_id=item["target_id"],
                purpose=item.get("purpose", ""),
            ))

    if schema_version >= 7:
        raw_sequences = payload.get("sequences")
        if not isinstance(raw_sequences, list):
            raise ValueError("version-7 projects must contain a sequences array")
        for sequence_data in raw_sequences:
            if not isinstance(sequence_data, dict):
                raise ValueError("sequences must be objects")
            raw_tracks = sequence_data.get("tracks")
            if not isinstance(raw_tracks, list):
                raise ValueError("sequence tracks must be arrays")
            tracks = []
            for track_data in raw_tracks:
                if not isinstance(track_data, dict):
                    raise ValueError("timeline tracks must be objects")
                raw_clips = track_data.get("clips")
                if not isinstance(raw_clips, list):
                    raise ValueError("timeline track clips must be arrays")
                clips = []
                for clip_data in raw_clips:
                    if not isinstance(clip_data, dict):
                        raise ValueError("timeline clips must be objects")
                    times = {}
                    for field_name in ("timeline_start", "source_in", "source_out"):
                        time_data = clip_data.get(field_name)
                        if not isinstance(time_data, dict):
                            raise ValueError("timeline clip times must be objects")
                        times[field_name] = TimelineTime(
                            numerator=time_data["numerator"],
                            denominator=time_data["denominator"],
                        )
                    clips.append(TimelineClip(
                        clip_id=clip_data["clip_id"],
                        asset_id=clip_data["asset_id"],
                        timeline_start=times["timeline_start"],
                        source_in=times["source_in"],
                        source_out=times["source_out"],
                        gain_db=clip_data.get("gain_db", 0.0),
                        pan=clip_data.get("pan", 0.0),
                        fade_in=None if clip_data.get("fade_in") is None else TimelineTime(
                            numerator=clip_data["fade_in"]["numerator"],
                            denominator=clip_data["fade_in"]["denominator"],
                        ),
                        fade_out=None if clip_data.get("fade_out") is None else TimelineTime(
                            numerator=clip_data["fade_out"]["numerator"],
                            denominator=clip_data["fade_out"]["denominator"],
                        ),
                    ))
                tracks.append(TimelineTrack(
                    track_id=track_data["track_id"],
                    name=track_data["name"],
                    track_type=track_data["track_type"],
                    clips=tuple(clips),
                    gain_db=track_data.get("gain_db", 0.0),
                    pan=track_data.get("pan", 0.0),
                    muted=track_data.get("muted", False),
                ))
            project.add_sequence(EditSequence(
                sequence_id=sequence_data["sequence_id"],
                name=sequence_data["name"],
                frame_rate_numerator=sequence_data["frame_rate_numerator"],
                frame_rate_denominator=sequence_data["frame_rate_denominator"],
                tracks=tuple(tracks),
            ))
    return project


def project_to_json(project, *, indent=2):
    return json.dumps(project_to_dict(project), ensure_ascii=False, indent=indent)


def project_from_json(document):
    try:
        data = json.loads(document)
    except (TypeError, ValueError) as exc:
        raise ValueError("invalid Creative project JSON") from exc
    return project_from_dict(data)


def _format_fountain_elements(project, scene):
    characters = {
        character.character_id: character
        for character in project.characters
    }
    parts = []
    previous_kind = None
    inline_kinds = (
        ScreenplayElementType.CHARACTER,
        ScreenplayElementType.PARENTHETICAL,
        ScreenplayElementType.DIALOGUE,
    )

    for element in scene.elements:
        if element.kind is ScreenplayElementType.ACTION:
            rendered = element.text
        elif element.kind is ScreenplayElementType.CHARACTER:
            cue = element.text.strip()
            if not cue and element.character_id is not None:
                character = characters.get(element.character_id)
                if character is None:
                    raise ValueError(
                        "screenplay character cue must reference a project character"
                    )
                cue = character.name
            rendered = cue.upper()
        elif element.kind is ScreenplayElementType.DIALOGUE:
            rendered = element.text
        elif element.kind is ScreenplayElementType.PARENTHETICAL:
            parenthetical = element.text.strip()
            if not (parenthetical.startswith("(") and parenthetical.endswith(")")):
                parenthetical = "(" + parenthetical + ")"
            rendered = parenthetical
        elif element.kind is ScreenplayElementType.TRANSITION:
            transition = element.text.strip().upper()
            if transition.startswith(">"):
                transition = transition[1:].strip()
            rendered = "> " + transition
        else:
            raise ValueError("unsupported screenplay element kind")

        if not parts:
            separator = ""
        elif (
            element.kind in inline_kinds
            and previous_kind in inline_kinds
        ):
            separator = "\n"
        else:
            separator = "\n\n"
        parts.append(separator + rendered)
        previous_kind = element.kind

    return "".join(parts)


def export_fountain(project):
    if not isinstance(project, CreativeProject):
        raise TypeError("project must be a CreativeProject instance")
    sections = [project.title.upper(), ""]
    for scene in project.scenes:
        sections.append(scene.heading.upper())
        if scene.elements:
            sections.extend(("", _format_fountain_elements(project, scene)))
        else:
            sections.append(scene.content.strip())
        sections.append("")
    return "\n".join(sections).rstrip() + "\n"
