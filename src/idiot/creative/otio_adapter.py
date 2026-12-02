import importlib
import os
from fractions import Fraction
from pathlib import PurePosixPath
from urllib.parse import quote, unquote, urlsplit
from uuid import uuid4

from .models import (
    EditSequence,
    TimelineClip,
    TimelineTime,
    TimelineTrack,
    TimelineTrackType,
)


_METADATA_KEY = "purple_idiot"
_METADATA_VERSION = 1
_ASSET_SCHEME = "purple-idot"


class OTIOUnavailableError(ImportError):
    """Raised when the optional OpenTimelineIO dependency is unavailable."""


class OTIOInterchangeError(ValueError):
    """Raised when an OTIO timeline cannot be translated without data loss."""


def _load_otio():
    try:
        return importlib.import_module("opentimelineio")
    except ImportError as exc:
        raise OTIOUnavailableError(
            "OpenTimelineIO support requires the optional 'otio' extra"
        ) from exc


def _fraction(value):
    return Fraction(value.numerator, value.denominator)


def _fraction_metadata(value):
    return {"numerator": value.numerator, "denominator": value.denominator}


def _read_fraction(value, field_name):
    try:
        value = dict(value)
    except (TypeError, ValueError) as exc:
        raise OTIOInterchangeError("{} metadata must be an object".format(field_name)) from exc
    numerator = value.get("numerator")
    denominator = value.get("denominator")
    if (
        isinstance(numerator, bool)
        or not isinstance(numerator, int)
        or numerator < 0
        or isinstance(denominator, bool)
        or not isinstance(denominator, int)
        or denominator <= 0
    ):
        raise OTIOInterchangeError("{} metadata is not a valid rational value".format(field_name))
    return Fraction(numerator, denominator)


def _time_from_otio(value):
    if value is None:
        raise OTIOInterchangeError("OTIO clip is missing a source time range")
    rate = Fraction(str(value.rate)).limit_denominator(1000000000)
    amount = Fraction(str(value.value)).limit_denominator(1000000000)
    if rate <= 0 or amount < 0:
        raise OTIOInterchangeError("OTIO time must be non-negative with a positive rate")
    return amount / rate


def _metadata(item):
    metadata = getattr(item, "metadata", None)
    if metadata is None:
        return {}
    try:
        metadata = dict(metadata)
    except (TypeError, ValueError):
        return {}
    namespace = metadata.get(_METADATA_KEY)
    if namespace is None:
        return {}
    try:
        return dict(namespace)
    except (TypeError, ValueError):
        return {}


def _ensure_supported_metadata(item, label):
    metadata = getattr(item, "metadata", None)
    if metadata is None:
        return
    try:
        metadata = dict(metadata)
    except (TypeError, ValueError) as exc:
        raise OTIOInterchangeError("{} metadata must be an object".format(label)) from exc
    unknown = set(metadata) - {_METADATA_KEY}
    if unknown:
        raise OTIOInterchangeError(
            "{} contains metadata namespaces that this adapter cannot preserve".format(label)
        )
    namespace = metadata.get(_METADATA_KEY)
    if namespace is not None:
        try:
            namespace = dict(namespace)
        except (TypeError, ValueError) as exc:
            raise OTIOInterchangeError("{} Purple Idiot metadata must be an object".format(label)) from exc
        version = namespace.get("version")
        if version is not None and version != _METADATA_VERSION:
            raise OTIOInterchangeError("{} uses an unsupported Purple Idiot metadata version".format(label))


def _safe_relative_url(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("media URL must be a non-empty relative path")
    if "\\" in value or value.startswith("/"):
        raise ValueError("media URL must be a relative POSIX path")
    parsed = urlsplit(value)
    if parsed.scheme or parsed.netloc or parsed.query or parsed.fragment:
        raise ValueError("media URL must not contain a scheme, authority, query, or fragment")
    decoded = unquote(value)
    if "\\" in decoded:
        raise ValueError("media URL contains an unsafe path separator")
    path = PurePosixPath(decoded)
    if not path.parts or path.is_absolute() or any(part in ("", ".", "..") for part in path.parts):
        raise ValueError("media URL contains an unsafe path segment")
    return value


def _asset_url(asset_id, asset_urls):
    if asset_urls is not None and asset_id in asset_urls:
        return _safe_relative_url(asset_urls[asset_id])
    return "{}://asset/{}".format(_ASSET_SCHEME, quote(asset_id, safe=""))


def _allocate_lanes(track):
    clips = sorted(
        track.clips,
        key=lambda clip: (
            _fraction(clip.timeline_start),
            _fraction(clip.timeline_start) + _fraction(clip.duration),
            clip.clip_id,
        ),
    )
    lanes = []
    if not clips:
        return [{"end": Fraction(0), "clips": []}]
    for clip in clips:
        start = _fraction(clip.timeline_start)
        end = start + _fraction(clip.duration)
        lane_index = next(
            (index for index, lane in enumerate(lanes) if lane["end"] <= start),
            None,
        )
        if lane_index is None:
            lane_index = len(lanes)
            lanes.append({"end": end, "clips": []})
        lanes[lane_index]["clips"].append(clip)
        lanes[lane_index]["end"] = end
    return lanes


class OpenTimelineIOAdapter:
    """Optional OTIO interchange adapter with exact Purple Idiot round-trip metadata."""

    adapter_id = "opentimelineio"
    interchange_format = "otio"
    supports_import = True
    supports_export = True

    @classmethod
    def is_available(cls):
        try:
            _load_otio()
            return True
        except OTIOUnavailableError:
            return False

    def export_sequence(self, sequence, *, asset_urls=None, project_id=None):
        if not isinstance(sequence, EditSequence):
            raise TypeError("sequence must be an EditSequence instance")
        otio = _load_otio()
        rate = float(sequence.frame_rate_numerator) / float(sequence.frame_rate_denominator)
        if rate <= 0:
            raise OTIOInterchangeError("sequence frame rate must be positive")

        referenced_ids = {
            clip.asset_id
            for track in sequence.tracks
            for clip in track.clips
        }
        if asset_urls is not None:
            if not isinstance(asset_urls, dict):
                raise TypeError("asset_urls must be a mapping of asset IDs to relative paths")
            unknown = set(asset_urls) - referenced_ids
            if unknown:
                raise ValueError("asset_urls contains IDs not referenced by the sequence")

        def rational_time(seconds):
            return otio.opentime.RationalTime(
                value=float(seconds * Fraction(str(rate))),
                rate=rate,
            )

        otio_tracks = []
        for source_index, source_track in enumerate(sequence.tracks):
            if source_track.track_type is TimelineTrackType.VIDEO:
                kind = otio.schema.Track.Kind.Video
            elif source_track.track_type is TimelineTrackType.AUDIO:
                kind = otio.schema.Track.Kind.Audio
            else:
                raise OTIOInterchangeError("unsupported Creative timeline track type")
            lanes = _allocate_lanes(source_track)
            if source_track.track_type is TimelineTrackType.VIDEO and len(lanes) > 1:
                raise OTIOInterchangeError("overlapping video clips cannot be exported to OTIO")
            for lane_index, lane in enumerate(lanes):
                lane_name = source_track.name
                if len(lanes) > 1:
                    lane_name = "{} [lane {}]".format(source_track.name, lane_index + 1)
                track_metadata = {
                    "version": _METADATA_VERSION,
                    "track_id": source_track.track_id,
                    "source_track_id": source_track.track_id,
                    "source_track_name": source_track.name,
                    "source_track_index": source_index,
                    "lane_index": lane_index,
                    "lane_count": len(lanes),
                    "track_type": source_track.track_type.value,
                    "gain_db": source_track.gain_db,
                    "pan": source_track.pan,
                    "muted": source_track.muted,
                }
                otio_track = otio.schema.Track(
                    name=lane_name,
                    kind=kind,
                    metadata={_METADATA_KEY: track_metadata},
                )
                cursor = Fraction(0)
                for clip in lane["clips"]:
                    start = _fraction(clip.timeline_start)
                    if start < cursor:
                        raise OTIOInterchangeError("OTIO lane allocation produced overlapping clips")
                    if start > cursor:
                        gap_duration = start - cursor
                        otio_track.append(otio.schema.Gap(
                            name="",
                            duration=rational_time(gap_duration),
                            metadata={
                                _METADATA_KEY: {
                                    "gap_duration": _fraction_metadata(gap_duration)
                                }
                            },
                        ))
                    duration = _fraction(clip.duration)
                    clip_metadata = {
                        "version": _METADATA_VERSION,
                        "clip_id": clip.clip_id,
                        "asset_id": clip.asset_id,
                        "timeline_start": _fraction_metadata(start),
                        "source_in": _fraction_metadata(_fraction(clip.source_in)),
                        "source_out": _fraction_metadata(_fraction(clip.source_out)),
                        "gain_db": clip.gain_db,
                        "pan": clip.pan,
                        "fade_in": None if clip.fade_in is None else _fraction_metadata(_fraction(clip.fade_in)),
                        "fade_out": None if clip.fade_out is None else _fraction_metadata(_fraction(clip.fade_out)),
                    }
                    media_reference = otio.schema.ExternalReference(
                        target_url=_asset_url(clip.asset_id, asset_urls)
                    )
                    otio_track.append(otio.schema.Clip(
                        name=clip.clip_id,
                        media_reference=media_reference,
                        source_range=otio.opentime.TimeRange(
                            start_time=rational_time(_fraction(clip.source_in)),
                            duration=rational_time(duration),
                        ),
                        metadata={_METADATA_KEY: clip_metadata},
                    ))
                    cursor = start + duration
                otio_tracks.append(otio_track)

        timeline_metadata = {
            "version": _METADATA_VERSION,
            "project_id": project_id,
            "sequence_id": sequence.sequence_id,
            "frame_rate_numerator": sequence.frame_rate_numerator,
            "frame_rate_denominator": sequence.frame_rate_denominator,
        }
        timeline = otio.schema.Timeline(
            name=sequence.name,
            metadata={_METADATA_KEY: timeline_metadata},
        )
        for otio_track in otio_tracks:
            timeline.tracks.append(otio_track)
        return timeline

    def import_sequence(
        self,
        timeline,
        *,
        asset_resolver=None,
        fallback_frame_rate_numerator=None,
        fallback_frame_rate_denominator=1,
    ):
        otio = _load_otio()
        if not isinstance(timeline, otio.schema.Timeline):
            raise TypeError("timeline must be an opentimelineio.schema.Timeline")
        _ensure_supported_metadata(timeline, "OTIO timeline")
        global_start = getattr(timeline, "global_start_time", None)
        if global_start is not None and _time_from_otio(global_start) != 0:
            raise OTIOInterchangeError("non-zero OTIO global start time is not supported")
        timeline_metadata = _metadata(timeline)
        numerator = timeline_metadata.get("frame_rate_numerator")
        denominator = timeline_metadata.get("frame_rate_denominator")
        if numerator is None or denominator is None:
            numerator = fallback_frame_rate_numerator
            denominator = fallback_frame_rate_denominator
        if (
            isinstance(numerator, bool)
            or not isinstance(numerator, int)
            or numerator <= 0
            or isinstance(denominator, bool)
            or not isinstance(denominator, int)
            or denominator <= 0
        ):
            raise OTIOInterchangeError(
                "timeline frame rate is missing; supply a positive rational fallback"
            )

        grouped = {}
        for otio_track_index, otio_track in enumerate(timeline.tracks):
            if not isinstance(otio_track, otio.schema.Track):
                raise OTIOInterchangeError("timeline stack contains an unsupported item")
            if getattr(otio_track, "enabled", True) is False:
                raise OTIOInterchangeError("disabled OTIO tracks are not supported")
            _ensure_supported_metadata(otio_track, "OTIO track")
            if getattr(otio_track, "effects", ()) or getattr(otio_track, "markers", ()):
                raise OTIOInterchangeError("OTIO track effects and markers are not supported")
            track_metadata = _metadata(otio_track)
            track_type_value = track_metadata.get("track_type")
            if track_type_value is None:
                kind = otio_track.kind
                kind_value = str(getattr(kind, "value", kind)).lower()
                if kind_value == "audio":
                    track_type_value = "audio"
                elif kind_value == "video":
                    track_type_value = "video"
                else:
                    raise OTIOInterchangeError("OTIO track kind is unsupported")
            try:
                track_type = TimelineTrackType(track_type_value)
            except (TypeError, ValueError) as exc:
                raise OTIOInterchangeError("OTIO track kind is unsupported") from exc

            source_track_id = track_metadata.get("source_track_id") or track_metadata.get("track_id")
            if not isinstance(source_track_id, str) or not source_track_id.strip():
                source_track_id = str(uuid4())
            source_index = track_metadata.get("source_track_index", otio_track_index)
            if isinstance(source_index, bool) or not isinstance(source_index, int) or source_index < 0:
                raise OTIOInterchangeError("OTIO source track order metadata is invalid")
            group = grouped.setdefault(source_track_id, {
                "source_index": source_index,
                "name": track_metadata.get("source_track_name") or otio_track.name,
                "track_type": track_type,
                "gain_db": track_metadata.get("gain_db", 0.0),
                "pan": track_metadata.get("pan", 0.0),
                "muted": track_metadata.get("muted", False),
                "clips": [],
            })
            if group["track_type"] is not track_type:
                raise OTIOInterchangeError("OTIO lanes for a source track have conflicting kinds")
            for key, metadata_key in (
                ("gain_db", "gain_db"),
                ("pan", "pan"),
                ("muted", "muted"),
            ):
                if metadata_key in track_metadata and group[key] != track_metadata[metadata_key]:
                    raise OTIOInterchangeError("OTIO lanes for a source track have conflicting controls")

            cursor = Fraction(0)
            for item in otio_track:
                if isinstance(item, otio.schema.Gap):
                    _ensure_supported_metadata(item, "OTIO gap")
                    gap_metadata = _metadata(item)
                    exact_gap = gap_metadata.get("gap_duration")
                    cursor += (
                        _read_fraction(exact_gap, "gap_duration")
                        if exact_gap is not None
                        else _time_from_otio(item.duration())
                    )
                    continue
                if not isinstance(item, otio.schema.Clip):
                    raise OTIOInterchangeError(
                        "OTIO track contains an unsupported item; transitions and effects are not imported"
                    )

                if getattr(item, "enabled", True) is False:
                    raise OTIOInterchangeError("disabled OTIO clips are not supported")
                _ensure_supported_metadata(item, "OTIO clip")
                if getattr(item, "effects", ()) or getattr(item, "markers", ()):
                    raise OTIOInterchangeError("OTIO clip effects and markers are not supported")
                clip_metadata = _metadata(item)
                source_range = item.source_range
                if source_range is None:
                    raise OTIOInterchangeError("OTIO clip is missing a source range")
                duration = _time_from_otio(source_range.duration)
                exact_start = clip_metadata.get("timeline_start")
                timeline_start = (
                    _read_fraction(exact_start, "timeline_start")
                    if exact_start is not None else cursor
                )
                exact_source_in = clip_metadata.get("source_in")
                source_in = (
                    _read_fraction(exact_source_in, "source_in")
                    if exact_source_in is not None
                    else _time_from_otio(source_range.start_time)
                )
                exact_source_out = clip_metadata.get("source_out")
                source_out = (
                    _read_fraction(exact_source_out, "source_out")
                    if exact_source_out is not None
                    else source_in + duration
                )
                if source_out - source_in != duration and exact_source_out is None:
                    raise OTIOInterchangeError("OTIO source range is inconsistent")

                asset_id = clip_metadata.get("asset_id")
                reference = item.media_reference
                if reference is not None:
                    _ensure_supported_metadata(reference, "OTIO media reference")
                target_url = getattr(reference, "target_url", "") if reference is not None else ""
                if not isinstance(asset_id, str) or not asset_id.strip():
                    parsed = urlsplit(target_url)
                    if parsed.scheme == _ASSET_SCHEME and parsed.netloc == "asset":
                        asset_id = unquote(parsed.path.lstrip("/"))
                    elif callable(asset_resolver):
                        asset_id = asset_resolver(target_url)
                    else:
                        raise OTIOInterchangeError(
                            "external OTIO media requires Purple Idiot asset metadata or an asset_resolver"
                        )
                if not isinstance(asset_id, str) or not asset_id.strip():
                    raise OTIOInterchangeError("asset_resolver must return a non-empty asset ID")

                clip_id = clip_metadata.get("clip_id")
                if not isinstance(clip_id, str) or not clip_id.strip():
                    clip_id = str(uuid4())
                fade_in_data = clip_metadata.get("fade_in")
                fade_out_data = clip_metadata.get("fade_out")
                group["clips"].append(TimelineClip(
                    clip_id=clip_id,
                    asset_id=asset_id,
                    timeline_start=TimelineTime(timeline_start.numerator, timeline_start.denominator),
                    source_in=TimelineTime(source_in.numerator, source_in.denominator),
                    source_out=TimelineTime(source_out.numerator, source_out.denominator),
                    gain_db=clip_metadata.get("gain_db", 0.0),
                    pan=clip_metadata.get("pan", 0.0),
                    fade_in=None if fade_in_data is None else TimelineTime(
                        *_read_fraction(fade_in_data, "fade_in").as_integer_ratio()
                    ),
                    fade_out=None if fade_out_data is None else TimelineTime(
                        *_read_fraction(fade_out_data, "fade_out").as_integer_ratio()
                    ),
                ))
                cursor = timeline_start + duration

        tracks = []
        ordered_groups = sorted(
            grouped.items(),
            key=lambda pair: (pair[1]["source_index"], pair[0]),
        )
        seen_clip_ids = set()
        for track_id, group in ordered_groups:
            clips = tuple(sorted(
                group["clips"],
                key=lambda clip: (_fraction(clip.timeline_start), clip.clip_id),
            ))
            for clip in clips:
                if clip.clip_id in seen_clip_ids:
                    raise OTIOInterchangeError("OTIO timeline contains duplicate Creative clip IDs")
                seen_clip_ids.add(clip.clip_id)
            tracks.append(TimelineTrack(
                track_id=track_id,
                name=group["name"],
                track_type=group["track_type"],
                clips=clips,
                gain_db=group["gain_db"],
                pan=group["pan"],
                muted=group["muted"],
            ))
        sequence_id = timeline_metadata.get("sequence_id")
        if not isinstance(sequence_id, str) or not sequence_id.strip():
            sequence_id = str(uuid4())
        return EditSequence(
            sequence_id=sequence_id,
            name=timeline.name or "Imported sequence",
            frame_rate_numerator=numerator,
            frame_rate_denominator=denominator,
            tracks=tuple(tracks),
        )

    def write_to_file(self, sequence, path, *, asset_urls=None, project_id=None):
        if not isinstance(path, (str, os.PathLike)) or not os.fspath(path):
            raise ValueError("destination path must be non-empty")
        otio = _load_otio()
        timeline = self.export_sequence(
            sequence,
            asset_urls=asset_urls,
            project_id=project_id,
        )
        try:
            otio.adapters.write_to_file(timeline, os.fspath(path))
        except Exception as exc:
            raise OTIOInterchangeError("unable to write OTIO timeline") from exc
        return os.fspath(path)

    def read_from_file(self, path, **kwargs):
        if not isinstance(path, (str, os.PathLike)) or not os.fspath(path):
            raise ValueError("source path must be non-empty")
        otio = _load_otio()
        try:
            timeline = otio.adapters.read_from_file(os.fspath(path))
        except Exception as exc:
            raise OTIOInterchangeError("unable to read OTIO timeline") from exc
        return self.import_sequence(timeline, **kwargs)
