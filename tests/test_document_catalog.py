import unittest

from idiot.ai import DocumentCatalogEntry, Document


class DocumentCatalogEntryTests(unittest.TestCase):
    def test_entry_freezes_metadata_and_chunk_ids(self):
        metadata = {"team": "core"}
        chunk_ids = ["chunk-a", "chunk-b"]
        entry = DocumentCatalogEntry(
            "guide", "Guide", "guide.md", metadata, chunk_ids, "a" * 64
        )
        metadata["team"] = "changed"
        chunk_ids.append("chunk-c")
        self.assertEqual(entry.metadata["team"], "core")
        self.assertEqual(entry.chunk_ids, ("chunk-a", "chunk-b"))
        with self.assertRaises(TypeError):
            entry.metadata["team"] = "changed"

    def test_from_document_calculates_content_hash(self):
        document = Document("guide", "Persistent source text", title="Guide")
        entry = DocumentCatalogEntry.from_document(document, ["chunk-1"])
        self.assertEqual(entry.id, "guide")
        self.assertEqual(len(entry.content_hash), 64)
        self.assertEqual(entry.chunk_ids, ("chunk-1",))

    def test_entry_validates_chunk_manifest_and_hash(self):
        base = ("guide", None, None, {}, ["chunk-1"], "a" * 64)
        for values in (
            ("guide", None, None, {}, [" "], "a" * 64),
            ("guide", None, None, {}, ["chunk-1", "chunk-1"], "a" * 64),
            ("guide", None, None, {}, ["chunk-1"], "not-a-hash"),
        ):
            with self.subTest(values=values):
                with self.assertRaises(ValueError):
                    DocumentCatalogEntry(*values)
        with self.assertRaises(TypeError):
            DocumentCatalogEntry("guide", None, None, [], ["chunk-1"], "a" * 64)


if __name__ == "__main__":
    unittest.main()
