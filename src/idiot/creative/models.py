from dataclasses import dataclass, field
from enum import Enum
from fractions import Fraction
from math import gcd, isfinite
from types import MappingProxyType
from typing import Any, Dict, List, Optional, Tuple
from uuid import uuid4


class MediaAssetCategory(str, Enum):
    IMAGE = "image"
    AUDIO = "audio"
    VIDEO = "video"
    DOCUMENT = "document"
    OTHER = "other"


class AssetTargetType(str, Enum):
    PROJECT = "project"
    CHARACTER = "character"
    LOCATION = "location"
    SCENE = "scene"
    SCENE_BEAT = "scene_beat"
    SHOT = "shot"
    STORYBOARD_PANEL = "storyboard_panel"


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
    appearance: str = ""
    personality: str = ""
    background: str = ""
    role: str = ""
    behaviour: str = ""

    def __post_init__(self):
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("character name must not be empty")
        if not isinstance(self.character_id, str) or not self.character_id.strip():
            raise ValueError("character_id must be a non-empty string")
        for field_name in ("description", "appearance", "personality", "background", "role", "behaviour"):
            if not isinstance(getattr(self, field_name), str):
                raise TypeError("character {} must be a string".format(field_name))


@dataclass(frozen=True)
class Location:
    name: str
    description: str = ""
    location_id: str = field(default_factory=lambda: str(uuid4()))

    def __post_init__(self):
        if not self.name or not self.name.strip():
            raise ValueError("location name must not be empty")



@dataclass(frozen=True)
class SceneBeat:
    description: str
    purpose: str = ""
    character_ids: Tuple[str, ...] = ()
    beat_id: str = field(default_factory=lambda: str(uuid4()))

    def __post_init__(self):
        if not isinstance(self.description, str) or not self.description.strip():
            raise ValueError("scene beat description must not be empty")
        if not isinstance(self.purpose, str):
            raise TypeError("scene beat purpose must be a string")
        if not isinstance(self.beat_id, str) or not self.beat_id.strip():
            raise ValueError("beat_id must be a non-empty string")
        character_ids = tuple(self.character_ids)
        if any(not isinstance(item, str) for item in character_ids):
            raise TypeError("scene beat character IDs must be strings")
        if any(not item.strip() for item in character_ids):
            raise ValueError("scene beat character IDs must not be empty")
        if len(set(character_ids)) != len(character_ids):
            raise ValueError("scene beat character IDs must be unique")
        object.__setattr__(self, "character_ids", character_ids)


@dataclass(frozen=True)
class StoryboardPanel:
    visual_description: str
    notes: str = ""
    panel_id: str = field(default_factory=lambda: str(uuid4()))

    def __post_init__(self):
        if not isinstance(self.visual_description, str) or not self.visual_description.strip():
            raise ValueError("storyboard panel visual description must not be empty")
        if not isinstance(self.notes, str):
            raise TypeError("storyboard panel notes must be a string")
        if not isinstance(self.panel_id, str) or not self.panel_id.strip():
            raise ValueError("panel_id must be a non-empty string")


class ShotType(str, Enum):
    ESTABLISHING = "establishing"
    WIDE = "wide"
    MEDIUM = "medium"
    CLOSE_UP = "close_up"
    EXTREME_CLOSE_UP = "extreme_close_up"
    OVER_THE_SHOULDER = "over_the_shoulder"
    POINT_OF_VIEW = "point_of_view"
    INSERT = "insert"
    AERIAL = "aerial"
    OTHER = "other"


@dataclass(frozen=True)
class Shot:
    shot_type: ShotType
    description: str
    framing: str = ""
    camera_angle: str = ""
    camera_movement: str = ""
    beat_id: Optional[str] = None
    storyboard_panels: Tuple[StoryboardPanel, ...] = ()
    shot_id: str = field(default_factory=lambda: str(uuid4()))

    def __post_init__(self):
        try:
            shot_type = (
                self.shot_type
                if isinstance(self.shot_type, ShotType)
                else ShotType(self.shot_type)
            )
        except (TypeError, ValueError) as exc:
            raise ValueError("unsupported shot type") from exc
        if not isinstance(self.description, str) or not self.description.strip():
            raise ValueError("shot description must not be empty")
        for name, value in (
            ("framing", self.framing),
            ("camera_angle", self.camera_angle),
            ("camera_movement", self.camera_movement),
        ):
            if not isinstance(value, str):
                raise TypeError("{} must be a string".format(name))
        if self.beat_id is not None and (
            not isinstance(self.beat_id, str) or not self.beat_id.strip()
        ):
            raise ValueError("beat_id must be a non-empty string or None")
        if not isinstance(self.shot_id, str) or not self.shot_id.strip():
            raise ValueError("shot_id must be a non-empty string")
        panels = tuple(self.storyboard_panels)
        if any(not isinstance(item, StoryboardPanel) for item in panels):
            raise TypeError("shot storyboard_panels must contain StoryboardPanel instances")
        panel_ids = [item.panel_id for item in panels]
        if len(set(panel_ids)) != len(panel_ids):
            raise ValueError("storyboard panel IDs must be unique within a shot")
        object.__setattr__(self, "shot_type", shot_type)
        object.__setattr__(self, "storyboard_panels", panels)


@dataclass(frozen=True)
class Scene:
    heading: str
    content: str
    scene_id: str = field(default_factory=lambda: str(uuid4()))
    location_id: Optional[str] = None
    character_ids: Tuple[str, ...] = ()
    metadata: Dict[str, Any] = field(default_factory=dict)
    elements: Tuple[ScreenplayElement, ...] = ()
    beats: Tuple[SceneBeat, ...] = ()
    shots: Tuple[Shot, ...] = ()

    def __post_init__(self):
        if not self.heading or not self.heading.strip():
            raise ValueError("scene heading must not be empty")
        if not self.content or not self.content.strip():
            raise ValueError("scene content must not be empty")
        elements = tuple(self.elements)
        if any(not isinstance(item, ScreenplayElement) for item in elements):
            raise TypeError("scene elements must contain ScreenplayElement instances")
        beats = tuple(self.beats)
        shots = tuple(self.shots)
        if any(not isinstance(item, SceneBeat) for item in beats):
            raise TypeError("scene beats must contain SceneBeat instances")
        if any(not isinstance(item, Shot) for item in shots):
            raise TypeError("scene shots must contain Shot instances")
        beat_ids = [item.beat_id for item in beats]
        shot_ids = [item.shot_id for item in shots]
        panel_ids = [
            panel.panel_id
            for shot in shots
            for panel in shot.storyboard_panels
        ]
        if len(set(beat_ids)) != len(beat_ids):
            raise ValueError("scene beat IDs must be unique")
        if len(set(shot_ids)) != len(shot_ids):
            raise ValueError("scene shot IDs must be unique")
        if len(set(panel_ids)) != len(panel_ids):
            raise ValueError("storyboard panel IDs must be unique within a scene")
        object.__setattr__(self, "character_ids", tuple(self.character_ids))
        object.__setattr__(self, "metadata", MappingProxyType(dict(self.metadata)))
        object.__setattr__(self, "elements", elements)
        object.__setattr__(self, "beats", beats)
        object.__setattr__(self, "shots", shots)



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


@dataclass(frozen=True)
class MediaAsset:
    display_name: str
    category: MediaAssetCategory
    description: str = ""
    tags: Tuple[str, ...] = ()
    mime_type: Optional[str] = None
    byte_size: Optional[int] = None
    checksum_sha256: Optional[str] = None
    storage_provider: Optional[str] = None
    storage_key: Optional[str] = None
    asset_id: str = field(default_factory=lambda: str(uuid4()))

    def __post_init__(self):
        if not isinstance(self.asset_id, str) or not self.asset_id.strip():
            raise ValueError("asset_id must be a non-empty string")
        if not isinstance(self.display_name, str) or not self.display_name.strip():
            raise ValueError("asset display_name must not be empty")
        try:
            category = (
                self.category
                if isinstance(self.category, MediaAssetCategory)
                else MediaAssetCategory(self.category)
            )
        except (TypeError, ValueError) as exc:
            raise ValueError("unsupported media asset category") from exc
        if not isinstance(self.description, str):
            raise TypeError("asset description must be a string")
        tags = tuple(self.tags)
        if any(not isinstance(tag, str) or not tag.strip() for tag in tags):
            raise ValueError("asset tags must be non-empty strings")
        if len(set(tags)) != len(tags):
            raise ValueError("asset tags must be unique")
        if self.mime_type is not None:
            if not isinstance(self.mime_type, str):
                raise TypeError("mime_type must be a string or None")
            parts = self.mime_type.split("/")
            if (
                len(parts) != 2
                or not all(parts)
                or any(
                    not all(char.isalnum() or char in ".+-" for char in part)
                    for part in parts
                )
            ):
                raise ValueError("mime_type must be a valid type/subtype value")
        if self.byte_size is not None and (
            isinstance(self.byte_size, bool)
            or not isinstance(self.byte_size, int)
            or self.byte_size < 0
        ):
            raise ValueError("byte_size must be a non-negative integer or None")
        if self.checksum_sha256 is not None:
            checksum = self.checksum_sha256
            if (
                not isinstance(checksum, str)
                or len(checksum) != 64
                or any(char not in "0123456789abcdefABCDEF" for char in checksum)
            ):
                raise ValueError("checksum_sha256 must contain 64 hexadecimal characters")
            object.__setattr__(self, "checksum_sha256", checksum.lower())
        if (self.storage_provider is None) != (self.storage_key is None):
            raise ValueError("storage_provider and storage_key must be supplied together")
        for name, value in (
            ("storage_provider", self.storage_provider),
            ("storage_key", self.storage_key),
        ):
            if value is not None and (
                not isinstance(value, str) or not value.strip()
            ):
                raise ValueError("{} must be a non-empty string or None".format(name))
        object.__setattr__(self, "category", category)
        object.__setattr__(self, "tags", tags)


@dataclass(frozen=True)
class AssetAssociation:
    asset_id: str
    target_type: AssetTargetType
    target_id: str
    purpose: str = ""
    association_id: str = field(default_factory=lambda: str(uuid4()))

    def __post_init__(self):
        for name, value in (
            ("asset_id", self.asset_id),
            ("target_id", self.target_id),
            ("association_id", self.association_id),
        ):
            if not isinstance(value, str) or not value.strip():
                raise ValueError("{} must be a non-empty string".format(name))
        try:
            target_type = (
                self.target_type
                if isinstance(self.target_type, AssetTargetType)
                else AssetTargetType(self.target_type)
            )
        except (TypeError, ValueError) as exc:
            raise ValueError("unsupported asset association target type") from exc
        if not isinstance(self.purpose, str):
            raise TypeError("asset association purpose must be a string")
        object.__setattr__(self, "target_type", target_type)


@dataclass(frozen=True)
class TimelineTime:
    numerator: int
    denominator: int = 1

    def __post_init__(self):
        if (
            isinstance(self.numerator, bool)
            or not isinstance(self.numerator, int)
            or self.numerator < 0
        ):
            raise ValueError("timeline time numerator must be a non-negative integer")
        if (
            isinstance(self.denominator, bool)
            or not isinstance(self.denominator, int)
            or self.denominator <= 0
        ):
            raise ValueError("timeline time denominator must be a positive integer")
        divisor = gcd(self.numerator, self.denominator)
        object.__setattr__(self, "numerator", self.numerator // divisor)
        object.__setattr__(self, "denominator", self.denominator // divisor)

    def __lt__(self, other):
        if not isinstance(other, TimelineTime):
            return NotImplemented
        return self.numerator * other.denominator < other.numerator * self.denominator

    def __add__(self, other):
        if not isinstance(other, TimelineTime):
            return NotImplemented
        return TimelineTime(
            self.numerator * other.denominator + other.numerator * self.denominator,
            self.denominator * other.denominator,
        )

    def __sub__(self, other):
        if not isinstance(other, TimelineTime):
            return NotImplemented
        numerator = (
            self.numerator * other.denominator
            - other.numerator * self.denominator
        )
        if numerator < 0:
            raise ValueError("timeline time subtraction cannot be negative")
        return TimelineTime(numerator, self.denominator * other.denominator)


class TimelineTrackType(str, Enum):
    VIDEO = "video"
    AUDIO = "audio"


@dataclass(frozen=True)
class TimelineClip:
    asset_id: str
    timeline_start: TimelineTime
    source_in: TimelineTime
    source_out: TimelineTime
    clip_id: str = field(default_factory=lambda: str(uuid4()))
    gain_db: float = 0.0
    pan: float = 0.0
    fade_in: Optional[TimelineTime] = None
    fade_out: Optional[TimelineTime] = None

    def __post_init__(self):
        for name, value in (("asset_id", self.asset_id), ("clip_id", self.clip_id)):
            if not isinstance(value, str) or not value.strip():
                raise ValueError("{} must be a non-empty string".format(name))
        for name, value in (
            ("timeline_start", self.timeline_start),
            ("source_in", self.source_in),
            ("source_out", self.source_out),
        ):
            if not isinstance(value, TimelineTime):
                raise TypeError("{} must be a TimelineTime".format(name))
        if not self.source_in < self.source_out:
            raise ValueError("clip source_out must be greater than source_in")
        if isinstance(self.gain_db, bool) or not isinstance(self.gain_db, (int, float)) or not isfinite(self.gain_db) or not -60.0 <= self.gain_db <= 24.0:
            raise ValueError("clip gain_db must be finite and between -60 and 24 dB")
        if isinstance(self.pan, bool) or not isinstance(self.pan, (int, float)) or not isfinite(self.pan) or not -1.0 <= self.pan <= 1.0:
            raise ValueError("clip pan must be finite and between -1 and 1")
        for name, value in (("fade_in", self.fade_in), ("fade_out", self.fade_out)):
            if value is not None and not isinstance(value, TimelineTime):
                raise TypeError("{} must be a TimelineTime or None".format(name))
            if value is not None and value.numerator * self.duration.denominator > self.duration.numerator * value.denominator:
                raise ValueError("{} must not exceed clip duration".format(name))
        object.__setattr__(self, "gain_db", float(self.gain_db))
        object.__setattr__(self, "pan", float(self.pan))
        if self.fade_in is not None and self.fade_out is not None:
            if (self.fade_in.numerator * self.fade_out.denominator + self.fade_out.numerator * self.fade_in.denominator) * self.duration.denominator > self.duration.numerator * self.fade_in.denominator * self.fade_out.denominator:
                raise ValueError("combined clip fades must not exceed clip duration")

    @property
    def duration(self):
        return self.source_out - self.source_in


@dataclass(frozen=True)
class TimelineTrack:
    name: str
    track_type: TimelineTrackType
    clips: Tuple[TimelineClip, ...] = ()
    track_id: str = field(default_factory=lambda: str(uuid4()))
    gain_db: float = 0.0
    pan: float = 0.0
    muted: bool = False

    def __post_init__(self):
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("timeline track name must not be empty")
        if not isinstance(self.track_id, str) or not self.track_id.strip():
            raise ValueError("track_id must be a non-empty string")
        try:
            track_type = (
                self.track_type
                if isinstance(self.track_type, TimelineTrackType)
                else TimelineTrackType(self.track_type)
            )
        except (TypeError, ValueError) as exc:
            raise ValueError("unsupported timeline track type") from exc
        clips = tuple(self.clips)
        if any(not isinstance(clip, TimelineClip) for clip in clips):
            raise TypeError("timeline track clips must be TimelineClip instances")
        if isinstance(self.gain_db, bool) or not isinstance(self.gain_db, (int, float)) or not isfinite(self.gain_db) or not -60.0 <= self.gain_db <= 24.0:
            raise ValueError("track gain_db must be finite and between -60 and 24 dB")
        if isinstance(self.pan, bool) or not isinstance(self.pan, (int, float)) or not isfinite(self.pan) or not -1.0 <= self.pan <= 1.0:
            raise ValueError("track pan must be finite and between -1 and 1")
        if not isinstance(self.muted, bool):
            raise TypeError("track muted must be a boolean")
        object.__setattr__(self, "track_type", track_type)
        object.__setattr__(self, "clips", clips)
        object.__setattr__(self, "gain_db", float(self.gain_db))
        object.__setattr__(self, "pan", float(self.pan))


@dataclass(frozen=True)
class EditSequence:
    name: str
    frame_rate_numerator: int
    frame_rate_denominator: int = 1
    tracks: Tuple[TimelineTrack, ...] = ()
    sequence_id: str = field(default_factory=lambda: str(uuid4()))

    def __post_init__(self):
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("sequence name must not be empty")
        if not isinstance(self.sequence_id, str) or not self.sequence_id.strip():
            raise ValueError("sequence_id must be a non-empty string")
        if (
            isinstance(self.frame_rate_numerator, bool)
            or not isinstance(self.frame_rate_numerator, int)
            or self.frame_rate_numerator <= 0
        ):
            raise ValueError("frame_rate_numerator must be a positive integer")
        if (
            isinstance(self.frame_rate_denominator, bool)
            or not isinstance(self.frame_rate_denominator, int)
            or self.frame_rate_denominator <= 0
        ):
            raise ValueError("frame_rate_denominator must be a positive integer")
        divisor = gcd(self.frame_rate_numerator, self.frame_rate_denominator)
        object.__setattr__(
            self, "frame_rate_numerator", self.frame_rate_numerator // divisor
        )
        object.__setattr__(
            self, "frame_rate_denominator", self.frame_rate_denominator // divisor
        )
        tracks = tuple(self.tracks)
        if any(not isinstance(track, TimelineTrack) for track in tracks):
            raise TypeError("sequence tracks must be TimelineTrack instances")
        object.__setattr__(self, "tracks", tracks)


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
    assets: List[MediaAsset] = field(default_factory=list)
    asset_associations: List[AssetAssociation] = field(default_factory=list)
    sequences: List[EditSequence] = field(default_factory=list)

    def __post_init__(self):
        if not self.title or not self.title.strip():
            raise ValueError("project title must not be empty")
        if not self.format or not self.format.strip():
            raise ValueError("project format must not be empty")
        relationships = tuple(self.relationships)
        continuity_facts = tuple(self.continuity_facts)
        assets = tuple(self.assets)
        asset_associations = tuple(self.asset_associations)
        sequences = tuple(self.sequences)
        self.relationships = []
        self.continuity_facts = []
        self.assets = []
        self.asset_associations = []
        self.sequences = []
        for relationship in relationships:
            self.add_relationship(relationship)
        for fact in continuity_facts:
            self.add_continuity_fact(fact)
        for asset in assets:
            self.add_asset(asset)
        for association in asset_associations:
            self.add_asset_association(association)
        for sequence in sequences:
            self.add_sequence(sequence)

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
        for beat in scene.beats:
            if not set(beat.character_ids).issubset(character_ids):
                raise ValueError("scene beat characters must belong to this project")
        beat_ids = {beat.beat_id for beat in scene.beats}
        for shot in scene.shots:
            if shot.beat_id is not None and shot.beat_id not in beat_ids:
                raise ValueError("shot beat reference must belong to the same scene")
        self.scenes.append(scene)
        return scene

    def _asset_target_exists(self, target_type, target_id):
        if target_type is AssetTargetType.PROJECT:
            return target_id == self.project_id
        if target_type is AssetTargetType.CHARACTER:
            return any(item.character_id == target_id for item in self.characters)
        if target_type is AssetTargetType.LOCATION:
            return any(item.location_id == target_id for item in self.locations)
        if target_type is AssetTargetType.SCENE:
            return any(item.scene_id == target_id for item in self.scenes)
        if target_type is AssetTargetType.SCENE_BEAT:
            return any(
                beat.beat_id == target_id
                for scene in self.scenes
                for beat in scene.beats
            )
        if target_type is AssetTargetType.SHOT:
            return any(
                shot.shot_id == target_id
                for scene in self.scenes
                for shot in scene.shots
            )
        if target_type is AssetTargetType.STORYBOARD_PANEL:
            return any(
                panel.panel_id == target_id
                for scene in self.scenes
                for shot in scene.shots
                for panel in shot.storyboard_panels
            )
        return False

    def add_asset(self, asset: MediaAsset):
        if not isinstance(asset, MediaAsset):
            raise TypeError("asset must be a MediaAsset instance")
        if any(item.asset_id == asset.asset_id for item in self.assets):
            raise ValueError("asset is already part of this project")
        self.assets.append(asset)
        return asset

    def add_asset_association(self, association: AssetAssociation):
        if not isinstance(association, AssetAssociation):
            raise TypeError("association must be an AssetAssociation instance")
        if not any(item.asset_id == association.asset_id for item in self.assets):
            raise ValueError("asset association must reference an asset in this project")
        if not self._asset_target_exists(association.target_type, association.target_id):
            raise ValueError("asset association target must belong to this project")
        if any(
            item.association_id == association.association_id
            for item in self.asset_associations
        ):
            raise ValueError("asset association is already part of this project")
        if any(
            item.asset_id == association.asset_id
            and item.target_type is association.target_type
            and item.target_id == association.target_id
            and item.purpose == association.purpose
            for item in self.asset_associations
        ):
            raise ValueError("duplicate asset association")
        self.asset_associations.append(association)
        return association

    def remove_asset_association(self, association_id: str):
        for index, association in enumerate(self.asset_associations):
            if association.association_id == association_id:
                return self.asset_associations.pop(index)
        raise ValueError("asset association was not found")

    def remove_asset_record(self, asset_id: str):
        if any(item.asset_id == asset_id for item in self.asset_associations):
            raise ValueError("asset is still associated with project entities")
        if any(
            clip.asset_id == asset_id
            for sequence in self.sequences
            for track in sequence.tracks
            for clip in track.clips
        ):
            raise ValueError("asset is still referenced by timeline clips")
        for index, asset in enumerate(self.assets):
            if asset.asset_id == asset_id:
                return self.assets.pop(index)
        raise ValueError("asset was not found")

    def replace_asset_record(self, asset: MediaAsset):
        if not isinstance(asset, MediaAsset):
            raise TypeError("asset must be a MediaAsset instance")
        for index, existing in enumerate(self.assets):
            if existing.asset_id == asset.asset_id:
                self.assets[index] = asset
                return existing
        raise ValueError("asset was not found")


    def _find_sequence(self, sequence_id):
        for sequence in self.sequences:
            if sequence.sequence_id == sequence_id:
                return sequence
        raise ValueError("sequence was not found")

    def _replace_sequence(self, replacement):
        for index, sequence in enumerate(self.sequences):
            if sequence.sequence_id == replacement.sequence_id:
                self.sequences[index] = replacement
                return sequence
        raise ValueError("sequence was not found")

    def _find_track(self, sequence, track_id):
        for track in sequence.tracks:
            if track.track_id == track_id:
                return track
        raise ValueError("timeline track was not found")

    def _validate_clip_asset(self, track, clip):
        asset = next(
            (item for item in self.assets if item.asset_id == clip.asset_id),
            None,
        )
        if asset is None:
            raise ValueError("timeline clip must reference an asset in this project")
        if track.track_type is TimelineTrackType.VIDEO:
            compatible = asset.category in (
                MediaAssetCategory.IMAGE,
                MediaAssetCategory.VIDEO,
            )
        else:
            compatible = asset.category is MediaAssetCategory.AUDIO
        if not compatible:
            raise ValueError("asset category is incompatible with timeline track type")

    @staticmethod
    def _validate_clip_order_and_overlap(clips, track_type=None):
        ordered = tuple(clips)
        for previous, current in zip(ordered, ordered[1:]):
            if current.timeline_start < previous.timeline_start:
                raise ValueError("timeline clips must be ordered by timeline start")
            previous_end = previous.timeline_start + previous.duration
            if (
                track_type is not TimelineTrackType.AUDIO
                and current.timeline_start < previous_end
            ):
                raise ValueError("timeline clips on the same track must not overlap")

    def _existing_track_ids(self):
        return {
            track.track_id
            for sequence in self.sequences
            for track in sequence.tracks
        }

    def _existing_clip_ids(self):
        return {
            clip.clip_id
            for sequence in self.sequences
            for track in sequence.tracks
            for clip in track.clips
        }

    def _validate_sequence(self, sequence):
        track_ids = set()
        clip_ids = set()
        existing_track_ids = self._existing_track_ids()
        existing_clip_ids = self._existing_clip_ids()
        for track in sequence.tracks:
            if track.track_id in track_ids or track.track_id in existing_track_ids:
                raise ValueError("timeline track IDs must be unique within the project")
            track_ids.add(track.track_id)
            for clip in track.clips:
                if clip.clip_id in clip_ids or clip.clip_id in existing_clip_ids:
                    raise ValueError("timeline clip IDs must be unique within the project")
                clip_ids.add(clip.clip_id)
                self._validate_clip_asset(track, clip)
            self._validate_clip_order_and_overlap(track.clips, track.track_type)

    def add_sequence(self, sequence: EditSequence):
        if not isinstance(sequence, EditSequence):
            raise TypeError("sequence must be an EditSequence instance")
        if any(item.sequence_id == sequence.sequence_id for item in self.sequences):
            raise ValueError("sequence is already part of this project")
        self._validate_sequence(sequence)
        self.sequences.append(sequence)
        return sequence

    def add_track(self, sequence_id: str, track: TimelineTrack):
        if not isinstance(track, TimelineTrack):
            raise TypeError("track must be a TimelineTrack instance")
        sequence = self._find_sequence(sequence_id)
        if track.track_id in self._existing_track_ids():
            raise ValueError("timeline track IDs must be unique within the project")
        clip_ids = [clip.clip_id for clip in track.clips]
        if len(set(clip_ids)) != len(clip_ids) or any(
            clip_id in self._existing_clip_ids() for clip_id in clip_ids
        ):
            raise ValueError("timeline clip IDs must be unique within the project")
        for clip in track.clips:
            self._validate_clip_asset(track, clip)
        self._validate_clip_order_and_overlap(track.clips, track.track_type)
        updated = EditSequence(
            sequence_id=sequence.sequence_id,
            name=sequence.name,
            frame_rate_numerator=sequence.frame_rate_numerator,
            frame_rate_denominator=sequence.frame_rate_denominator,
            tracks=sequence.tracks + (track,),
        )
        self._replace_sequence(updated)
        return track

    def insert_clip(self, sequence_id: str, track_id: str, clip: TimelineClip):
        if not isinstance(clip, TimelineClip):
            raise TypeError("clip must be a TimelineClip instance")
        sequence = self._find_sequence(sequence_id)
        track = self._find_track(sequence, track_id)
        if clip.clip_id in self._existing_clip_ids():
            raise ValueError("timeline clip IDs must be unique within the project")
        self._validate_clip_asset(track, clip)
        clips = tuple(sorted(
            track.clips + (clip,),
            key=lambda item: Fraction(
                item.timeline_start.numerator,
                item.timeline_start.denominator,
            ),
        ))
        self._validate_clip_order_and_overlap(clips, track.track_type)
        updated_track = TimelineTrack(
            track_id=track.track_id,
            name=track.name,
            track_type=track.track_type,
            clips=clips,
            gain_db=track.gain_db,
            pan=track.pan,
            muted=track.muted,
        )
        updated_tracks = tuple(
            updated_track if item.track_id == track_id else item
            for item in sequence.tracks
        )
        self._replace_sequence(EditSequence(
            sequence_id=sequence.sequence_id,
            name=sequence.name,
            frame_rate_numerator=sequence.frame_rate_numerator,
            frame_rate_denominator=sequence.frame_rate_denominator,
            tracks=updated_tracks,
        ))
        return clip

    def move_clip(
        self,
        sequence_id: str,
        track_id: str,
        clip_id: str,
        timeline_start: TimelineTime,
    ):
        if not isinstance(timeline_start, TimelineTime):
            raise TypeError("timeline_start must be a TimelineTime")
        sequence = self._find_sequence(sequence_id)
        track = self._find_track(sequence, track_id)
        existing = next((item for item in track.clips if item.clip_id == clip_id), None)
        if existing is None:
            raise ValueError("timeline clip was not found")
        moved = TimelineClip(
            clip_id=existing.clip_id,
            asset_id=existing.asset_id,
            timeline_start=timeline_start,
            source_in=existing.source_in,
            source_out=existing.source_out,
            gain_db=existing.gain_db,
            pan=existing.pan,
            fade_in=existing.fade_in,
            fade_out=existing.fade_out,
        )
        self._validate_clip_asset(track, moved)
        clips = tuple(sorted(
            tuple(item for item in track.clips if item.clip_id != clip_id) + (moved,),
            key=lambda item: Fraction(
                item.timeline_start.numerator,
                item.timeline_start.denominator,
            ),
        ))
        self._validate_clip_order_and_overlap(clips, track.track_type)
        updated_track = TimelineTrack(
            track_id=track.track_id,
            name=track.name,
            track_type=track.track_type,
            clips=clips,
            gain_db=track.gain_db,
            pan=track.pan,
            muted=track.muted,
        )
        updated_tracks = tuple(
            updated_track if item.track_id == track_id else item
            for item in sequence.tracks
        )
        self._replace_sequence(EditSequence(
            sequence_id=sequence.sequence_id,
            name=sequence.name,
            frame_rate_numerator=sequence.frame_rate_numerator,
            frame_rate_denominator=sequence.frame_rate_denominator,
            tracks=updated_tracks,
        ))
        return moved

    def trim_clip(
        self,
        sequence_id: str,
        track_id: str,
        clip_id: str,
        source_in: TimelineTime,
        source_out: TimelineTime,
    ):
        sequence = self._find_sequence(sequence_id)
        track = self._find_track(sequence, track_id)
        existing = next((item for item in track.clips if item.clip_id == clip_id), None)
        if existing is None:
            raise ValueError("timeline clip was not found")
        trimmed = TimelineClip(
            clip_id=existing.clip_id,
            asset_id=existing.asset_id,
            timeline_start=existing.timeline_start,
            source_in=source_in,
            source_out=source_out,
            gain_db=existing.gain_db,
            pan=existing.pan,
            fade_in=existing.fade_in,
            fade_out=existing.fade_out,
        )
        self._validate_clip_asset(track, trimmed)
        clips = tuple(sorted(
            tuple(item for item in track.clips if item.clip_id != clip_id) + (trimmed,),
            key=lambda item: Fraction(
                item.timeline_start.numerator,
                item.timeline_start.denominator,
            ),
        ))
        self._validate_clip_order_and_overlap(clips, track.track_type)
        updated_track = TimelineTrack(
            track_id=track.track_id,
            name=track.name,
            track_type=track.track_type,
            clips=clips,
            gain_db=track.gain_db,
            pan=track.pan,
            muted=track.muted,
        )
        updated_tracks = tuple(
            updated_track if item.track_id == track_id else item
            for item in sequence.tracks
        )
        self._replace_sequence(EditSequence(
            sequence_id=sequence.sequence_id,
            name=sequence.name,
            frame_rate_numerator=sequence.frame_rate_numerator,
            frame_rate_denominator=sequence.frame_rate_denominator,
            tracks=updated_tracks,
        ))
        return trimmed

    def remove_clip(self, sequence_id: str, track_id: str, clip_id: str):
        sequence = self._find_sequence(sequence_id)
        track = self._find_track(sequence, track_id)
        remaining = tuple(item for item in track.clips if item.clip_id != clip_id)
        if len(remaining) == len(track.clips):
            raise ValueError("timeline clip was not found")
        removed = next(item for item in track.clips if item.clip_id == clip_id)
        updated_track = TimelineTrack(
            track_id=track.track_id,
            name=track.name,
            track_type=track.track_type,
            clips=remaining,
            gain_db=track.gain_db,
            pan=track.pan,
            muted=track.muted,
        )
        updated_tracks = tuple(
            updated_track if item.track_id == track_id else item
            for item in sequence.tracks
        )
        self._replace_sequence(EditSequence(
            sequence_id=sequence.sequence_id,
            name=sequence.name,
            frame_rate_numerator=sequence.frame_rate_numerator,
            frame_rate_denominator=sequence.frame_rate_denominator,
            tracks=updated_tracks,
        ))
        return removed

    def remove_track(self, sequence_id: str, track_id: str):
        sequence = self._find_sequence(sequence_id)
        remaining = tuple(item for item in sequence.tracks if item.track_id != track_id)
        if len(remaining) == len(sequence.tracks):
            raise ValueError("timeline track was not found")
        removed = self._find_track(sequence, track_id)
        self._replace_sequence(EditSequence(
            sequence_id=sequence.sequence_id,
            name=sequence.name,
            frame_rate_numerator=sequence.frame_rate_numerator,
            frame_rate_denominator=sequence.frame_rate_denominator,
            tracks=remaining,
        ))
        return removed

    def remove_sequence(self, sequence_id: str):
        for index, sequence in enumerate(self.sequences):
            if sequence.sequence_id == sequence_id:
                return self.sequences.pop(index)
        raise ValueError("sequence was not found")

