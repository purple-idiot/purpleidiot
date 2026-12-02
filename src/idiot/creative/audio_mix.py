from dataclasses import dataclass
from fractions import Fraction
from math import isfinite
from typing import Optional, Tuple

from .models import EditSequence, MediaAssetCategory, TimelineTime, TimelineTrackType
from .rendering import RenderAssetReference


def _fraction(value):
    if not isinstance(value, TimelineTime):
        raise TypeError("timeline values must be TimelineTime instances")
    return Fraction(value.numerator, value.denominator)


@dataclass(frozen=True)
class AudioMixClip:
    """One immutable, resolved audio clip instruction in sequence time."""

    clip_id: str
    track_id: str
    asset_id: str
    timeline_start: Fraction
    source_in: Fraction
    source_out: Fraction
    gain_db: float
    pan: float
    fade_in: Optional[Fraction] = None
    fade_out: Optional[Fraction] = None

    def __post_init__(self):
        for name, value in (
            ("clip_id", self.clip_id),
            ("track_id", self.track_id),
            ("asset_id", self.asset_id),
        ):
            if not isinstance(value, str) or not value.strip():
                raise ValueError("{} must be a non-empty string".format(name))
        for name, value in (
            ("timeline_start", self.timeline_start),
            ("source_in", self.source_in),
            ("source_out", self.source_out),
        ):
            if not isinstance(value, Fraction) or value < 0:
                raise ValueError("{} must be a non-negative Fraction".format(name))
        if self.source_out <= self.source_in:
            raise ValueError("audio mix source range must have positive duration")
        if isinstance(self.gain_db, bool) or not isinstance(self.gain_db, (int, float)) or not isfinite(self.gain_db):
            raise ValueError("audio mix gain_db must be finite")
        if not -120.0 <= self.gain_db <= 48.0:
            raise ValueError("combined audio gain must be between -120 and 48 dB")
        if isinstance(self.pan, bool) or not isinstance(self.pan, (int, float)) or not isfinite(self.pan):
            raise ValueError("audio mix pan must be finite")
        if not -1.0 <= self.pan <= 1.0:
            raise ValueError("audio mix pan must be between -1 and 1")
        duration = self.source_out - self.source_in
        for name, value in (("fade_in", self.fade_in), ("fade_out", self.fade_out)):
            if value is not None and (not isinstance(value, Fraction) or value < 0 or value > duration):
                raise ValueError("{} must be a Fraction within the clip duration".format(name))
        if self.fade_in is not None and self.fade_out is not None:
            if self.fade_in + self.fade_out > duration:
                raise ValueError("combined fades must not exceed clip duration")
        object.__setattr__(self, "gain_db", float(self.gain_db))
        object.__setattr__(self, "pan", float(self.pan))

    @property
    def duration(self):
        return self.source_out - self.source_in

    @property
    def timeline_end(self):
        return self.timeline_start + self.duration


@dataclass(frozen=True)
class AudioMixPlan:
    """Deterministic stereo floating-point mix instructions for one sequence."""

    clips: Tuple[AudioMixClip, ...]
    duration: Fraction
    sample_rate: int = 48000
    channels: int = 2
    sample_format: str = "fltp"
    channel_layout: str = "stereo"

    def __post_init__(self):
        clips = tuple(self.clips)
        if any(not isinstance(item, AudioMixClip) for item in clips):
            raise TypeError("audio mix plan clips must be AudioMixClip instances")
        if not isinstance(self.duration, Fraction) or self.duration < 0:
            raise ValueError("audio mix duration must be a non-negative Fraction")
        if isinstance(self.sample_rate, bool) or not isinstance(self.sample_rate, int) or self.sample_rate not in (44100, 48000, 96000):
            raise ValueError("audio sample rate must be 44100, 48000, or 96000 Hz")
        if isinstance(self.channels, bool) or self.channels != 2:
            raise ValueError("initial audio mix output supports stereo only")
        if self.sample_format != "fltp" or self.channel_layout != "stereo":
            raise ValueError("initial audio mix output requires stereo planar float")
        if tuple(sorted(clips, key=lambda item: (item.timeline_start, item.track_id, item.clip_id))) != clips:
            raise ValueError("audio mix clips must be in deterministic timeline order")
        expected_duration = max((item.timeline_end for item in clips), default=Fraction(0))
        if self.duration != expected_duration:
            raise ValueError("audio mix duration must equal the final active clip end")
        object.__setattr__(self, "clips", clips)


def build_audio_mix_plan(sequence, assets, *, sample_rate=48000):
    """Build a provider-neutral audio mix plan from a sequence and exact asset manifest.

    The sequence is never mutated. Muted tracks are omitted. Gain is additive in dB;
    track and clip pan are additive and clamped to [-1, 1]. Audio clips may overlap.
    """
    if not isinstance(sequence, EditSequence):
        raise TypeError("sequence must be an EditSequence instance")
    manifest = tuple(assets)
    if any(not isinstance(item, RenderAssetReference) for item in manifest):
        raise TypeError("assets must contain RenderAssetReference instances")
    manifest_by_id = {item.asset_id: item for item in manifest}
    if len(manifest_by_id) != len(manifest):
        raise ValueError("audio mix asset manifest IDs must be unique")
    referenced_ids = {
        clip.asset_id
        for track in sequence.tracks
        for clip in track.clips
    }
    if set(manifest_by_id) != referenced_ids:
        raise ValueError("audio mix asset manifest must exactly match sequence references")

    planned = []
    for track in sequence.tracks:
        if track.track_type not in (TimelineTrackType.AUDIO, TimelineTrackType.VIDEO):
            raise ValueError("unsupported timeline track type")
        for clip in track.clips:
            reference = manifest_by_id.get(clip.asset_id)
            if reference is None:
                raise ValueError("timeline clip has no asset manifest entry")
            expected = (
                MediaAssetCategory.AUDIO
                if track.track_type is TimelineTrackType.AUDIO
                else (MediaAssetCategory.IMAGE, MediaAssetCategory.VIDEO)
            )
            if (
                reference.category not in expected
                if isinstance(expected, tuple)
                else reference.category is not expected
            ):
                raise ValueError("timeline asset category is incompatible with its track")
        if track.track_type is not TimelineTrackType.AUDIO or track.muted:
            continue
        for clip in track.clips:
            planned.append(AudioMixClip(
                clip_id=clip.clip_id,
                track_id=track.track_id,
                asset_id=clip.asset_id,
                timeline_start=_fraction(clip.timeline_start),
                source_in=_fraction(clip.source_in),
                source_out=_fraction(clip.source_out),
                gain_db=track.gain_db + clip.gain_db,
                pan=max(-1.0, min(1.0, track.pan + clip.pan)),
                fade_in=None if clip.fade_in is None else _fraction(clip.fade_in),
                fade_out=None if clip.fade_out is None else _fraction(clip.fade_out),
            ))
    planned.sort(key=lambda item: (item.timeline_start, item.track_id, item.clip_id))
    duration = max((item.timeline_end for item in planned), default=Fraction(0))
    return AudioMixPlan(
        clips=tuple(planned),
        duration=duration,
        sample_rate=sample_rate,
    )
