from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, Dict, List, Optional, Tuple
from uuid import uuid4


@dataclass(frozen=True)
class Character:
    name: str
    description: str = ""
    character_id: str = field(default_factory=lambda: str(uuid4()))

    def __post_init__(self):
        if not self.name or not self.name.strip():
            raise ValueError("character name must not be empty")


@dataclass(frozen=True)
class Location:
    name: str
    description: str = ""
    location_id: str = field(default_factory=lambda: str(uuid4()))

    def __post_init__(self):
        if not self.name or not self.name.strip():
            raise ValueError("location name must not be empty")


@dataclass(frozen=True)
class Scene:
    heading: str
    content: str
    scene_id: str = field(default_factory=lambda: str(uuid4()))
    location_id: Optional[str] = None
    character_ids: Tuple[str, ...] = ()
    metadata: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        if not self.heading or not self.heading.strip():
            raise ValueError("scene heading must not be empty")
        if not self.content or not self.content.strip():
            raise ValueError("scene content must not be empty")
        object.__setattr__(self, "character_ids", tuple(self.character_ids))
        object.__setattr__(self, "metadata", MappingProxyType(dict(self.metadata)))


@dataclass
class CreativeProject:
    title: str
    format: str = "screenplay"
    scenes: List[Scene] = field(default_factory=list)
    characters: List[Character] = field(default_factory=list)
    locations: List[Location] = field(default_factory=list)
    project_id: str = field(default_factory=lambda: str(uuid4()))

    def __post_init__(self):
        if not self.title or not self.title.strip():
            raise ValueError("project title must not be empty")
        if not self.format or not self.format.strip():
            raise ValueError("project format must not be empty")

    def add_character(self, character: Character):
        if not isinstance(character, Character):
            raise TypeError("character must be a Character instance")
        if any(item.character_id == character.character_id for item in self.characters):
            raise ValueError("character is already part of this project")
        self.characters.append(character)
        return character

    def add_location(self, location: Location):
        if not isinstance(location, Location):
            raise TypeError("location must be a Location instance")
        if any(item.location_id == location.location_id for item in self.locations):
            raise ValueError("location is already part of this project")
        self.locations.append(location)
        return location

    def add_scene(self, scene: Scene):
        if not isinstance(scene, Scene):
            raise TypeError("scene must be a Scene instance")
        location_ids = {item.location_id for item in self.locations}
        character_ids = {item.character_id for item in self.characters}
        if scene.location_id and scene.location_id not in location_ids:
            raise ValueError("scene location must belong to this project")
        if not set(scene.character_ids).issubset(character_ids):
            raise ValueError("scene characters must belong to this project")
        self.scenes.append(scene)
        return scene
