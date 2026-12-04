import io
import tempfile
import unittest
from PIL import Image
from idiot.ai import GeneratedImage
from idiot.creative import AssetTargetType, CreativeService, GeneratedImageAssetError, GeneratedImageAssetService, LocalFileSystemAssetStore, validate_generated_image

def png_bytes(size=(32, 24)):
    stream = io.BytesIO()
    Image.new("RGB", size, (20, 80, 140)).save(stream, format="PNG")
    return stream.getvalue()

class GeneratedImageAssetTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.storage = LocalFileSystemAssetStore(self.directory.name)
        self.creative = CreativeService()
        self.project = self.creative.create_project("Generated character assets")
        self.character = self.creative.add_character(self.project, "Mira")
        self.service = GeneratedImageAssetService(self.creative, self.storage)
    def tearDown(self):
        self.directory.cleanup()
    def test_validate_decodes_image_and_returns_dimensions(self):
        self.assertEqual(validate_generated_image(GeneratedImage(png_bytes(), "image/png", 32, 24)), (32, 24))
    def test_rejects_signature_only_fake_image(self):
        fake = bytes.fromhex("89504e470d0a1a0a") + b"not a real image"
        with self.assertRaises(GeneratedImageAssetError):
            validate_generated_image(GeneratedImage(fake, "image/png"))
    def test_rejects_mismatched_dimensions_and_format(self):
        with self.assertRaises(GeneratedImageAssetError):
            validate_generated_image(GeneratedImage(png_bytes(), "image/png", 10, 24))
        jpeg = io.BytesIO()
        Image.new("RGB", (16, 16)).save(jpeg, format="JPEG")
        with self.assertRaises(GeneratedImageAssetError):
            validate_generated_image(GeneratedImage(jpeg.getvalue(), "image/png"))
    def test_rejects_oversized_bytes_before_decode(self):
        service = GeneratedImageAssetService(self.creative, self.storage, max_bytes=8)
        with self.assertRaises(GeneratedImageAssetError):
            service.register_character_image(self.project, self.character.character_id, GeneratedImage(png_bytes(), "image/png"))
        self.assertEqual(self.project.assets, [])
        self.assertEqual(self.project.asset_associations, [])
    def test_registers_asset_and_character_association(self):
        image = GeneratedImage(png_bytes(), "image/png", 32, 24)
        asset, association = self.service.register_character_image(self.project, self.character.character_id, image, display_name="Mira portrait")
        self.assertEqual(asset.category.value, "image")
        self.assertEqual(asset.mime_type, "image/png")
        self.assertEqual(asset.byte_size, len(image.content))
        self.assertEqual(association.target_type, AssetTargetType.CHARACTER)
        self.assertEqual(association.target_id, self.character.character_id)
        self.assertEqual(association.purpose, "character_reference")
        with self.creative.open_asset(self.project, self.storage, asset.asset_id) as stream:
            self.assertEqual(stream.read(), image.content)
        self.assertEqual(self.creative.validate_assets(self.project), ())
    def test_invalid_character_does_not_store_content(self):
        with self.assertRaises(ValueError):
            self.service.register_character_image(self.project, "missing", GeneratedImage(png_bytes(), "image/png"))
        self.assertEqual(self.project.assets, [])
        self.assertEqual(list(self.storage.root.iterdir()), [])
    def test_association_failure_rolls_back_asset_and_storage(self):
        original = self.creative.associate_asset
        self.creative.associate_asset = lambda *args, **kwargs: (_ for _ in ()).throw(RuntimeError("association failed"))
        try:
            with self.assertRaisesRegex(RuntimeError, "association failed"):
                self.service.register_character_image(self.project, self.character.character_id, GeneratedImage(png_bytes(), "image/png"))
        finally:
            self.creative.associate_asset = original
        self.assertEqual(self.project.assets, [])
        self.assertEqual(self.project.asset_associations, [])
        self.assertEqual(list(self.storage.root.iterdir()), [])

if __name__ == "__main__":
    unittest.main()
