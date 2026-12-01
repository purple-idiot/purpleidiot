import os
import tempfile
import unittest

from idiot.ai import (
    AIService,
    Document,
    InMemoryVectorStore,
    NamespacedVectorStore,
    RAGService,
    SQLiteVectorStore,
    VectorRecord,
)
from idiot.ai.embeddings import EmbeddingResponse


class FixedEmbeddingProvider:
    name = "namespace-test"

    def embed(self, request):
        return EmbeddingResponse(
            vectors=[[1.0, 0.0] for _ in request.texts],
            provider=self.name,
            model="fixed",
        )


def make_ai():
    ai = AIService()
    ai.embeddings.register_provider(FixedEmbeddingProvider())
    return ai


class NamespacedVectorStoreTests(unittest.TestCase):
    def test_same_logical_ids_are_isolated_for_search_and_delete(self):
        backing = SQLiteVectorStore(":memory:")
        alpha = NamespacedVectorStore(backing, "workspace-alpha")
        beta = NamespacedVectorStore(backing, "workspace-beta")
        try:
            alpha.upsert([VectorRecord("shared-id", "alpha secret", [1.0, 0.0])])
            beta.upsert([VectorRecord("shared-id", "beta secret", [1.0, 0.0])])

            self.assertEqual(backing.count, 2)
            self.assertEqual(
                [item.record.text for item in alpha.search([1.0, 0.0])],
                ["alpha secret"],
            )
            self.assertEqual(
                [item.record.text for item in beta.search([1.0, 0.0])],
                ["beta secret"],
            )
            self.assertEqual(alpha.delete(["shared-id"]), 1)
            self.assertEqual(
                [item.record.text for item in beta.search([1.0, 0.0])],
                ["beta secret"],
            )
        finally:
            backing.close()

    def test_namespace_filter_cannot_be_overridden(self):
        backing = SQLiteVectorStore(":memory:")
        scoped = NamespacedVectorStore(backing, "workspace-alpha")
        try:
            with self.assertRaises(ValueError):
                scoped.search(
                    [1.0, 0.0],
                    metadata_filter={"__idiot_internal_namespace__": "workspace-beta"},
                )
            with self.assertRaises(ValueError):
                scoped.upsert([
                    VectorRecord(
                        "bad", "bad", [1.0, 0.0],
                        {"__idiot_internal_namespace__": "workspace-beta"},
                    )
                ])
        finally:
            backing.close()



    def test_direct_delete_updates_process_local_document_manifest(self):
        backing = InMemoryVectorStore()
        scoped = NamespacedVectorStore(backing, "alpha")
        rag = RAGService(make_ai(), scoped)
        result = rag.ingest(Document("guide", "A small document for deletion checks."))
        self.assertEqual(len(result.chunk_ids), 1)

        self.assertEqual(scoped.delete(result.chunk_ids), 1)
        self.assertEqual(scoped.get_document("guide").chunk_ids, ())

    def test_rag_catalogue_works_with_process_local_backing_store(self):
        backing = InMemoryVectorStore()
        alpha = RAGService(make_ai(), NamespacedVectorStore(backing, "alpha"))
        beta = RAGService(make_ai(), NamespacedVectorStore(backing, "beta"))
        alpha.ingest(Document("same", "Alpha content."))
        beta.ingest(Document("same", "Beta content."))

        self.assertEqual(alpha.get_document("same").id, "same")
        self.assertEqual(beta.get_document("same").id, "same")
        self.assertEqual(alpha.delete_document("same"), 1)
        self.assertIsNone(alpha.get_document("same"))
        self.assertEqual(beta.retrieve("content")[0].record.text, "Beta content.")

    def test_rag_catalogue_and_document_ids_are_isolated(self):
        directory = tempfile.TemporaryDirectory()
        path = os.path.join(directory.name, "namespaces.sqlite3")
        backing = SQLiteVectorStore(path)
        ai = make_ai()
        alpha_store = NamespacedVectorStore(backing, "workspace-alpha")
        beta_store = NamespacedVectorStore(backing, "workspace-beta")
        alpha = RAGService(ai, alpha_store)
        beta = RAGService(ai, beta_store)
        try:
            alpha.ingest(Document("handbook", "Alpha workspace handbook."))
            beta.ingest(Document("handbook", "Beta workspace handbook."))

            self.assertEqual(alpha.get_document("handbook").id, "handbook")
            self.assertEqual(beta.get_document("handbook").id, "handbook")
            self.assertEqual(len(alpha.list_documents()), 1)
            self.assertEqual(len(beta.list_documents()), 1)
            self.assertEqual(
                alpha.retrieve("handbook")[0].record.text,
                "Alpha workspace handbook.",
            )
            self.assertEqual(
                beta.retrieve("handbook")[0].record.text,
                "Beta workspace handbook.",
            )

            self.assertEqual(alpha.delete_document("handbook"), 1)
            self.assertIsNone(alpha.get_document("handbook"))
            self.assertEqual(beta.get_document("handbook").id, "handbook")
            self.assertEqual(
                beta.retrieve("handbook")[0].record.text,
                "Beta workspace handbook.",
            )
        finally:
            backing.close()
            directory.cleanup()


if __name__ == "__main__":
    unittest.main()
