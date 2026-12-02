import json

from .models import Character, CreativeProject, Location, Scene, ScreenplayElement

_SCHEMA_VERSION = 2
_SUPPORTED_SCHEMA_VERSIONS = (1, 2)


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
    for item in payload["locations"]:
        project.add_location(Location(
            location_id=item["location_id"],
            name=item["name"],
            description=item.get("description", ""),
        ))
    for item in payload["scenes"]:
        elements = ()
        if schema_version == 2:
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
    return project


def project_to_json(project, *, indent=2):
    return json.dumps(project_to_dict(project), ensure_ascii=False, indent=indent)


def project_from_json(document):
    try:
        data = json.loads(document)
    except (TypeError, ValueError) as exc:
        raise ValueError("invalid Creative project JSON") from exc
    return project_from_dict(data)


def export_fountain(project):
    if not isinstance(project, CreativeProject):
        raise TypeError("project must be a CreativeProject instance")
    sections = [project.title.upper(), ""]
    for scene in project.scenes:
        sections.extend((scene.heading.upper(), scene.content.strip(), ""))
    return "\n".join(sections).rstrip() + "\n"
