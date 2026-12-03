import unittest

from idiot.creative import (
    AssetAssociation,
    AssetTargetType,
    CreativeService,
    MediaAsset,
    MediaAssetCategory,
    SceneBeat,
    Shot,
    ShotType,
    StoryboardPanel,
    project_from_dict,
    project_to_dict,
)


class CreativeAssetModelTests(unittest.TestCase):
    def setUp(self):
        self.service = CreativeService()
        self.project = self.service.create_project("Asset Library")
        self.character = self.service.add_character(self.project, "Mira")
        self.location = self.service.add_location(self.project, "Signal Room")
        beat = SceneBeat(description="Mira discovers the damaged relay.")
        panel = StoryboardPanel(visual_description="A close frame of the relay.")
        shot = Shot(
            shot_type=ShotType.CLOSE_UP,
            description="Hold on the damaged relay.",
            beat_id=beat.beat_id,
            storyboard_panels=(panel,),
        )
        self.scene = self.service.add_scene(
            self.project,
            "INT. SIGNAL ROOM - NIGHT",
            "Mira studies the relay.",
            location_id=self.location.location_id,
            character_ids=(self.character.character_id,),
            beats=(beat,),
            shots=(shot,),
        )
        self.beat = beat
        self.shot = shot
        self.panel = panel


    def test_schema_v7_round_trip_preserves_asset_metadata_and_associations(self):
        asset = self.service.add_asset(
            self.project,
            "Relay reference",
            "image",
            description="Approved reference frame",
            tags=("relay", "reference"),
            mime_type="image/png",
            byte_size=512,
            checksum_sha256="b" * 64,
            storage_provider="local",
            storage_key="opaque-asset-key",
        )
        association = self.service.associate_asset(
            self.project,
            asset.asset_id,
            AssetTargetType.STORYBOARD_PANEL,
            self.panel.panel_id,
            purpose="visual reference",
        )
        document = project_to_dict(self.project)
        self.assertEqual(document["schema_version"], 9)
        self.assertNotIn("binary", document["project"]["assets"][0])
        restored = project_from_dict(document)
        self.assertEqual(project_to_dict(restored), document)
        self.assertEqual(restored.assets[0].asset_id, asset.asset_id)
        self.assertEqual(
            restored.asset_associations[0].association_id,
            association.association_id,
        )

    def test_schema_v5_import_defaults_asset_collections_to_empty(self):
        document = project_to_dict(self.project)
        document["schema_version"] = 5
        document["project"].pop("assets")
        document["project"].pop("asset_associations")
        restored = project_from_dict(document)
        self.assertEqual(restored.assets, [])
        self.assertEqual(restored.asset_associations, [])
        self.assertEqual(project_to_dict(restored)["schema_version"], 9)

    def test_schema_v6_requires_asset_arrays(self):
        document = project_to_dict(self.project)
        document["schema_version"] = 6
        document["project"].pop("sequences")
        document["project"].pop("assets")
        with self.assertRaises(ValueError):
            project_from_dict(document)

    def test_asset_metadata_normalizes_category_and_checksum(self):
        asset = MediaAsset(
            display_name="Relay reference",
            category="image",
            tags=["reference", "relay"],
            mime_type="image/png",
            byte_size=128,
            checksum_sha256="A" * 64,
            storage_provider="local",
            storage_key="asset-opaque-001",
        )
        self.assertIs(asset.category, MediaAssetCategory.IMAGE)
        self.assertEqual(asset.tags, ("reference", "relay"))
        self.assertEqual(asset.checksum_sha256, "a" * 64)

    def test_asset_metadata_rejects_invalid_values(self):
        with self.assertRaises(ValueError):
            MediaAsset(display_name=" ", category="image")
        with self.assertRaises(ValueError):
            MediaAsset(display_name="bad size", category="image", byte_size=-1)
        with self.assertRaises(ValueError):
            MediaAsset(display_name="bad checksum", category="image", checksum_sha256="xyz")
        with self.assertRaises(ValueError):
            MediaAsset(display_name="incomplete storage", category="image", storage_provider="local")

    def test_project_supports_all_declared_association_targets(self):
        asset = self.service.add_asset(
            self.project, "Reference pack", "document", mime_type="application/pdf"
        )
        targets = (
            (AssetTargetType.PROJECT, self.project.project_id),
            (AssetTargetType.CHARACTER, self.character.character_id),
            (AssetTargetType.LOCATION, self.location.location_id),
            (AssetTargetType.SCENE, self.scene.scene_id),
            (AssetTargetType.SCENE_BEAT, self.beat.beat_id),
            (AssetTargetType.SHOT, self.shot.shot_id),
            (AssetTargetType.STORYBOARD_PANEL, self.panel.panel_id),
        )
        associations = [
            self.service.associate_asset(
                self.project, asset.asset_id, target_type, target_id,
                purpose="reference",
            )
            for target_type, target_id in targets
        ]
        self.assertEqual(len(self.project.asset_associations), 7)
        self.assertEqual(
            [item.target_type for item in associations],
            [item[0] for item in targets],
        )
        self.assertEqual(self.service.validate_assets(self.project), ())

    def test_association_rejects_unknown_asset_and_cross_project_target(self):
        with self.assertRaises(ValueError):
            self.service.associate_asset(
                self.project, "missing", AssetTargetType.PROJECT,
                self.project.project_id,
            )
        asset = self.service.add_asset(self.project, "Image", "image")
        with self.assertRaises(ValueError):
            self.service.associate_asset(
                self.project, asset.asset_id, AssetTargetType.CHARACTER, "foreign-character"
            )

    def test_duplicate_association_is_rejected(self):
        asset = self.service.add_asset(self.project, "Image", "image")
        self.service.associate_asset(
            self.project, asset.asset_id, AssetTargetType.SCENE, self.scene.scene_id
        )
        with self.assertRaises(ValueError):
            self.service.associate_asset(
                self.project, asset.asset_id, AssetTargetType.SCENE, self.scene.scene_id
            )

    def test_asset_removal_requires_associations_to_be_removed_first(self):
        asset = self.service.add_asset(self.project, "Image", "image")
        association = self.service.associate_asset(
            self.project, asset.asset_id, AssetTargetType.SCENE, self.scene.scene_id
        )
        with self.assertRaises(ValueError):
            self.service.remove_asset_record(self.project, asset.asset_id)
        self.service.remove_asset_association(self.project, association.association_id)
        self.assertIs(self.service.remove_asset_record(self.project, asset.asset_id), asset)

    def test_validator_reports_duplicate_and_dangling_records_deterministically(self):
        asset = self.service.add_asset(self.project, "Image", "image")
        self.project.assets.append(MediaAsset(
            display_name="Duplicate ID",
            category="image",
            asset_id=asset.asset_id,
        ))
        self.project.asset_associations.append(AssetAssociation(
            asset_id="missing-asset",
            target_type=AssetTargetType.SCENE,
            target_id="missing-scene",
        ))
        first = self.service.validate_assets(self.project)
        second = self.service.validate_assets(self.project)
        self.assertEqual(first, second)
        codes = {issue.code for issue in first}
        self.assertIn("duplicate_asset_id", codes)
        self.assertIn("dangling_asset_reference", codes)
        self.assertIn("dangling_asset_target", codes)


if __name__ == "__main__":
    unittest.main()
