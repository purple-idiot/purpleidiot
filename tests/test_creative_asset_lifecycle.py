import hashlib
import io
import os
import tempfile
import unittest

from idiot import AssetStorageError, AssetStorageNotFoundError
from idiot.creative import (
    AssetTargetType,
    CreativeService,
    LocalFileSystemAssetStore,
    MediaAsset,
)


class CreativeAssetLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.storage = LocalFileSystemAssetStore(
            os.path.join(self.directory.name, "assets")
        )
        self.service = CreativeService()
        self.project = self.service.create_project("Asset Lifecycle")
        self.scene = self.service.add_scene(
            self.project, "INT. STUDIO - DAY", "A prop sits on the table."
        )

    def tearDown(self):
        self.directory.cleanup()

    def import_sample(self, content=b"first version"):
        return self.service.import_asset(
            self.project,
            self.storage,
            io.BytesIO(content),
            "Prop reference",
            "image",
            description="Production reference",
            tags=("prop",),
            mime_type="image/png",
        )


    def test_full_creative_asset_round_trip_preserves_story_and_storage(self):
        from idiot.creative import (
            ScreenplayElement,
            ScreenplayElementType,
            SceneBeat,
            Shot,
            ShotType,
            StoryboardPanel,
            project_to_dict,
        )

        first_character = self.service.add_character(self.project, "Mira")
        second_character = self.service.add_character(self.project, "Arun")
        self.service.add_relationship(
            self.project,
            first_character.character_id,
            second_character.character_id,
            "friendship",
            "colleagues",
        )
        beat = SceneBeat(description="Mira finds the hidden transmitter.")
        panel = StoryboardPanel(visual_description="The transmitter beneath the desk.")
        shot = Shot(
            shot_type=ShotType.INSERT,
            description="Reveal the hidden transmitter.",
            beat_id=beat.beat_id,
            storyboard_panels=(panel,),
        )
        scene = self.service.add_scene(
            self.project,
            "INT. CONTROL ROOM - NIGHT",
            "Mira searches the room.",
            elements=(ScreenplayElement(
                kind=ScreenplayElementType.ACTION,
                text="Mira searches the room.",
            ),),
            beats=(beat,),
            shots=(shot,),
        )
        self.service.add_continuity_fact(
            self.project,
            first_character.character_id,
            scene.scene_id,
            "knows.transmitter_location",
            "true",
            10,
        )
        asset_bytes = b"full integration media payload"
        asset = self.service.import_asset(
            self.project,
            self.storage,
            io.BytesIO(asset_bytes),
            "Transmitter reference",
            "image",
            mime_type="image/png",
            tags=("storyboard", "prop"),
        )
        self.service.associate_asset(
            self.project,
            asset.asset_id,
            AssetTargetType.STORYBOARD_PANEL,
            panel.panel_id,
            purpose="storyboard visual reference",
        )

        screenplay_before = self.service.export_screenplay(self.project)
        document = self.service.save_project(self.project)
        restored = self.service.load_project(document)
        self.assertEqual(project_to_dict(restored), project_to_dict(self.project))
        self.assertEqual(self.service.export_screenplay(restored), screenplay_before)
        self.assertEqual(self.service.validate_assets(restored), ())
        with self.service.open_asset(restored, self.storage, asset.asset_id) as stream:
            self.assertEqual(stream.read(), asset_bytes)
        self.assertNotIn(asset_bytes.decode("ascii"), document)

    def test_import_registers_metadata_only_after_storage_succeeds(self):
        content = b"first version"
        asset = self.import_sample(content)
        self.assertEqual(asset.storage_provider, self.storage.provider_id)
        self.assertEqual(asset.byte_size, len(content))
        self.assertEqual(asset.checksum_sha256, hashlib.sha256(content).hexdigest())
        self.assertTrue(self.storage.exists(asset.storage_key))

    def test_failed_metadata_registration_cleans_up_stored_object(self):
        with self.assertRaises(ValueError):
            self.service.import_asset(
                self.project, self.storage, io.BytesIO(b"orphan"),
                " ", "image",
            )
        self.assertEqual(os.listdir(self.storage.root), [])

    def test_open_asset_returns_the_binary_stream(self):
        content = b"asset stream"
        asset = self.import_sample(content)
        with self.service.open_asset(self.project, self.storage, asset.asset_id) as stream:
            self.assertEqual(stream.read(), content)

    def test_open_asset_rejects_wrong_provider_and_unbacked_asset(self):
        asset = self.import_sample()
        other = LocalFileSystemAssetStore(os.path.join(self.directory.name, "other"))
        other.provider_id = "other-provider"
        with self.assertRaises(AssetStorageError):
            self.service.open_asset(self.project, other, asset.asset_id)
        metadata_only = self.service.add_asset(self.project, "Metadata only", "document")
        with self.assertRaises(AssetStorageNotFoundError):
            self.service.open_asset(self.project, self.storage, metadata_only.asset_id)

    def test_replacement_updates_metadata_and_returns_previous_reference(self):
        original = self.import_sample(b"old bytes")
        updated, previous = self.service.replace_asset_content(
            self.project, self.storage, original.asset_id, io.BytesIO(b"new bytes")
        )
        self.assertEqual(previous, original)
        self.assertEqual(updated.asset_id, original.asset_id)
        self.assertNotEqual(updated.storage_key, original.storage_key)
        self.assertEqual(updated.byte_size, len(b"new bytes"))
        self.assertTrue(self.storage.exists(previous.storage_key))
        with self.service.open_asset(self.project, self.storage, updated.asset_id) as stream:
            self.assertEqual(stream.read(), b"new bytes")
        self.assertTrue(
            self.service.delete_unreferenced_storage_object(
                self.project, self.storage, previous.storage_key
            )
        )
        self.assertFalse(self.storage.exists(previous.storage_key))

    def test_unreferenced_object_deletion_refuses_live_references(self):
        asset = self.import_sample()
        with self.assertRaises(ValueError):
            self.service.delete_unreferenced_storage_object(
                self.project, self.storage, asset.storage_key
            )

    def test_delete_asset_requires_detachment_and_checks_shared_objects(self):
        asset = self.import_sample()
        association = self.service.associate_asset(
            self.project, asset.asset_id, AssetTargetType.SCENE, self.scene.scene_id
        )
        with self.assertRaises(ValueError):
            self.service.delete_asset(self.project, self.storage, asset.asset_id)
        self.service.remove_asset_association(self.project, association.association_id)

        shared = MediaAsset(
            display_name="Shared reference",
            category="image",
            storage_provider=asset.storage_provider,
            storage_key=asset.storage_key,
            byte_size=asset.byte_size,
            checksum_sha256=asset.checksum_sha256,
        )
        self.project.add_asset(shared)
        with self.assertRaises(ValueError):
            self.service.delete_asset(self.project, self.storage, asset.asset_id)
        self.service.remove_asset_record(self.project, shared.asset_id)
        self.assertTrue(self.service.delete_asset(self.project, self.storage, asset.asset_id))
        self.assertFalse(self.storage.exists(asset.storage_key))
        self.assertNotIn(asset, self.project.assets)

    def test_metadata_only_removal_does_not_delete_binary_content(self):
        asset = self.import_sample()
        self.service.remove_asset_record(self.project, asset.asset_id)
        self.assertTrue(self.storage.exists(asset.storage_key))

    def test_delete_asset_handles_metadata_only_record_without_binary(self):
        asset = self.service.add_asset(self.project, "Metadata only", "document")
        self.assertFalse(self.service.delete_asset(self.project, self.storage, asset.asset_id))
        self.assertNotIn(asset, self.project.assets)

    def test_delete_asset_keeps_metadata_when_binary_is_missing(self):
        asset = self.import_sample()
        self.storage.delete(asset.storage_key)
        with self.assertRaises(AssetStorageNotFoundError):
            self.service.delete_asset(self.project, self.storage, asset.asset_id)
        self.assertIn(asset, self.project.assets)


if __name__ == "__main__":
    unittest.main()
