from dataclasses import dataclass, field
from enum import Enum
from types import MappingProxyType
from typing import Any, Dict, List, Optional, Tuple
from uuid import uuid4


class ScreenplayElementType(str, Enum):
    ACTION = "action"
    CHARACTER = "character"
    DIALOGUE = "dialogue"
    PARENTHETICAL = "parenthetical"
    TRANSITION = "transition"


@dataclass(frozen=True)
class ScreenplayElement:
    kind: ScreenplayElementType
    text: str = ""
    character_id: Optional[str] = None

    def __post_init__(self):
        try:
            kind = (
                self.kind
                if isinstance(self.kind, ScreenplayElementType)
                else ScreenplayElementType(self.kind)
            )
        except (TypeError, ValueError) as exc:
            raise ValueError("unsupported screenplay element kind") from exc
        if not isinstance(self.text, str):
            raise TypeError("screenplay element text must be a string")
        if self.character_id is not None:
            if not isinstance(self.character_id, str) or not self.character_id.strip():
                raise ValueError("character_id must be a non-empty string or None")
            if kind is not ScreenplayElementType.CHARACTER:
                raise ValueError("character_id is only valid on character cue elements")
        if not self.text.strip() and not (
            kind is ScreenplayElementType.CHARACTER and self.character_id is not None
        ):
            raise ValueError("screenplay element text must not be empty")
        object.__setattr__(self, "kind", kind)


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
    elements: Tuple[ScreenplayElement, ...] = ()

    def __post_init__(self):
        if not self.heading or not self.heading.strip():
            raise ValueError("scene heading must not be empty")
        if not self.content or not self.content.strip():
            raise ValueError("scene content must not be empty")
        elements = tuple(self.elements)
        if any(not isinstance(item, ScreenplayElement) for item in elements):
            raise TypeError("scene elements must contain ScreenplayElement instances")
        object.__setattr__(self, "character_ids", tuple(self.character_ids))
        object.__setattr__(self, "metadata", MappingProxyType(dict(self.metadata)))
        object.__setattr__(self, "elements", elements)



class RelationshipType(str, Enum):
    FAMILY = "family"
    ROMANTIC = "romantic"
    FRIENDSHIP = "friendship"
    PROFESSIONAL = "professional"
    ADVERSARIAL = "adversarial"
    OTHER = "other"


class RelationshipDirectionality(str, Enum):
    DIRECTED = "directed"
    MUTUAL = "mutual"


@dataclass(frozen=True)
class CharacterRelationship:
    source_character_id: str
    target_character_id: str
    relationship_type: RelationshipType
    label: str
    description: str = ""
    directionality: RelationshipDirectionality = RelationshipDirectionality.DIRECTED
    relationship_id: str = field(default_factory=lambda: str(uuid4()))

    def __post_init__(self):
        for name, value in (
            ("source_character_id", self.source_character_id),
            ("target_character_id", self.target_character_id),
            ("relationship_id", self.relationship_id),
        ):
            if not isinstance(value, str) or not value.strip():
                raise ValueError("{} must be a non-empty string".format(name))
        if self.source_character_id == self.target_character_id:
            raise ValueError("a character cannot have a relationship with itself")
        try:
            relationship_type = (
                self.relationship_type
                if isinstance(self.relationship_type, RelationshipType)
                else RelationshipType(self.relationship_type)
            )
        except (TypeError, ValueError) as exc:
            raise ValueError("unsupported character relationship type") from exc
        try:
            directionality = (
                self.directionality
                if isinstance(self.directionality, RelationshipDirectionality)
                else RelationshipDirectionality(self.directionality)
            )
        except (TypeError, ValueError) as exc:
            raise ValueError("relationship directionality must be directed or mutual") from exc
        if not isinstance(self.label, str) or not self.label.strip():
            raise ValueError("relationship label must not be empty")
        if not isinstance(self.description, str):
            raise TypeError("relationship description must be a string")
        object.__setattr__(self, "relationship_type", relationship_type)
        object.__setattr__(self, "directionality", directionality)



@dataclass(frozen=True)
class CharacterContinuityFact:
    character_id: str
    scene_id: str
    key: str
    value: str
    story_order: int
    fact_id: str = field(default_factory=lambda: str(uuid4()))

    def __post_init__(self):
        for name, value in (
            ("character_id", self.character_id),
            ("scene_id", self.scene_id),
            ("key", self.key),
            ("value", self.value),
            ("fact_id", self.fact_id),
        ):
            if not isinstance(value, str) or not value.strip():
                raise ValueError("{} must be a non-empty string".format(name))
        if (
            isinstance(self.story_order, bool)
            or not isinstance(self.story_order, int)
            or self.story_order < 0
        ):
            raise ValueError("story_order must be a non-negative integer")


@dataclass
class CreativeProject:
    title: str
    format: str = "screenplay"
    scenes: List[Scene] = field(default_factory=list)
    characters: List[Character] = field(default_factory=list)
    locations: List[Location] = field(default_factory=list)
    project_id: str = field(default_factory=lambda: str(uuid4()))
    relationships: List[CharacterRelationship] = field(default_factory=list)
    continuity_facts: List[CharacterContinuityFact] = field(default_factory=list)

    def __post_init__(self):
        if not self.title or not self.title.strip():
            raise ValueError("project title must not be empty")
        if not self.format or not self.format.strip():
            raise ValueError("project format must not be empty")
        relationships = tuple(self.relationships)
        continuity_facts = tuple(self.continuity_facts)
        self.relationships = []
        self.continuity_facts = []
        for relationship in relationships:
            self.add_relationship(relationship)
        for fact in continuity_facts:
            self.add_continuity_fact(fact)

    def add_character(self, character: Character):
        if not isinstance(character, Character):
            raise TypeError("character must be a Character instance")
        if any(item.character_id == character.character_id for item in self.characters):
            raise ValueError("character is already part of this project")
        self.characters.append(character)
        return character


    def add_relationship(self, relationship: CharacterRelationship):
        if not isinstance(relationship, CharacterRelationship):
            raise TypeError("relationship must be a CharacterRelationship instance")
        character_ids = {item.character_id for item in self.characters}
        if (
            relationship.source_character_id not in character_ids
            or relationship.target_character_id not in character_ids
        ):
            raise ValueError("relationship characters must belong to this project")
        if any(
            item.relationship_id == relationship.relationship_id
            for item in self.relationships
        ):
            raise ValueError("relationship is already part of this project")

        for existing in self.relationships:
            if (
                existing.relationship_type is not relationship.relationship_type
                or existing.label != relationship.label
                or existing.directionality is not relationship.directionality
            ):
                continue
            if relationship.directionality is RelationshipDirectionality.MUTUAL:
                same_pair = {
                    existing.source_character_id,
                    existing.target_character_id,
                } == {
                    relationship.source_character_id,
                    relationship.target_character_id,
                }
            else:
                same_pair = (
                    existing.source_character_id == relationship.source_character_id
                    and existing.target_character_id == relationship.target_character_id
                )
            if same_pair:
                raise ValueError("duplicate character relationship")
        self.relationships.append(relationship)
        return relationship

    def add_location(self, location: Location):
        if not isinstance(location, Location):
            raise TypeError("location must be a Location instance")
        if any(item.location_id == location.location_id for item in self.locations):
            raise ValueError("location is already part of this project")
        self.locations.append(location)
        return location


    def add_continuity_fact(self, fact: CharacterContinuityFact):
        if not isinstance(fact, CharacterContinuityFact):
            raise TypeError("fact must be a CharacterContinuityFact instance")
        character_ids = {item.character_id for item in self.characters}
        scene_ids = {item.scene_id for item in self.scenes}
        if fact.character_id not in character_ids:
            raise ValueError("continuity fact character must belong to this project")
        if fact.scene_id not in scene_ids:
            raise ValueError("continuity fact scene must belong to this project")
        if any(item.fact_id == fact.fact_id for item in self.continuity_facts):
            raise ValueError("continuity fact is already part of this project")
        self.continuity_facts.append(fact)
        return fact

    def add_scene(self, scene: Scene):
        if not isinstance(scene, Scene):
            raise TypeError("scene must be a Scene instance")
        location_ids = {item.location_id for item in self.locations}
        character_ids = {item.character_id for item in self.characters}
        if scene.location_id and scene.location_id not in location_ids:
            raise ValueError("scene location must belong to this project")
        if not set(scene.character_ids).issubset(character_ids):
            raise ValueError("scene characters must belong to this project")
        for element in scene.elements:
            if (
                element.character_id is not None
                and element.character_id not in character_ids
            ):
                raise ValueError("screenplay character cue must reference a project character")
        self.scenes.append(scene)
        return scene
