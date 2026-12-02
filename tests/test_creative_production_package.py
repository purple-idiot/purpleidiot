import io
import json
import os
import tempfile
import unittest

from idiot.creative import (
    CreativeService,
    LocalFileSystemAssetStore,
    OpenTimelineIOAdapter,
    PackageIntegrityError,
    create_production_package,
    verify_production_package,
)
from idiot.creative import TimelineTime


class CreativeProductionPackageTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.storage = LocalFileSystemAssetStore(
            os.path.join(self.directory.name, "source-assets")
        )
        self.service = CreativeService()
        self.project = self.service.create_project("Portable production")
        self.video_bytes = b"portable-video-content"
        self.audio_bytes = b"portable-audio-content"
        self.video = self.service.import_asset(
            self.project,
            self.storage,
            io.BytesIO(self.video_bytes),
            "scene.mp4",
            "video",
            mime_type="video/mp4",
        )
        self.audio = self.service.import_asset(
            self.project,
            self.storage,
            io.BytesIO(self.audio_bytes),
            "dialogue.wav",
            "audio",
            mime_type="audio/wav",
        )
        self.sequence = self.service.create_sequence(self.project, "Main", 24)
        self.video_track = self.service.add_timeline_track(
            self.project, self.sequence.sequence_id, "Picture", "video"
        )
        self.audio_track = self.service.add_timeline_track(
            self.project, self.sequence.sequence_id, "Dialogue", "audio"
        )
        self.service.insert_timeline_clip(
            self.project,
            self.sequence.sequence_id,
            self.video_track.track_id,
            self.video.asset_id,
            TimelineTime(0),
            TimelineTime(0),
            TimelineTime(2),
        )
        self.service.insert_timeline_clip(
            self.project,
            self.sequence.sequence_id,
            self.audio_track.track_id,
            self.audio.asset_id,
            TimelineTime(1, 2),
            TimelineTime(0),
            TimelineTime(2),
        )
        self.destination = os.path.join(self.directory.name, "package")

    def tearDown(self):
        self.directory.cleanup()

    def test_create_and_verify_portable_package(self):
        package = create_production_package(
            self.project,
            self.sequence.sequence_id,
            {self.storage.provider_id: self.storage},
            self.destination,
        )
        self.assertEqual(package.project_id, self.project.project_id)
        self.assertEqual(package.sequence_id, self.sequence.sequence_id)
        self.assertTrue(os.path.isfile(package.timeline_path))
        self.assertEqual(len(package.assets), 2)
        self.assertEqual(
            {asset.asset_id for asset in package.assets},
            {self.video.asset_id, self.audio.asset_id},
        )
        with open(package.asset_path(self.video.asset_id), "rb") as stream:
            self.assertEqual(stream.read(), self.video_bytes)
        with open(package.asset_path(self.audio.asset_id), "rb") as stream:
            self.assertEqual(stream.read(), self.audio_bytes)

        restored = OpenTimelineIOAdapter().read_from_file(package.timeline_path)
        self.assertEqual(restored.sequence_id, self.sequence.sequence_id)
        self.assertEqual(
            {clip.asset_id for track in restored.tracks for clip in track.clips},
            {self.video.asset_id, self.audio.asset_id},
        )
        verified = verify_production_package(self.destination)
        self.assertEqual(verified.assets, package.assets)

        with open(os.path.join(self.destination, "manifest.json"), encoding="utf-8") as stream:
            manifest_text = stream.read()
        self.assertNotIn(self.video.storage_key, manifest_text)
        self.assertNotIn(self.audio.storage_key, manifest_text)
        self.assertNotIn(str(self.storage.root), manifest_text)

    def test_verification_detects_modified_asset_bytes(self):
        package = create_production_package(
            self.project,
            self.sequence.sequence_id,
            {self.storage.provider_id: self.storage},
            self.destination,
        )
        with open(package.asset_path(self.audio.asset_id), "ab") as stream:
            stream.write(b"tampered")
        with self.assertRaises(PackageIntegrityError):
            verify_production_package(self.destination)

    def test_verification_rejects_path_traversal_in_manifest(self):
        create_production_package(
            self.project,
            self.sequence.sequence_id,
            {self.storage.provider_id: self.storage},
            self.destination,
        )
        manifest_path = os.path.join(self.destination, "manifest.json")
        with open(manifest_path, encoding="utf-8") as stream:
            manifest = json.load(stream)
        manifest["assets"][0]["relative_path"] = "../outside.bin"
        with open(manifest_path, "w", encoding="utf-8") as stream:
            json.dump(manifest, stream)
        with self.assertRaises(PackageIntegrityError):
            verify_production_package(self.destination)

    def test_destination_must_not_already_exist(self):
        os.mkdir(self.destination)
        with self.assertRaises(FileExistsError):
            create_production_package(
                self.project,
                self.sequence.sequence_id,
                {self.storage.provider_id: self.storage},
                self.destination,
            )

    def test_missing_storage_provider_fails_without_creating_package(self):
        with self.assertRaises(PackageIntegrityError):
            create_production_package(
                self.project,
                self.sequence.sequence_id,
                {},
                self.destination,
            )
        self.assertFalse(os.path.exists(self.destination))


if __name__ == "__main__":
    unittest.main()
