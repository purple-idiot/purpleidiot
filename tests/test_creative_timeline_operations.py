import io
import os
import tempfile
import unittest

from idiot.creative import (
    CreativeService,
    EditSequence,
    LocalFileSystemAssetStore,
    MediaAsset,
    TimelineClip,
    TimelineTime,
    TimelineTrack,
    TimelineTrackType,
    project_to_dict,
)


class CreativeTimelineEditingTests(unittest.TestCase):
    def setUp(self):
        self.service = CreativeService()
        self.project = self.service.create_project("Timeline Operations")
        self.video = self.service.add_asset(self.project, "Footage", "video")
        self.image = self.service.add_asset(self.project, "Still", "image")
        self.audio = self.service.add_asset(self.project, "Music", "audio")
        self.document = self.service.add_asset(self.project, "Script PDF", "document")
        self.sequence = self.service.create_sequence(
            self.project, "Main Cut", 30000, 1001
        )
        self.video_track = self.service.add_timeline_track(
            self.project, self.sequence.sequence_id, "Video 1", "video"
        )
        self.audio_track = self.service.add_timeline_track(
            self.project, self.sequence.sequence_id, "Audio 1", "audio"
        )

    def add_video_clip(self, start, duration, *, asset_id=None, clip_id=None):
        return self.service.insert_timeline_clip(
            self.project,
            self.sequence.sequence_id,
            self.video_track.track_id,
            asset_id or self.video.asset_id,
            TimelineTime(start),
            TimelineTime(0),
            TimelineTime(duration),
            clip_id=clip_id,
        )

    def test_insert_sorts_clips_by_exact_timeline_start(self):
        later = self.add_video_clip(5, 2)
        earlier = self.add_video_clip(0, 3, asset_id=self.image.asset_id)
        clips = self.project.sequences[0].tracks[0].clips
        self.assertEqual([item.clip_id for item in clips], [earlier.clip_id, later.clip_id])

    def test_insert_rejects_overlaps_without_mutating_project(self):
        self.add_video_clip(0, 5)
        before = project_to_dict(self.project)
        with self.assertRaises(ValueError):
            self.add_video_clip(4, 2)
        self.assertEqual(project_to_dict(self.project), before)

    def test_insert_rejects_missing_or_incompatible_assets(self):
        with self.assertRaises(ValueError):
            self.add_video_clip(0, 2, asset_id="missing-asset")
        with self.assertRaises(ValueError):
            self.add_video_clip(0, 2, asset_id=self.audio.asset_id)
        with self.assertRaises(ValueError):
            self.add_video_clip(0, 2, asset_id=self.document.asset_id)
        self.assertEqual(self.project.sequences[0].tracks[0].clips, ())

    def test_audio_track_accepts_only_audio_assets(self):
        clip = self.service.insert_timeline_clip(
            self.project,
            self.sequence.sequence_id,
            self.audio_track.track_id,
            self.audio.asset_id,
            TimelineTime(0),
            TimelineTime(0),
            TimelineTime(10),
        )
        self.assertEqual(self.project.sequences[0].tracks[1].clips, (clip,))
        with self.assertRaises(ValueError):
            self.service.insert_timeline_clip(
                self.project,
                self.sequence.sequence_id,
                self.audio_track.track_id,
                self.video.asset_id,
                TimelineTime(12),
                TimelineTime(0),
                TimelineTime(2),
            )

    def test_move_is_atomic_and_preserves_clip_identity(self):
        first = self.add_video_clip(0, 2)
        second = self.add_video_clip(3, 2)
        before = project_to_dict(self.project)
        with self.assertRaises(ValueError):
            self.service.move_timeline_clip(
                self.project,
                self.sequence.sequence_id,
                self.video_track.track_id,
                second.clip_id,
                TimelineTime(1),
            )
        self.assertEqual(project_to_dict(self.project), before)
        moved = self.service.move_timeline_clip(
            self.project,
            self.sequence.sequence_id,
            self.video_track.track_id,
            second.clip_id,
            TimelineTime(6),
        )
        self.assertEqual(moved.clip_id, second.clip_id)
        self.assertEqual(
            [clip.clip_id for clip in self.project.sequences[0].tracks[0].clips],
            [first.clip_id, second.clip_id],
        )

    def test_trim_is_atomic_and_preserves_clip_identity(self):
        first = self.add_video_clip(0, 2)
        self.add_video_clip(3, 2)
        before = project_to_dict(self.project)
        with self.assertRaises(ValueError):
            self.service.trim_timeline_clip(
                self.project,
                self.sequence.sequence_id,
                self.video_track.track_id,
                first.clip_id,
                TimelineTime(0),
                TimelineTime(4),
            )
        self.assertEqual(project_to_dict(self.project), before)
        trimmed = self.service.trim_timeline_clip(
            self.project,
            self.sequence.sequence_id,
            self.video_track.track_id,
            first.clip_id,
            TimelineTime(1, 2),
            TimelineTime(3, 2),
        )
        self.assertEqual(trimmed.clip_id, first.clip_id)
        self.assertEqual(trimmed.duration, TimelineTime(1))

    def test_remove_clip_track_and_sequence_are_explicit(self):
        clip = self.add_video_clip(0, 2)
        removed_clip = self.service.remove_timeline_clip(
            self.project, self.sequence.sequence_id, self.video_track.track_id, clip.clip_id
        )
        self.assertEqual(removed_clip, clip)
        removed_track = self.service.remove_timeline_track(
            self.project, self.sequence.sequence_id, self.video_track.track_id
        )
        self.assertEqual(removed_track.track_id, self.video_track.track_id)
        removed_sequence = self.service.remove_sequence(
            self.project, self.sequence.sequence_id
        )
        self.assertEqual(removed_sequence.sequence_id, self.sequence.sequence_id)
        self.assertEqual(self.project.sequences, [])

    def test_add_sequence_rejects_invalid_assets_and_overlapping_clips_atomically(self):
        invalid_track = TimelineTrack(
            name="Bad video",
            track_type="video",
            clips=(TimelineClip(
                asset_id=self.audio.asset_id,
                timeline_start=TimelineTime(0),
                source_in=TimelineTime(0),
                source_out=TimelineTime(2),
            ),),
        )
        with self.assertRaises(ValueError):
            self.project.add_sequence(EditSequence(
                name="Invalid",
                frame_rate_numerator=24,
                tracks=(invalid_track,),
            ))
        self.assertEqual(len(self.project.sequences), 1)

        first = TimelineClip(
            asset_id=self.video.asset_id,
            timeline_start=TimelineTime(0),
            source_in=TimelineTime(0),
            source_out=TimelineTime(2),
        )
        overlapping = TimelineClip(
            asset_id=self.video.asset_id,
            timeline_start=TimelineTime(1),
            source_in=TimelineTime(0),
            source_out=TimelineTime(2),
        )
        overlapping_track = TimelineTrack(
            name="Overlapping",
            track_type="video",
            clips=(first, overlapping),
        )
        with self.assertRaises(ValueError):
            self.project.add_sequence(EditSequence(
                name="Overlapping sequence",
                frame_rate_numerator=24,
                tracks=(overlapping_track,),
            ))
        self.assertEqual(len(self.project.sequences), 1)

    def test_asset_cannot_be_removed_or_deleted_while_a_clip_references_it(self):
        with tempfile.TemporaryDirectory() as directory:
            storage = LocalFileSystemAssetStore(os.path.join(directory, "assets"))
            asset = self.service.import_asset(
                self.project, storage, io.BytesIO(b"video"), "Imported video", "video"
            )
            clip = self.service.insert_timeline_clip(
                self.project,
                self.sequence.sequence_id,
                self.video_track.track_id,
                asset.asset_id,
                TimelineTime(0),
                TimelineTime(0),
                TimelineTime(1),
            )
            with self.assertRaises(ValueError):
                self.service.remove_asset_record(self.project, asset.asset_id)
            with self.assertRaises(ValueError):
                self.service.delete_asset(self.project, storage, asset.asset_id)
            self.assertTrue(storage.exists(asset.storage_key))
            self.service.remove_timeline_clip(
                self.project, self.sequence.sequence_id,
                self.video_track.track_id, clip.clip_id,
            )
            self.assertTrue(self.service.delete_asset(self.project, storage, asset.asset_id))
            self.assertFalse(storage.exists(asset.storage_key))


if __name__ == "__main__":
    unittest.main()
