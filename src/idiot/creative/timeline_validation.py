from dataclasses import dataclass
from fractions import Fraction
from typing import Optional, Tuple

from .models import (
    CreativeProject,
    EditSequence,
    MediaAsset,
    MediaAssetCategory,
    TimelineClip,
    TimelineTime,
    TimelineTrack,
    TimelineTrackType,
)


@dataclass(frozen=True)
class TimelineIssue:
    """A deterministic, non-mutating timeline integrity finding."""

    code: str
    message: str
    sequence_id: Optional[str] = None
    track_id: Optional[str] = None
    clip_id: Optional[str] = None
    asset_id: Optional[str] = None

    def __post_init__(self):
        if not isinstance(self.code, str) or not self.code.strip():
            raise ValueError("timeline issue code must be non-empty")
        if not isinstance(self.message, str) or not self.message.strip():
            raise ValueError("timeline issue message must be non-empty")


def _identifier(value):
    return isinstance(value, str) and bool(value.strip())


def _time_fraction(value):
    if not isinstance(value, TimelineTime):
        return None
    numerator = value.numerator
    denominator = value.denominator
    if (
        isinstance(numerator, bool)
        or not isinstance(numerator, int)
        or numerator < 0
        or isinstance(denominator, bool)
        or not isinstance(denominator, int)
        or denominator <= 0
    ):
        return None
    return Fraction(numerator, denominator)


def validate_timeline(project: CreativeProject) -> Tuple[TimelineIssue, ...]:
    """Return stable timeline integrity findings without mutating the project."""
    if not isinstance(project, CreativeProject):
        raise TypeError("project must be a CreativeProject instance")

    issues = []
    sequence_ids = set()
    track_ids = set()
    clip_ids = set()
    assets = {
        asset.asset_id: asset
        for asset in tuple(project.assets)
        if isinstance(asset, MediaAsset) and _identifier(asset.asset_id)
    }

    for sequence in tuple(project.sequences):
        if not isinstance(sequence, EditSequence):
            issues.append(TimelineIssue(
                code="invalid_sequence_record",
                message="Project contains a malformed edit sequence record.",
            ))
            continue

        sequence_id = sequence.sequence_id if _identifier(sequence.sequence_id) else None
        if sequence_id is None or not _identifier(sequence.name):
            issues.append(TimelineIssue(
                code="invalid_sequence_record",
                message="An edit sequence has an invalid ID or name.",
                sequence_id=sequence_id,
            ))
        if sequence_id is not None:
            if sequence_id in sequence_ids:
                issues.append(TimelineIssue(
                    code="duplicate_sequence_id",
                    message="Project contains duplicate sequence IDs.",
                    sequence_id=sequence_id,
                ))
            sequence_ids.add(sequence_id)

        numerator = sequence.frame_rate_numerator
        denominator = sequence.frame_rate_denominator
        if (
            isinstance(numerator, bool)
            or not isinstance(numerator, int)
            or numerator <= 0
            or isinstance(denominator, bool)
            or not isinstance(denominator, int)
            or denominator <= 0
        ):
            issues.append(TimelineIssue(
                code="invalid_frame_rate",
                message="Sequence frame rate must be a positive rational value.",
                sequence_id=sequence_id,
            ))

        tracks = sequence.tracks
        if not isinstance(tracks, tuple):
            issues.append(TimelineIssue(
                code="invalid_tracks_collection",
                message="Sequence tracks must be stored as an ordered tuple.",
                sequence_id=sequence_id,
            ))
            try:
                tracks = tuple(tracks)
            except TypeError:
                tracks = ()

        for track in tracks:
            if not isinstance(track, TimelineTrack):
                issues.append(TimelineIssue(
                    code="invalid_track_record",
                    message="Sequence contains a malformed timeline track.",
                    sequence_id=sequence_id,
                ))
                continue

            track_id = track.track_id if _identifier(track.track_id) else None
            if track_id is None or not _identifier(track.name):
                issues.append(TimelineIssue(
                    code="invalid_track_record",
                    message="A timeline track has an invalid ID or name.",
                    sequence_id=sequence_id,
                    track_id=track_id,
                ))
            if track_id is not None:
                if track_id in track_ids:
                    issues.append(TimelineIssue(
                        code="duplicate_track_id",
                        message="Project contains duplicate timeline track IDs.",
                        sequence_id=sequence_id,
                        track_id=track_id,
                    ))
                track_ids.add(track_id)

            if not isinstance(track.track_type, TimelineTrackType):
                issues.append(TimelineIssue(
                    code="invalid_track_type",
                    message="Timeline track type is not supported.",
                    sequence_id=sequence_id,
                    track_id=track_id,
                ))

            clips = track.clips
            if not isinstance(clips, tuple):
                issues.append(TimelineIssue(
                    code="invalid_clips_collection",
                    message="Track clips must be stored as an ordered tuple.",
                    sequence_id=sequence_id,
                    track_id=track_id,
                ))
                try:
                    clips = tuple(clips)
                except TypeError:
                    clips = ()

            timed_clips = []
            for clip in clips:
                if not isinstance(clip, TimelineClip):
                    issues.append(TimelineIssue(
                        code="invalid_clip_record",
                        message="Timeline track contains a malformed clip.",
                        sequence_id=sequence_id,
                        track_id=track_id,
                    ))
                    continue

                clip_id = clip.clip_id if _identifier(clip.clip_id) else None
                asset_id = clip.asset_id if _identifier(clip.asset_id) else None
                if clip_id is None or asset_id is None:
                    issues.append(TimelineIssue(
                        code="invalid_clip_record",
                        message="A timeline clip has an invalid clip or asset ID.",
                        sequence_id=sequence_id,
                        track_id=track_id,
                        clip_id=clip_id,
                        asset_id=asset_id,
                    ))
                if clip_id is not None:
                    if clip_id in clip_ids:
                        issues.append(TimelineIssue(
                            code="duplicate_clip_id",
                            message="Project contains duplicate timeline clip IDs.",
                            sequence_id=sequence_id,
                            track_id=track_id,
                            clip_id=clip_id,
                            asset_id=asset_id,
                        ))
                    clip_ids.add(clip_id)

                asset = assets.get(asset_id)
                if asset is None:
                    issues.append(TimelineIssue(
                        code="dangling_asset_reference",
                        message="Timeline clip references an asset outside the project.",
                        sequence_id=sequence_id,
                        track_id=track_id,
                        clip_id=clip_id,
                        asset_id=asset_id,
                    ))
                elif isinstance(track.track_type, TimelineTrackType):
                    if track.track_type is TimelineTrackType.VIDEO:
                        compatible = asset.category in (
                            MediaAssetCategory.IMAGE,
                            MediaAssetCategory.VIDEO,
                        )
                    else:
                        compatible = asset.category is MediaAssetCategory.AUDIO
                    if not compatible:
                        issues.append(TimelineIssue(
                            code="incompatible_asset_track_type",
                            message="Timeline asset category is incompatible with its track type.",
                            sequence_id=sequence_id,
                            track_id=track_id,
                            clip_id=clip_id,
                            asset_id=asset_id,
                        ))

                timeline_start = _time_fraction(clip.timeline_start)
                source_in = _time_fraction(clip.source_in)
                source_out = _time_fraction(clip.source_out)
                if timeline_start is None:
                    issues.append(TimelineIssue(
                        code="invalid_timeline_start",
                        message="Timeline clip start must be a non-negative rational time.",
                        sequence_id=sequence_id,
                        track_id=track_id,
                        clip_id=clip_id,
                        asset_id=asset_id,
                    ))
                if source_in is None or source_out is None or (
                    source_in is not None and source_out is not None
                    and source_out <= source_in
                ):
                    issues.append(TimelineIssue(
                        code="invalid_source_range",
                        message="Timeline clip source range must be a positive rational interval.",
                        sequence_id=sequence_id,
                        track_id=track_id,
                        clip_id=clip_id,
                        asset_id=asset_id,
                    ))
                if (
                    timeline_start is not None
                    and source_in is not None
                    and source_out is not None
                    and source_out > source_in
                ):
                    timed_clips.append((
                        clip,
                        timeline_start,
                        timeline_start + source_out - source_in,
                    ))

            for previous, current in zip(timed_clips, timed_clips[1:]):
                if current[1] < previous[1]:
                    issues.append(TimelineIssue(
                        code="clips_out_of_order",
                        message="Timeline clips must be ordered by timeline start.",
                        sequence_id=sequence_id,
                        track_id=track_id,
                        clip_id=current[0].clip_id,
                        asset_id=current[0].asset_id,
                    ))

            ordered = sorted(timed_clips, key=lambda item: item[1])
            for clip, start, end in timed_clips:
                duration = end - start
                fade_in = _time_fraction(clip.fade_in) if clip.fade_in is not None else None
                fade_out = _time_fraction(clip.fade_out) if clip.fade_out is not None else None
                if (clip.fade_in is not None and fade_in is None) or (clip.fade_out is not None and fade_out is None) or (fade_in is not None and fade_in > duration) or (fade_out is not None and fade_out > duration) or (fade_in is not None and fade_out is not None and fade_in + fade_out > duration):
                    issues.append(TimelineIssue(
                        code="invalid_audio_fade_duration",
                        message="Clip fade durations must be valid and must not exceed the clip duration.",
                        sequence_id=sequence_id,
                        track_id=track_id,
                        clip_id=clip.clip_id,
                        asset_id=clip.asset_id,
                    ))
            for previous, current in zip(ordered, ordered[1:]):
                if track.track_type is TimelineTrackType.AUDIO:
                    continue
                if current[1] < previous[2]:
                    issues.append(TimelineIssue(
                        code="overlapping_clips",
                        message="Timeline clips on the same track must not overlap.",
                        sequence_id=sequence_id,
                        track_id=track_id,
                        clip_id=current[0].clip_id,
                        asset_id=current[0].asset_id,
                    ))

    return tuple(sorted(
        issues,
        key=lambda issue: (
            issue.code,
            issue.sequence_id or "",
            issue.track_id or "",
            issue.clip_id or "",
            issue.asset_id or "",
            issue.message,
        ),
    ))
