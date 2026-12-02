import hashlib
import io
import os
import tempfile
import unittest

from idiot import (
    AssetStorageError,
    AssetStorageKeyError,
    AssetStorageNotFoundError,
)
from idiot.creative import AssetStorage, LocalFileSystemAssetStore


class LocalFileSystemAssetStoreTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.root = os.path.join(self.directory.name, "assets")
        self.store = LocalFileSystemAssetStore(self.root, chunk_size=4)

    def tearDown(self):
        self.directory.cleanup()

    def test_put_streams_content_and_returns_size_and_checksum(self):
        content = b"Purple Idiot media asset"
        stored = self.store.put(io.BytesIO(content))
        self.assertEqual(stored.byte_size, len(content))
        self.assertEqual(stored.checksum_sha256, hashlib.sha256(content).hexdigest())
        self.assertEqual(self.store.provider_id, "local-filesystem")
        self.assertTrue(self.store.exists(stored.storage_key))
        with self.store.open(stored.storage_key) as stream:
            self.assertEqual(stream.read(), content)

    def test_empty_asset_is_supported(self):
        stored = self.store.put(io.BytesIO(b""))
        self.assertEqual(stored.byte_size, 0)
        self.assertEqual(stored.checksum_sha256, hashlib.sha256(b"").hexdigest())
        with self.store.open(stored.storage_key) as stream:
            self.assertEqual(stream.read(), b"")

    def test_delete_is_explicit_and_idempotently_reports_missing_objects(self):
        stored = self.store.put(io.BytesIO(b"remove me"))
        self.assertTrue(self.store.delete(stored.storage_key))
        self.assertFalse(self.store.exists(stored.storage_key))
        self.assertFalse(self.store.delete(stored.storage_key))
        with self.assertRaises(AssetStorageNotFoundError):
            self.store.open(stored.storage_key)

    def test_rejects_invalid_keys_before_filesystem_access(self):
        for key in ("../outside", "/tmp/file", "https://example.test/file", "", None):
            with self.subTest(key=key):
                with self.assertRaises(AssetStorageKeyError):
                    self.store.open(key)
                with self.assertRaises(AssetStorageKeyError):
                    self.store.delete(key)

    def test_rejects_non_binary_stream_and_cleans_partial_object(self):
        with self.assertRaises(TypeError):
            self.store.put(io.StringIO("not binary"))
        self.assertEqual(os.listdir(self.root), [])

    def test_rejects_symlink_objects_without_following_them(self):
        outside = os.path.join(self.directory.name, "outside.txt")
        with open(outside, "wb") as stream:
            stream.write(b"outside")
        key = "a" * 32
        link = os.path.join(self.root, key)
        try:
            os.symlink(outside, link)
        except (AttributeError, NotImplementedError, OSError):
            self.skipTest("symbolic links are unavailable in this environment")
        with self.assertRaises(AssetStorageKeyError):
            self.store.exists(key)
        with self.assertRaises(AssetStorageKeyError):
            self.store.delete(key)
        with self.assertRaises(AssetStorageError):
            self.store.open(key)
        with open(outside, "rb") as stream:
            self.assertEqual(stream.read(), b"outside")

    def test_adapter_satisfies_provider_neutral_protocol(self):
        self.assertIsInstance(self.store, AssetStorage)

    def test_constructor_validates_root_and_chunk_size(self):
        with self.assertRaises(ValueError):
            LocalFileSystemAssetStore("", chunk_size=1)
        with self.assertRaises(ValueError):
            LocalFileSystemAssetStore(self.root, chunk_size=0)
        file_path = os.path.join(self.directory.name, "not-a-directory")
        with open(file_path, "wb") as stream:
            stream.write(b"x")
        with self.assertRaises(ValueError):
            LocalFileSystemAssetStore(file_path)


if __name__ == "__main__":
    unittest.main()
