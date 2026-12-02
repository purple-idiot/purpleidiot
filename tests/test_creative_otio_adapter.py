import os
import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction

try:
    import opentimelineio as otio
except ImportError:
    otio = None

from idiot.creative import (
    EditSequence,
    MediaAssetCategory,
    OpenTimelineIOAdapter,
    OTIOInterchangeError,
    TimelineClip,
    TimelineTime,
    TimelineTrack,
)


@unittest.skipIf(otio is None, "OpenTimelineIO optional dependency is not installed")
class OpenTimelineIOAdapterTests(unittest.TestCase):
    def setUp(self):
        self.adapter = OpenTimelineIOAdapter()
        self.sequence = EditSequence(
            sequence_id="sequence-main",
            name="Main sequence",
            frame_rate_numerator=30000,
            frame_rate_denominator=1001,
            tracks=(
                TimelineTrack(
                    track_id="video-track",
                    name="Picture",
                    track_type="video",
                    clips=(TimelineClip(
                        clip_id="video-clip",
                        asset_id="video-asset",
                        timeline_start=TimelineTime(0),
                        source_in=TimelineTime(1, 2),
                        source_out=TimelineTime(5, 2),
                    ),),
                ),
                TimelineTrack(
                    track_id="audio-track",
                    name="Music",
                    track_type="audio",
                    gain_db=-3,
                    pan=0.25,
                    clips=(
                        TimelineClip(
                            clip_id="music-a",
                            asset_id="audio-asset",
                            timeline_start=TimelineTime(0),
                            source_in=TimelineTime(1, 4),
                            source_out=TimelineTime(13, 4),
                            gain_db=-6,
                            pan=-0.25,
                            fade_in=TimelineTime(1, 4),
                            fade_out=TimelineTime(1, 2),
                        ),
                        TimelineClip(
                            clip_id="music-b",
                            asset_id="audio-asset",
                            timeline_start=TimelineTime(1),
                            source_in=TimelineTime(0),
                            source_out=TimelineTime(2),
                            gain_db=2,
                            pan=0.1,
                        ),
                    ),
                ),
            ),
        )

    def test_round_trip_preserves_exact_times_controls_and_overlapping_audio(self):
        timeline = self.adapter.export_sequence(
            self.sequence,
            project_id="project-main",
        )
        self.assertEqual(timeline.metadata["purple_idiot"]["project_id"], "project-main")
        self.assertEqual(len(timeline.tracks), 3)
        audio_tracks = [
            track for track in timeline.tracks
            if track.metadata["purple_idiot"]["track_type"] == "audio"
        ]
        self.assertEqual(len(audio_tracks), 2)
        self.assertTrue(
            audio_tracks[0][0].media_reference.target_url.startswith(
                "purple-idot://asset/"
            )
        )

        restored = self.adapter.import_sequence(timeline)
        self.assertEqual(restored.sequence_id, self.sequence.sequence_id)
        self.assertEqual(restored.frame_rate_numerator, 30000)
        self.assertEqual(restored.frame_rate_denominator, 1001)
        self.assertEqual([track.track_id for track in restored.tracks], [
            "video-track", "audio-track"
        ])
        restored_audio = restored.tracks[1]
        self.assertEqual(restored_audio.name, "Music")
        self.assertEqual(restored_audio.gain_db, -3.0)
        self.assertEqual(restored_audio.pan, 0.25)
        self.assertEqual(len(restored_audio.clips), 2)
        self.assertEqual(
            [clip.clip_id for clip in restored_audio.clips],
            ["music-a", "music-b"],
        )
        self.assertEqual(restored_audio.clips[0].timeline_start, TimelineTime(0))
        self.assertEqual(restored_audio.clips[1].timeline_start, TimelineTime(1))
        self.assertEqual(restored_audio.clips[0].source_in, TimelineTime(1, 4))
        self.assertEqual(restored_audio.clips[0].source_out, TimelineTime(13, 4))
        self.assertEqual(restored_audio.clips[0].fade_in, TimelineTime(1, 4))
        self.assertEqual(restored_audio.clips[0].fade_out, TimelineTime(1, 2))
        self.assertEqual(restored_audio.clips[0].gain_db, -6.0)
        self.assertEqual(restored_audio.clips[1].pan, 0.1)

    def test_relative_asset_urls_reject_absolute_and_traversal_paths(self):
        for value in ("/absolute/media.wav", "../outside.wav", "C:\\media\\source.wav", "https://example.com/media.wav"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    self.adapter.export_sequence(
                        self.sequence,
                        asset_urls={"audio-asset": value},
                    )

    def test_foreign_otio_media_requires_resolver(self):
        clip = otio.schema.Clip(
            name="External dialogue",
            media_reference=otio.schema.ExternalReference(
                target_url="media/dialogue.wav"
            ),
            source_range=otio.opentime.TimeRange(
                start_time=otio.opentime.RationalTime(0, 24),
                duration=otio.opentime.RationalTime(48, 24),
            ),
        )
        track = otio.schema.Track(name="Dialogue", kind=otio.schema.Track.Kind.Audio, children=[clip])
        timeline = otio.schema.Timeline(
            name="Foreign",
            tracks=otio.schema.Stack(name="tracks", children=[track]),
        )
        with self.assertRaises(OTIOInterchangeError):
            self.adapter.import_sequence(
                timeline,
                fallback_frame_rate_numerator=24,
            )
        imported = self.adapter.import_sequence(
            timeline,
            fallback_frame_rate_numerator=24,
            asset_resolver=lambda target_url: "resolved-audio",
        )
        self.assertEqual(imported.tracks[0].clips[0].asset_id, "resolved-audio")
        self.assertEqual(imported.tracks[0].clips[0].duration, TimelineTime(2))

    def test_file_write_and_read_round_trip(self):
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "sequence.otio")
            self.adapter.write_to_file(self.sequence, path)
            self.assertTrue(os.path.isfile(path))
            restored = self.adapter.read_from_file(path)
            self.assertEqual(restored.sequence_id, self.sequence.sequence_id)
            self.assertEqual(len(restored.tracks[1].clips), 2)

    def test_core_import_does_not_eagerly_load_optional_otio(self):
        code = (
            "import sys; import idiot.creative; "
            "assert 'opentimelineio' not in sys.modules"
        )
        subprocess.run([sys.executable, "-c", code], check=True)


if __name__ == "__main__":
    unittest.main()
