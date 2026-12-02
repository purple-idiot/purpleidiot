"""End-to-end production package and Resolve OTIO handoff regression tests."""

import io
import os
import tempfile
import unittest

from idiot.creative import (
    CreativeService,
    DaVinciResolveAdapter,
    LocalFileSystemAssetStore,
    TimelineTime,
    create_production_package,
    project_to_json,
    verify_production_package,
)


class CreativeProductionIntegrationTests(unittest.TestCase):
    def test_package_to_resolve_handoff_and_reviewable_import_proposal(self):
        with tempfile.TemporaryDirectory() as directory:
            storage = LocalFileSystemAssetStore(
                os.path.join(directory, "source-assets")
            )
            service = CreativeService()
            project = service.create_project("Integration round trip")

            video = service.import_asset(
                project,
                storage,
                io.BytesIO(b"video-source"),
                "picture.mp4",
                "video",
                mime_type="video/mp4",
            )
            audio = service.import_asset(
                project,
                storage,
                io.BytesIO(b"audio-source"),
                "dialogue.wav",
                "audio",
                mime_type="audio/wav",
            )

            sequence = service.create_sequence(project, "Master", 24)
            picture_track = service.add_timeline_track(
                project, sequence.sequence_id, "Picture", "video"
            )
            dialogue_track = service.add_timeline_track(
                project, sequence.sequence_id, "Dialogue", "audio"
            )
            service.insert_timeline_clip(
                project,
                sequence.sequence_id,
                picture_track.track_id,
                video.asset_id,
                TimelineTime(0),
                TimelineTime(1, 2),
                TimelineTime(5, 2),
            )
            service.insert_timeline_clip(
                project,
                sequence.sequence_id,
                dialogue_track.track_id,
                audio.asset_id,
                TimelineTime(1, 4),
                TimelineTime(0),
                TimelineTime(9, 4),
            )

            original_project = project_to_json(project)
            package_directory = os.path.join(directory, "delivery")
            package = create_production_package(
                project,
                sequence.sequence_id,
                {storage.provider_id: storage},
                package_directory,
            )

            adapter = DaVinciResolveAdapter()
            handoff = adapter.prepare_handoff(package_directory)
            self.assertEqual(handoff.package.project_id, project.project_id)
            self.assertEqual(handoff.package.sequence_id, sequence.sequence_id)
            self.assertEqual(handoff.package_directory, os.path.realpath(package_directory))
            self.assertEqual(
                handoff.timeline_path,
                os.path.realpath(package.timeline_path),
            )
            self.assertIn("File > Import Timeline", handoff.instructions)
            self.assertTrue(os.path.isfile(handoff.timeline_path))

            verified = verify_production_package(package_directory)
            asset_ids_by_relative_path = {
                asset.relative_path: asset.asset_id for asset in verified.assets
            }
            proposal = adapter.propose_import(
                handoff.timeline_path,
                asset_resolver=lambda target_url: asset_ids_by_relative_path[target_url],
            )

            imported = proposal.sequence
            self.assertEqual(imported.sequence_id, sequence.sequence_id)
            self.assertEqual(imported.frame_rate_numerator, 24)
            self.assertEqual(len(imported.tracks), 2)
            self.assertEqual(
                [track.track_type for track in imported.tracks],
                ["video", "audio"],
            )
            self.assertEqual(
                {clip.asset_id for track in imported.tracks for clip in track.clips},
                {video.asset_id, audio.asset_id},
            )
            self.assertEqual(
                imported.tracks[0].clips[0].timeline_start,
                TimelineTime(0),
            )
            self.assertEqual(
                imported.tracks[1].clips[0].timeline_start,
                TimelineTime(1, 4),
            )
            self.assertTrue(proposal.notes)
            self.assertEqual(project_to_json(project), original_project)


if __name__ == "__main__":
    unittest.main()
