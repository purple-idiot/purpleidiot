import os
import tempfile
import unittest

from idiot.ai import AIService, Document, DocumentCatalogEntry, RAGService, SQLiteVectorStore, TextChunker
from idiot.ai.embeddings import EmbeddingResponse


class MutableEmbeddingProvider:
    name = "catalogue-test-embeddings"

    def __init__(self):
        self.dimensions = 2

    def embed(self, request):
        vector = [1.0] * self.dimensions
        return EmbeddingResponse(
            vectors=[vector for _ in request.texts],
            provider=self.name,
            model="test-model",
        )


def make_ai():
    ai = AIService()
    provider = MutableEmbeddingProvider()
    ai.embeddings.register_provider(provider)
    return ai, provider


class PersistentRAGDocumentCatalogTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.directory.name, "rag.sqlite3")
        self.ai, self.provider = make_ai()
        self.store = SQLiteVectorStore(self.path)
        self.rag = RAGService(
            self.ai, self.store, chunker=TextChunker(chunk_size=16, overlap=2)
        )

    def tearDown(self):
        self.store.close()
        self.directory.cleanup()

    def test_catalogue_entry_deep_freezes_nested_metadata(self):
        metadata = {"nested": {"labels": ["one"], "details": {"owner": "ai"}}}
        entry = DocumentCatalogEntry(
            id="catalogue-entry",
            title="Title",
            source="source.md",
            metadata=metadata,
            chunk_ids=("chunk-1",),
            content_hash="0" * 64,
        )
        metadata["nested"]["labels"].append("changed")
        metadata["nested"]["details"]["owner"] = "changed"

        self.assertEqual(entry.metadata["nested"]["labels"], ("one",))
        self.assertEqual(entry.metadata["nested"]["details"]["owner"], "ai")
        with self.assertRaises(TypeError):
            entry.metadata["nested"]["details"]["owner"] = "changed"
        with self.assertRaises(AttributeError):
            entry.metadata["nested"]["labels"].append("changed")

    def test_catalogue_and_chunks_survive_service_restart(self):
        metadata = {
            "workspace": "core",
            "nested": {"labels": ["one"], "details": {"owner": "ai"}},
        }
        document = Document(
            "handbook",
            "Purple Idiot is a modular framework with persistent knowledge storage.",
            title="Handbook",
            source="handbook.md",
            metadata=metadata,
        )
        metadata["nested"]["labels"].append("mutated-after-document")
        metadata["nested"]["details"]["owner"] = "mutated-after-document"
        result = self.rag.ingest(document)
        self.assertGreater(result.chunk_count, 1)
        entry = self.rag.get_document("handbook")
        self.assertEqual(entry.chunk_ids, result.chunk_ids)
        self.assertEqual(entry.title, "Handbook")
        self.assertEqual(entry.metadata["workspace"], "core")
        self.assertEqual(entry.metadata["nested"]["labels"], ("one",))
        with self.assertRaises(TypeError):
            entry.metadata["nested"]["details"]["owner"] = "changed"
        with self.assertRaises(AttributeError):
            entry.metadata["nested"]["labels"].append("changed")
        self.assertEqual(len(entry.content_hash), 64)
        self.assertTrue(entry.updated_at)

        self.store.close()
        self.store = SQLiteVectorStore(self.path)
        self.rag = RAGService(
            self.ai, self.store, chunker=TextChunker(chunk_size=16, overlap=2)
        )
        restored = self.rag.get_document("handbook")
        self.assertEqual(restored.chunk_ids, result.chunk_ids)
        self.assertEqual(restored.metadata["nested"]["labels"], ("one",))
        with self.assertRaises(TypeError):
            restored.metadata["nested"]["details"]["owner"] = "changed"
        self.assertEqual(self.rag.list_documents(), (restored,))
        stored_chunk = self.store.search([1.0, 0.0], top_k=1)[0].record
        self.assertEqual(stored_chunk.metadata["nested"]["labels"], ("one",))
        with self.assertRaises(TypeError):
            stored_chunk.metadata["nested"]["details"]["owner"] = "changed"
        self.assertEqual(self.store.count, result.chunk_count)

    def test_reingestion_after_restart_removes_stale_chunks(self):
        first = self.rag.ingest(
            Document("guide", "one two three four five six seven eight nine ten eleven")
        )
        self.rag.ingest(Document("other", "A second document remains in the store."))
        other_count = len(self.rag.get_document("other").chunk_ids)

        self.store.close()
        self.store = SQLiteVectorStore(self.path)
        self.rag = RAGService(
            self.ai, self.store, chunker=TextChunker(chunk_size=16, overlap=2)
        )
        replacement = self.rag.ingest(Document("guide", "A short replacement."))
        self.assertLess(replacement.chunk_count, first.chunk_count)
        self.assertEqual(self.store.count, other_count + replacement.chunk_count)
        self.assertEqual(self.rag.get_document("guide").chunk_ids, replacement.chunk_ids)
        self.assertNotIn(first.chunk_ids[-1], replacement.chunk_ids)

    def test_failed_reingestion_rolls_back_vectors_and_catalogue(self):
        self.rag.ingest(Document("guide", "Original guide content that has multiple chunks."))
        self.rag.ingest(Document("other", "Another document shares the embedding dimensions."))
        original_entry = self.rag.get_document("guide")
        original_ids = tuple(
            item.record.id for item in self.store.search([1.0, 0.0], top_k=100)
        )
        original_count = self.store.count

        self.provider.dimensions = 3
        with self.assertRaises(ValueError):
            self.rag.ingest(Document("guide", "Replacement content with a different vector size."))

        self.assertEqual(self.store.count, original_count)
        self.assertEqual(self.rag.get_document("guide"), original_entry)
        current_ids = tuple(
            item.record.id for item in self.store.search([1.0, 0.0], top_k=100)
        )
        self.assertEqual(current_ids, original_ids)

    def test_direct_chunk_deletion_updates_persisted_manifest(self):
        result = self.rag.ingest(
            Document("guide", "A longer guide has multiple chunks to track.")
        )
        self.assertGreater(len(result.chunk_ids), 1)
        self.assertEqual(self.store.delete([result.chunk_ids[0]]), 1)
        entry = self.rag.get_document("guide")
        self.assertEqual(entry.chunk_ids, result.chunk_ids[1:])
        self.assertEqual(self.store.count, len(result.chunk_ids) - 1)

    def test_delete_document_removes_catalogue_and_all_chunks(self):
        self.rag.ingest(Document("guide", "This is a document to delete from the catalogue."))
        self.rag.ingest(Document("other", "Keep this other document."))
        guide_count = len(self.rag.get_document("guide").chunk_ids)
        self.assertEqual(self.rag.delete_document("guide"), guide_count)
        self.assertIsNone(self.rag.get_document("guide"))
        self.assertEqual(len(self.rag.list_documents()), 1)
        self.assertEqual(self.rag.get_document("other").id, "other")

    def test_delete_document_also_cleans_legacy_uncatalogued_chunks(self):
        from idiot.ai import VectorRecord

        self.store.upsert(
            [
                VectorRecord(
                    "legacy-1", "legacy text", [1.0, 0.0],
                    {"document_id": "legacy", "chunk_index": 0},
                )
            ]
        )
        self.assertEqual(self.rag.delete_document("legacy"), 1)
        self.assertEqual(self.store.count, 0)

    def test_document_catalog_operations_validate_ids(self):
        for method in (
            self.rag.get_document,
            self.rag.delete_document,
        ):
            with self.subTest(method=method.__name__):
                with self.assertRaises(ValueError):
                    method(" ")


if __name__ == "__main__":
    unittest.main()
