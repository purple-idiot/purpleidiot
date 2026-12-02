import unittest

from idiot.creative import (
    CreativeProject,
    CreativeService,
    EditSequence,
    MediaAsset,
    TimelineClip,
    TimelineTime,
    TimelineTrack,
)


class CreativeTimelineValidationTests(unittest.TestCase):
    def setUp(self):
        self.service = CreativeService()
        self.project = self.service.create_project("Timeline Validation")
        self.video = self.service.add_asset(self.project, "Footage", "video")
        self.audio = self.service.add_asset(self.project, "Music", "audio")

    def make_clip(self, asset_id=None, start=0, source_out=2, clip_id=None):
        values = {
            "asset_id": asset_id or self.video.asset_id,
            "timeline_start": TimelineTime(start),
            "source_in": TimelineTime(0),
            "source_out": TimelineTime(source_out),
        }
        if clip_id is not None:
            values["clip_id"] = clip_id
        return TimelineClip(**values)

    def test_valid_timeline_has_no_issues(self):
        sequence = self.service.create_sequence(self.project, "Main", 24)
        track = self.service.add_timeline_track(
            self.project, sequence.sequence_id, "Video 1", "video"
        )
        self.service.insert_timeline_clip(
            self.project,
            sequence.sequence_id,
            track.track_id,
            self.video.asset_id,
            TimelineTime(0),
            TimelineTime(0),
            TimelineTime(4),
        )
        self.assertEqual(self.service.validate_timeline(self.project), ())

    def test_validator_reports_duplicate_sequence_track_and_clip_ids(self):
        clip = self.make_clip()
        track = TimelineTrack(name="V1", track_type="video", clips=(clip,))
        sequence = EditSequence(name="First", frame_rate_numerator=24, tracks=(track,))
        duplicate_track = TimelineTrack(
            track_id=track.track_id,
            name="V2",
            track_type="video",
            clips=(TimelineClip(
                clip_id=clip.clip_id,
                asset_id=self.video.asset_id,
                timeline_start=TimelineTime(3),
                source_in=TimelineTime(0),
                source_out=TimelineTime(1),
            ),),
        )
        duplicate_sequence = EditSequence(
            sequence_id=sequence.sequence_id,
            name="Duplicate",
            frame_rate_numerator=24,
            tracks=(duplicate_track,),
        )
        self.project.sequences.extend((sequence, duplicate_sequence))
        codes = {issue.code for issue in self.service.validate_timeline(self.project)}
        self.assertIn("duplicate_sequence_id", codes)
        self.assertIn("duplicate_track_id", codes)
        self.assertIn("duplicate_clip_id", codes)

    def test_validator_reports_dangling_and_incompatible_asset_references(self):
        missing = self.make_clip(asset_id="missing-asset", start=0)
        audio_on_video = self.make_clip(asset_id=self.audio.asset_id, start=3)
        track = TimelineTrack(
            name="Video",
            track_type="video",
            clips=(missing, audio_on_video),
        )
        self.project.sequences.append(EditSequence(
            name="Invalid refs",
            frame_rate_numerator=24,
            tracks=(track,),
        ))
        codes = {issue.code for issue in self.service.validate_timeline(self.project)}
        self.assertIn("dangling_asset_reference", codes)
        self.assertIn("incompatible_asset_track_type", codes)

    def test_validator_reports_order_and_overlap_issues(self):
        later = self.make_clip(start=2, source_out=4)
        earlier = self.make_clip(start=0, source_out=4)
        track = TimelineTrack(
            name="Video",
            track_type="video",
            clips=(later, earlier),
        )
        self.project.sequences.append(EditSequence(
            name="Invalid order",
            frame_rate_numerator=24,
            tracks=(track,),
        ))
        codes = {issue.code for issue in self.service.validate_timeline(self.project)}
        self.assertIn("clips_out_of_order", codes)
        self.assertIn("overlapping_clips", codes)

    def test_validator_reports_malformed_records_and_invalid_rational_time(self):
        bad_time = TimelineTime(0)
        object.__setattr__(bad_time, "denominator", 0)
        clip = TimelineClip(
            asset_id=self.video.asset_id,
            timeline_start=bad_time,
            source_in=TimelineTime(0),
            source_out=TimelineTime(1),
        )
        track = TimelineTrack(name="Video", track_type="video", clips=(clip,))
        sequence = EditSequence(name="Malformed", frame_rate_numerator=24, tracks=(track,))
        object.__setattr__(sequence, "frame_rate_numerator", 0)
        object.__setattr__(clip, "source_out", TimelineTime(0))
        object.__setattr__(track, "clips", (clip, object()))
        self.project.sequences.extend((sequence, object()))
        codes = {issue.code for issue in self.service.validate_timeline(self.project)}
        self.assertIn("invalid_frame_rate", codes)
        self.assertIn("invalid_timeline_start", codes)
        self.assertIn("invalid_source_range", codes)
        self.assertIn("invalid_clip_record", codes)
        self.assertIn("invalid_sequence_record", codes)

    def test_validator_is_deterministic_and_non_mutating(self):
        clip = self.make_clip(start=1)
        track = TimelineTrack(name="Video", track_type="video", clips=(clip,))
        sequence = EditSequence(name="Valid", frame_rate_numerator=24, tracks=(track,))
        self.project.sequences.append(sequence)
        before = tuple(self.project.sequences)
        first = self.service.validate_timeline(self.project)
        second = self.service.validate_timeline(self.project)
        self.assertEqual(first, second)
        self.assertEqual(tuple(self.project.sequences), before)
        self.assertIs(self.project.sequences[0], sequence)


if __name__ == "__main__":
    unittest.main()
