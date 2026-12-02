from dataclasses import dataclass
from typing import Optional, Tuple

from .models import (
    Character,
    CreativeProject,
    Scene,
    SceneBeat,
    Shot,
    ShotType,
    StoryboardPanel,
)


@dataclass(frozen=True)
class SceneBreakdownIssue:
    """A deterministic, non-mutating scene-breakdown integrity finding."""

    code: str
    message: str
    scene_id: Optional[str] = None
    character_id: Optional[str] = None
    beat_ids: Tuple[str, ...] = ()
    shot_ids: Tuple[str, ...] = ()
    panel_ids: Tuple[str, ...] = ()

    def __post_init__(self):
        if not isinstance(self.code, str) or not self.code.strip():
            raise ValueError("scene breakdown issue code must be non-empty")
        if not isinstance(self.message, str) or not self.message.strip():
            raise ValueError("scene breakdown issue message must be non-empty")
        for name in ("scene_id", "character_id"):
            value = getattr(self, name)
            if value is not None and not isinstance(value, str):
                raise TypeError("{} must be a string or None".format(name))
        object.__setattr__(self, "beat_ids", tuple(self.beat_ids))
        object.__setattr__(self, "shot_ids", tuple(self.shot_ids))
        object.__setattr__(self, "panel_ids", tuple(self.panel_ids))


def _non_empty_string(value):
    return isinstance(value, str) and bool(value.strip())


def validate_scene_breakdown(project):
    """Return stable beat/shot/panel integrity findings without mutating project data."""
    if not isinstance(project, CreativeProject):
        raise TypeError("project must be a CreativeProject instance")

    issues = []
    character_ids = {
        character.character_id
        for character in project.characters
        if isinstance(character, Character) and _non_empty_string(character.character_id)
    }

    for scene in tuple(project.scenes):
        if not isinstance(scene, Scene):
            issues.append(SceneBreakdownIssue(
                code="invalid_scene_record",
                message="Project contains a malformed scene record.",
            ))
            continue

        scene_id = scene.scene_id if _non_empty_string(scene.scene_id) else None
        try:
            beats = tuple(scene.beats)
        except TypeError:
            issues.append(SceneBreakdownIssue(
                code="invalid_scene_beat",
                message="Scene breakdown beats must be an iterable collection.",
                scene_id=scene_id,
            ))
            beats = ()
        try:
            shots = tuple(scene.shots)
        except TypeError:
            issues.append(SceneBreakdownIssue(
                code="invalid_shot_record",
                message="Scene shots must be an iterable collection.",
                scene_id=scene_id,
            ))
            shots = ()

        beat_ids = set()
        for beat in beats:
            if not isinstance(beat, SceneBeat):
                issues.append(SceneBreakdownIssue(
                    code="invalid_scene_beat",
                    message="Scene contains a malformed beat record.",
                    scene_id=scene_id,
                ))
                continue
            beat_id = beat.beat_id
            if not _non_empty_string(beat_id) or not _non_empty_string(beat.description):
                issues.append(SceneBreakdownIssue(
                    code="invalid_scene_beat",
                    message="A scene beat has an invalid ID or description.",
                    scene_id=scene_id,
                    beat_ids=(beat_id,) if _non_empty_string(beat_id) else (),
                ))
                continue
            if beat_id in beat_ids:
                issues.append(SceneBreakdownIssue(
                    code="duplicate_scene_beat_id",
                    message="A scene contains duplicate beat IDs.",
                    scene_id=scene_id,
                    beat_ids=(beat_id,),
                ))
            else:
                beat_ids.add(beat_id)
            if not isinstance(beat.purpose, str):
                issues.append(SceneBreakdownIssue(
                    code="invalid_scene_beat",
                    message="A scene beat has an invalid purpose field.",
                    scene_id=scene_id,
                    beat_ids=(beat_id,),
                ))
            try:
                beat_character_ids = tuple(beat.character_ids)
            except TypeError:
                issues.append(SceneBreakdownIssue(
                    code="invalid_scene_beat",
                    message="A scene beat has an invalid character collection.",
                    scene_id=scene_id,
                    beat_ids=(beat_id,),
                ))
                continue
            for character_id in beat_character_ids:
                if not _non_empty_string(character_id) or character_id not in character_ids:
                    issues.append(SceneBreakdownIssue(
                        code="dangling_beat_character",
                        message="A scene beat references a character outside the project.",
                        scene_id=scene_id,
                        character_id=character_id if _non_empty_string(character_id) else None,
                        beat_ids=(beat_id,),
                    ))

        shot_ids = set()
        panel_ids = set()
        for shot in shots:
            if not isinstance(shot, Shot):
                issues.append(SceneBreakdownIssue(
                    code="invalid_shot_record",
                    message="Scene contains a malformed shot record.",
                    scene_id=scene_id,
                ))
                continue
            shot_id = shot.shot_id
            valid_shot_id = _non_empty_string(shot_id)
            if not valid_shot_id:
                issues.append(SceneBreakdownIssue(
                    code="invalid_shot_record",
                    message="A shot has an invalid ID.",
                    scene_id=scene_id,
                ))
            elif shot_id in shot_ids:
                issues.append(SceneBreakdownIssue(
                    code="duplicate_shot_id",
                    message="A scene contains duplicate shot IDs.",
                    scene_id=scene_id,
                    shot_ids=(shot_id,),
                ))
            else:
                shot_ids.add(shot_id)
            if (
                not isinstance(shot.shot_type, ShotType)
                or not _non_empty_string(shot.description)
            ):
                issues.append(SceneBreakdownIssue(
                    code="invalid_shot_record",
                    message="A shot has an invalid type or description.",
                    scene_id=scene_id,
                    shot_ids=(shot_id,) if valid_shot_id else (),
                ))
            if shot.beat_id is not None and (
                not _non_empty_string(shot.beat_id) or shot.beat_id not in beat_ids
            ):
                issues.append(SceneBreakdownIssue(
                    code="dangling_shot_beat",
                    message="A shot references a beat outside its scene.",
                    scene_id=scene_id,
                    beat_ids=(shot.beat_id,) if _non_empty_string(shot.beat_id) else (),
                    shot_ids=(shot_id,) if valid_shot_id else (),
                ))
            try:
                panels = tuple(shot.storyboard_panels)
            except TypeError:
                issues.append(SceneBreakdownIssue(
                    code="invalid_storyboard_panel",
                    message="A shot storyboard panel collection is invalid.",
                    scene_id=scene_id,
                    shot_ids=(shot_id,),
                ))
                continue
            for panel in panels:
                if not isinstance(panel, StoryboardPanel):
                    issues.append(SceneBreakdownIssue(
                        code="invalid_storyboard_panel",
                        message="A shot contains a malformed storyboard panel.",
                        scene_id=scene_id,
                        shot_ids=(shot_id,),
                    ))
                    continue
                panel_id = panel.panel_id
                if (
                    not _non_empty_string(panel_id)
                    or not _non_empty_string(panel.visual_description)
                    or not isinstance(panel.notes, str)
                ):
                    issues.append(SceneBreakdownIssue(
                        code="invalid_storyboard_panel",
                        message="A storyboard panel has invalid ID or descriptive fields.",
                        scene_id=scene_id,
                        shot_ids=(shot_id,),
                        panel_ids=(panel_id,) if _non_empty_string(panel_id) else (),
                    ))
                    continue
                if panel_id in panel_ids:
                    issues.append(SceneBreakdownIssue(
                        code="duplicate_storyboard_panel_id",
                        message="A scene contains duplicate storyboard panel IDs.",
                        scene_id=scene_id,
                        shot_ids=(shot_id,),
                        panel_ids=(panel_id,),
                    ))
                else:
                    panel_ids.add(panel_id)

    return tuple(sorted(
        issues,
        key=lambda issue: (
            issue.code,
            issue.scene_id or "",
            issue.character_id or "",
            issue.beat_ids,
            issue.shot_ids,
            issue.panel_ids,
            issue.message,
        ),
    ))
