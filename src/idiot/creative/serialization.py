import json

from .models import (
    Character,
    CharacterRelationship,
    CharacterContinuityFact,
    CreativeProject,
    Location,
    Scene,
    ScreenplayElement,
    ScreenplayElementType,
)

_SCHEMA_VERSION = 4
_SUPPORTED_SCHEMA_VERSIONS = (1, 2, 3, 4)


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
                {"character_id": item.character_id, "name": item.name, "description": item.description}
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
        project.add_scene(Scene(
            scene_id=item["scene_id"],
            heading=item["heading"],
            content=item["content"],
            location_id=item.get("location_id"),
            character_ids=tuple(item.get("character_ids", ())),
            metadata=item.get("metadata", {}),
            elements=elements,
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
