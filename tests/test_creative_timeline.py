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
)


class CreativeTimelineModelTests(unittest.TestCase):
    def setUp(self):
        self.project = CreativeProject(title="Timeline")
        self.asset = self.project.add_asset(
            MediaAsset(display_name="Footage", category="video")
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

    def test_schema_v7_round_trip_preserves_rational_timeline_order(self):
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
        self.assertEqual(document["schema_version"], 7)
        restored = project_from_dict(document)
        self.assertEqual(project_to_dict(restored), document)
        self.assertEqual(
            [clip.timeline_start for clip in restored.sequences[0].tracks[0].clips],
            [TimelineTime(0), TimelineTime(3)],
        )

    def test_schema_v6_import_defaults_sequences_to_empty(self):
        document = project_to_dict(self.project)
        document["schema_version"] = 6
        document["project"].pop("sequences")
        restored = project_from_dict(document)
        self.assertEqual(restored.sequences, [])
        self.assertEqual(project_to_dict(restored)["schema_version"], 7)

    def test_schema_v7_requires_sequences_array(self):
        document = project_to_dict(self.project)
        document["project"].pop("sequences")
        with self.assertRaises(ValueError):
            project_from_dict(document)


if __name__ == "__main__":
    unittest.main()
