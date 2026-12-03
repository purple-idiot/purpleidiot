import unittest

from idiot.creative import (
    CreativeProject,
    EditSequence,
    MediaAsset,
    TimelineClip,
    TimelineTime,
    TimelineTrack,
    TimelineTrackType,
    project_from_dict,
    project_to_dict,
    validate_timeline,
)


class CreativeTimelineModelTests(unittest.TestCase):
    def setUp(self):
        self.project = CreativeProject(title="Timeline")
        self.asset = self.project.add_asset(
            MediaAsset(display_name="Footage", category="video")
        )
        self.audio_asset = self.project.add_asset(
            MediaAsset(display_name="Dialogue", category="audio")
        )

    def test_timeline_time_normalizes_and_supports_exact_arithmetic(self):
        half = TimelineTime(30, 60)
        quarter = TimelineTime(1, 4)
        self.assertEqual(half, TimelineTime(1, 2))
        self.assertEqual(half + quarter, TimelineTime(3, 4))
        self.assertEqual(half - quarter, TimelineTime(1, 4))
        self.assertLess(quarter, half)

    def test_timeline_time_rejects_invalid_integer_values(self):
        for numerator, denominator in ((-1, 1), (1, 0), (True, 1), (1, False), (1.5, 2)):
            with self.subTest(numerator=numerator, denominator=denominator):
                with self.assertRaises(ValueError):
                    TimelineTime(numerator, denominator)

    def test_clip_requires_positive_source_range_and_typed_times(self):
        with self.assertRaises(ValueError):
            TimelineClip(
                asset_id=self.asset.asset_id,
                timeline_start=TimelineTime(0),
                source_in=TimelineTime(2),
                source_out=TimelineTime(1),
            )
        with self.assertRaises(TypeError):
            TimelineClip(
                asset_id=self.asset.asset_id,
                timeline_start=0,
                source_in=TimelineTime(0),
                source_out=TimelineTime(1),
            )

    def test_sequence_normalizes_fractional_frame_rate(self):
        sequence = EditSequence(
            name="Main edit",
            frame_rate_numerator=60000,
            frame_rate_denominator=2002,
        )
        self.assertEqual(sequence.frame_rate_numerator, 30000)
        self.assertEqual(sequence.frame_rate_denominator, 1001)

    def test_project_integrates_ordered_sequence_track_and_clips(self):
        first = TimelineClip(
            asset_id=self.asset.asset_id,
            timeline_start=TimelineTime(0),
            source_in=TimelineTime(0),
            source_out=TimelineTime(5, 2),
        )
        track = TimelineTrack(name="Video 1", track_type="video", clips=(first,))
        sequence = EditSequence(
            name="Main edit",
            frame_rate_numerator=24,
            tracks=(track,),
        )
        self.project.add_sequence(sequence)
        self.assertIs(self.project.sequences[0], sequence)
        self.assertIs(self.project.sequences[0].tracks[0].clips[0], first)
        self.assertEqual(first.duration, TimelineTime(5, 2))
        with self.assertRaises(ValueError):
            self.project.add_sequence(sequence)

    def test_schema_v8_round_trip_preserves_audio_controls_and_rational_timeline_order(self):
        clips = (
            TimelineClip(
                asset_id=self.asset.asset_id,
                timeline_start=TimelineTime(0),
                source_in=TimelineTime(1, 4),
                source_out=TimelineTime(9, 4),
            ),
            TimelineClip(
                asset_id=self.asset.asset_id,
                timeline_start=TimelineTime(3),
                source_in=TimelineTime(0),
                source_out=TimelineTime(1, 2),
            ),
        )
        sequence = EditSequence(
            name="Sequence A",
            frame_rate_numerator=30000,
            frame_rate_denominator=1001,
            tracks=(
                TimelineTrack(name="V1", track_type=TimelineTrackType.VIDEO, clips=clips),
                TimelineTrack(name="A1", track_type=TimelineTrackType.AUDIO),
            ),
        )
        self.project.add_sequence(sequence)
        document = project_to_dict(self.project)
        self.assertEqual(document["schema_version"], 9)
        restored = project_from_dict(document)
        self.assertEqual(project_to_dict(restored), document)
        self.assertEqual(
            [clip.timeline_start for clip in restored.sequences[0].tracks[0].clips],
            [TimelineTime(0), TimelineTime(3)],
        )


    def test_audio_track_allows_overlapping_clips_and_round_trips_controls(self):
        first = TimelineClip(
            asset_id=self.audio_asset.asset_id,
            timeline_start=TimelineTime(0),
            source_in=TimelineTime(0),
            source_out=TimelineTime(4),
            gain_db=-12,
        )
        second = TimelineClip(
            asset_id=self.audio_asset.asset_id,
            timeline_start=TimelineTime(2),
            source_in=TimelineTime(0),
            source_out=TimelineTime(3),
            gain_db=3,
        )
        track = TimelineTrack(
            name="Music",
            track_type="audio",
            clips=(first, second),
            gain_db=-2,
            muted=False,
        )
        self.project.add_sequence(EditSequence(
            name="Mix",
            frame_rate_numerator=24,
            tracks=(track,),
        ))
        self.assertEqual(validate_timeline(self.project), ())
        restored = project_from_dict(project_to_dict(self.project))
        restored_track = restored.sequences[0].tracks[0]
        self.assertEqual(restored_track.gain_db, -2.0)
        self.assertFalse(restored_track.muted)
        self.assertEqual([clip.gain_db for clip in restored_track.clips], [-12.0, 3.0])

    def test_audio_controls_reject_invalid_ranges_and_types(self):
        base = dict(
            asset_id=self.audio_asset.asset_id,
            timeline_start=TimelineTime(0),
            source_in=TimelineTime(0),
            source_out=TimelineTime(2),
        )
        for value in (-60.1, 24.1, float("inf"), float("nan"), True):
            with self.subTest(gain_db=value):
                with self.assertRaises(ValueError):
                    TimelineClip(**base, gain_db=value)
        for value in (-1.01, 1.01, float("inf"), True):
            with self.subTest(pan=value):
                with self.assertRaises(ValueError):
                    TimelineClip(**base, pan=value)
        with self.assertRaises(ValueError):
            TimelineClip(**base, fade_in=TimelineTime(3))
        with self.assertRaises(ValueError):
            TimelineClip(**base, fade_in=TimelineTime(3, 2), fade_out=TimelineTime(1))
        with self.assertRaises(TypeError):
            TimelineTrack(name="Audio", track_type="audio", muted=1)

    def test_schema_v7_audio_tracks_import_with_default_controls(self):
        document = project_to_dict(self.project)
        document["schema_version"] = 7
        document["project"]["sequences"] = [{
            "sequence_id": "legacy-sequence",
            "name": "Legacy",
            "frame_rate_numerator": 24,
            "frame_rate_denominator": 1,
            "tracks": [{
                "track_id": "legacy-audio",
                "name": "Audio",
                "track_type": "audio",
                "clips": [{
                    "clip_id": "legacy-clip",
                    "asset_id": self.audio_asset.asset_id,
                    "timeline_start": {"numerator": 0, "denominator": 1},
                    "source_in": {"numerator": 0, "denominator": 1},
                    "source_out": {"numerator": 2, "denominator": 1},
                }],
            }],
        }]
        restored = project_from_dict(document)
        track = restored.sequences[0].tracks[0]
        self.assertEqual(track.gain_db, 0.0)
        self.assertEqual(track.pan, 0.0)
        self.assertFalse(track.muted)
        self.assertEqual(track.clips[0].gain_db, 0.0)
        self.assertEqual(track.clips[0].pan, 0.0)
        self.assertIsNone(track.clips[0].fade_in)
        self.assertIsNone(track.clips[0].fade_out)

    def test_schema_v6_import_defaults_sequences_to_empty(self):
        document = project_to_dict(self.project)
        document["schema_version"] = 6
        document["project"].pop("sequences")
        restored = project_from_dict(document)
        self.assertEqual(restored.sequences, [])
        self.assertEqual(project_to_dict(restored)["schema_version"], 9)

    def test_schema_v8_requires_sequences_array(self):
        document = project_to_dict(self.project)
        document["project"].pop("sequences")
        with self.assertRaises(ValueError):
            project_from_dict(document)


if __name__ == "__main__":
    unittest.main()
