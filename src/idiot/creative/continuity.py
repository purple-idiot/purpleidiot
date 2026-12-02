from dataclasses import dataclass
from typing import Optional, Tuple

from .models import (
    Character,
    CharacterContinuityFact,
    CharacterRelationship,
    CreativeProject,
    RelationshipDirectionality,
    RelationshipType,
    Scene,
)


@dataclass(frozen=True)
class ContinuityIssue:
    """A deterministic, non-mutating continuity or project-integrity finding."""

    code: str
    message: str
    character_id: Optional[str] = None
    scene_ids: Tuple[str, ...] = ()
    fact_ids: Tuple[str, ...] = ()
    relationship_ids: Tuple[str, ...] = ()

    def __post_init__(self):
        if not isinstance(self.code, str) or not self.code.strip():
            raise ValueError("continuity issue code must be a non-empty string")
        if not isinstance(self.message, str) or not self.message.strip():
            raise ValueError("continuity issue message must be a non-empty string")
        if self.character_id is not None and not isinstance(self.character_id, str):
            raise TypeError("continuity issue character_id must be a string or None")
        object.__setattr__(self, "scene_ids", tuple(self.scene_ids))
        object.__setattr__(self, "fact_ids", tuple(self.fact_ids))
        object.__setattr__(self, "relationship_ids", tuple(self.relationship_ids))


def _non_empty_string(value):
    return isinstance(value, str) and bool(value.strip())


def validate_continuity(project):
    """Return stable continuity findings without changing project data."""
    if not isinstance(project, CreativeProject):
        raise TypeError("project must be a CreativeProject instance")

    issues = []
    character_ids = {
        item.character_id
        for item in project.characters
        if isinstance(item, Character) and _non_empty_string(item.character_id)
    }
    scene_ids = {
        item.scene_id
        for item in project.scenes
        if isinstance(item, Scene) and _non_empty_string(item.scene_id)
    }

    relationship_ids_seen = set()
    relationship_edges_seen = {}
    for relationship in tuple(project.relationships):
        if not isinstance(relationship, CharacterRelationship):
            issues.append(ContinuityIssue(
                code="invalid_relationship_record",
                message="Project contains a malformed character relationship record.",
            ))
            continue

        relationship_id = relationship.relationship_id
        source_id = relationship.source_character_id
        target_id = relationship.target_character_id
        valid = True

        if not _non_empty_string(relationship_id):
            valid = False
        elif relationship_id in relationship_ids_seen:
            issues.append(ContinuityIssue(
                code="duplicate_relationship_id",
                message="Project contains duplicate character relationship IDs.",
                relationship_ids=(relationship_id,),
            ))
        else:
            relationship_ids_seen.add(relationship_id)

        if not _non_empty_string(source_id) or not _non_empty_string(target_id):
            valid = False
        elif source_id == target_id:
            issues.append(ContinuityIssue(
                code="self_relationship",
                message="A character relationship points to the same character.",
                character_id=source_id,
                relationship_ids=(relationship_id,) if _non_empty_string(relationship_id) else (),
            ))
        if _non_empty_string(source_id) and source_id not in character_ids:
            issues.append(ContinuityIssue(
                code="dangling_relationship_character",
                message="A relationship references a character outside the project.",
                character_id=source_id,
                relationship_ids=(relationship_id,) if _non_empty_string(relationship_id) else (),
            ))
        if _non_empty_string(target_id) and target_id not in character_ids:
            issues.append(ContinuityIssue(
                code="dangling_relationship_character",
                message="A relationship references a character outside the project.",
                character_id=target_id,
                relationship_ids=(relationship_id,) if _non_empty_string(relationship_id) else (),
            ))

        if (
            not isinstance(relationship.relationship_type, RelationshipType)
            or not isinstance(relationship.directionality, RelationshipDirectionality)
            or not _non_empty_string(relationship.label)
            or not isinstance(relationship.description, str)
        ):
            issues.append(ContinuityIssue(
                code="invalid_relationship_record",
                message="A character relationship contains invalid category or label data.",
                relationship_ids=(relationship_id,) if _non_empty_string(relationship_id) else (),
            ))
            valid = False

        if (
            valid
            and source_id in character_ids
            and target_id in character_ids
            and source_id != target_id
        ):
            if relationship.directionality is RelationshipDirectionality.MUTUAL:
                pair = tuple(sorted((source_id, target_id)))
            else:
                pair = (source_id, target_id)
            edge_key = (
                relationship.relationship_type.value,
                relationship.label,
                relationship.directionality.value,
                pair,
            )
            previous_id = relationship_edges_seen.get(edge_key)
            if previous_id is not None:
                issues.append(ContinuityIssue(
                    code="duplicate_relationship_edge",
                    message="Project contains a duplicate character relationship edge.",
                    relationship_ids=tuple(sorted((previous_id, relationship_id))),
                ))
            else:
                relationship_edges_seen[edge_key] = relationship_id

    fact_ids_seen = set()
    facts_by_position = {}
    for fact in tuple(project.continuity_facts):
        if not isinstance(fact, CharacterContinuityFact):
            issues.append(ContinuityIssue(
                code="invalid_continuity_fact_record",
                message="Project contains a malformed character continuity fact.",
            ))
            continue

        fact_id = fact.fact_id
        character_id = fact.character_id
        scene_id = fact.scene_id
        valid = True

        if not _non_empty_string(fact_id):
            valid = False
        elif fact_id in fact_ids_seen:
            issues.append(ContinuityIssue(
                code="duplicate_continuity_fact_id",
                message="Project contains duplicate continuity fact IDs.",
                character_id=character_id if _non_empty_string(character_id) else None,
                fact_ids=(fact_id,),
            ))
            valid = False
        else:
            fact_ids_seen.add(fact_id)

        if not _non_empty_string(character_id) or character_id not in character_ids:
            issues.append(ContinuityIssue(
                code="dangling_continuity_character",
                message="A continuity fact references a character outside the project.",
                character_id=character_id if _non_empty_string(character_id) else None,
                fact_ids=(fact_id,) if _non_empty_string(fact_id) else (),
            ))
            valid = False
        if not _non_empty_string(scene_id) or scene_id not in scene_ids:
            issues.append(ContinuityIssue(
                code="dangling_continuity_scene",
                message="A continuity fact references a scene outside the project.",
                character_id=character_id if _non_empty_string(character_id) else None,
                scene_ids=(scene_id,) if _non_empty_string(scene_id) else (),
                fact_ids=(fact_id,) if _non_empty_string(fact_id) else (),
            ))
            valid = False
        if (
            not _non_empty_string(fact.key)
            or not isinstance(fact.value, str)
            or not fact.value.strip()
            or isinstance(fact.story_order, bool)
            or not isinstance(fact.story_order, int)
            or fact.story_order < 0
        ):
            issues.append(ContinuityIssue(
                code="invalid_continuity_fact_record",
                message="A continuity fact contains invalid key, value, or story-order data.",
                character_id=character_id if _non_empty_string(character_id) else None,
                scene_ids=(scene_id,) if _non_empty_string(scene_id) else (),
                fact_ids=(fact_id,) if _non_empty_string(fact_id) else (),
            ))
            valid = False

        if valid:
            position = (character_id, fact.key, fact.story_order)
            facts_by_position.setdefault(position, []).append(fact)

    for (character_id, key, story_order), facts in facts_by_position.items():
        values = {fact.value for fact in facts}
        if len(values) > 1:
            issues.append(ContinuityIssue(
                code="conflicting_continuity_values",
                message=(
                    "A character has conflicting values for one continuity key "
                    "at the same story-order position."
                ),
                character_id=character_id,
                scene_ids=tuple(sorted({fact.scene_id for fact in facts})),
                fact_ids=tuple(sorted(fact.fact_id for fact in facts)),
            ))

    return tuple(sorted(
        issues,
        key=lambda issue: (
            issue.code,
            issue.character_id or "",
            issue.scene_ids,
            issue.fact_ids,
            issue.relationship_ids,
            issue.message,
        ),
    ))
