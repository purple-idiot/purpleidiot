import unittest
from fractions import Fraction

from idiot.creative import (
    EditSequence,
    MediaAssetCategory,
    RenderAssetReference,
    TimelineClip,
    TimelineTime,
    TimelineTrack,
    build_audio_mix_plan,
)


class CreativeAudioMixPlanTests(unittest.TestCase):
    def setUp(self):
        self.video = RenderAssetReference(
            asset_id="video-1",
            storage_provider="local",
            storage_key="video/source",
            category=MediaAssetCategory.VIDEO,
        )
        self.audio = RenderAssetReference(
            asset_id="audio-1",
            storage_provider="local",
            storage_key="audio/source",
            category=MediaAssetCategory.AUDIO,
        )

    def test_builds_exact_sorted_mix_plan_with_combined_controls(self):
        late = TimelineClip(
            asset_id="audio-1",
            clip_id="clip-late",
            timeline_start=TimelineTime(3, 2),
            source_in=TimelineTime(1, 4),
            source_out=TimelineTime(9, 4),
            gain_db=-6,
            pan=-0.25,
            fade_in=TimelineTime(1, 4),
            fade_out=TimelineTime(1, 2),
        )
        early = TimelineClip(
            asset_id="audio-1",
            clip_id="clip-early",
            timeline_start=TimelineTime(0),
            source_in=TimelineTime(0),
            source_out=TimelineTime(2),
            gain_db=3,
            pan=0.75,
        )
        sequence = EditSequence(
            name="Main",
            frame_rate_numerator=30000,
            frame_rate_denominator=1001,
            tracks=(
                TimelineTrack(
                    name="Music",
                    track_type="audio",
                    clips=(late, early),
                    gain_db=-3,
                    pan=0.5,
                ),
                TimelineTrack(
                    name="Video",
                    track_type="video",
                    clips=(TimelineClip(
                        asset_id="video-1",
                        timeline_start=TimelineTime(0),
                        source_in=TimelineTime(0),
                        source_out=TimelineTime(5),
                    ),),
                ),
            ),
        )
        plan = build_audio_mix_plan(sequence, (self.video, self.audio))
        self.assertEqual([item.clip_id for item in plan.clips], ["clip-early", "clip-late"])
        self.assertEqual(plan.clips[0].gain_db, 0.0)
        self.assertEqual(plan.clips[0].pan, 1.0)
        self.assertEqual(plan.clips[1].gain_db, -9.0)
        self.assertEqual(plan.clips[1].pan, 0.25)
        self.assertEqual(plan.clips[1].timeline_start, Fraction(3, 2))
        self.assertEqual(plan.clips[1].source_in, Fraction(1, 4))
        self.assertEqual(plan.clips[1].fade_out, Fraction(1, 2))
        self.assertEqual(plan.duration, Fraction(7, 2))
        self.assertEqual(plan.sample_rate, 48000)
        self.assertEqual(plan.channels, 2)
        self.assertEqual(plan.sample_format, "fltp")
        self.assertEqual(plan.channel_layout, "stereo")

    def test_muted_audio_tracks_are_omitted_but_manifest_is_still_exact(self):
        sequence = EditSequence(
            name="Muted",
            frame_rate_numerator=24,
            tracks=(TimelineTrack(
                name="Muted dialogue",
                track_type="audio",
                muted=True,
                clips=(TimelineClip(
                    asset_id="audio-1",
                    timeline_start=TimelineTime(0),
                    source_in=TimelineTime(0),
                    source_out=TimelineTime(8),
                ),),
            ),),
        )
        plan = build_audio_mix_plan(sequence, (self.audio,))
        self.assertEqual(plan.clips, ())
        self.assertEqual(plan.duration, Fraction(0))

    def test_requires_exact_manifest_and_compatible_categories(self):
        sequence = EditSequence(
            name="Audio",
            frame_rate_numerator=24,
            tracks=(TimelineTrack(
                name="A1",
                track_type="audio",
                clips=(TimelineClip(
                    asset_id="audio-1",
                    timeline_start=TimelineTime(0),
                    source_in=TimelineTime(0),
                    source_out=TimelineTime(1),
                ),),
            ),),
        )
        with self.assertRaises(ValueError):
            build_audio_mix_plan(sequence, ())
        wrong = RenderAssetReference(
            asset_id="audio-1",
            storage_provider="local",
            storage_key="video/source",
            category=MediaAssetCategory.VIDEO,
        )
        with self.assertRaises(ValueError):
            build_audio_mix_plan(sequence, (wrong,))
        with self.assertRaises(ValueError):
            build_audio_mix_plan(sequence, (self.audio, self.audio))

    def test_rejects_unsupported_output_rate(self):
        sequence = EditSequence(name="Empty", frame_rate_numerator=24)
        with self.assertRaises(ValueError):
            build_audio_mix_plan(sequence, (), sample_rate=32000)

    def test_empty_sequence_has_zero_duration(self):
        plan = build_audio_mix_plan(
            EditSequence(name="Empty", frame_rate_numerator=24),
            (),
        )
        self.assertEqual(plan.clips, ())
        self.assertEqual(plan.duration, Fraction(0))


if __name__ == "__main__":
    unittest.main()
