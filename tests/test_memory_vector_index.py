import unittest
from unittest.mock import patch

from idiot.ai import (
    EmbeddingResponse,
    EmbeddingService,
    InMemoryVectorStore,
    MemoryService,
    MemoryVectorIndex,
    SQLiteMemoryStore,
)


class FakeEmbeddingProvider:
    name = "fake-embeddings"

    def embed(self, request):
        vectors = []
        for text in request.texts:
            lowered = text.lower()
            vectors.append([1.0, 0.0] if "apple" in lowered else [0.0, 1.0])
        return EmbeddingResponse(
            vectors=vectors, provider=self.name, model=request.model or "fake-v1"
        )


class MemoryVectorIndexTests(unittest.TestCase):
    def setUp(self):
        self.memory_store = SQLiteMemoryStore(":memory:")
        self.memory = MemoryService(
            self.memory_store, owner_id="owner-a", namespace="workspace-a"
        )
        self.embeddings = EmbeddingService()
        self.embeddings.register_provider(FakeEmbeddingProvider())
        self.vectors = InMemoryVectorStore()
        self.index = MemoryVectorIndex(
            self.memory, self.embeddings, self.vectors, model="fake-v1", dimensions=2
        )

    def tearDown(self):
        self.memory_store.close()

    def test_remember_persists_and_indexes_memory(self):
        entry = self.index.remember("An apple is a fruit", kind="semantic")
        results = self.vectors.search([1.0, 0.0])
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].record.text, entry.content)
        self.assertEqual(results[0].record.metadata["memory_id"], entry.id)
        self.assertEqual(results[0].record.metadata["kind"], "semantic")

    def test_sync_replaces_vector_for_updated_memory(self):
        entry = self.memory.remember("An apple is a fruit", memory_id="stable")
        self.index.sync(entry.id)
        self.memory.remember("A pear is a fruit", memory_id="stable")
        self.index.sync(entry.id)
        self.assertEqual(self.vectors.count, 1)
        self.assertEqual(self.vectors.search([0.0, 1.0])[0].record.text, "A pear is a fruit")

    def test_sync_removes_vector_when_authoritative_memory_is_missing(self):
        entry = self.index.remember("An apple is a fruit")
        self.memory.forget(entry.id)
        self.index.sync(entry.id)
        self.assertEqual(self.vectors.count, 0)

    def test_shared_vector_store_isolated_by_owner_and_namespace(self):
        other_memory = MemoryService(
            self.memory_store, owner_id="owner-b", namespace="workspace-a"
        )
        other_index = MemoryVectorIndex(
            other_memory, self.embeddings, self.vectors, model="fake-v1", dimensions=2
        )
        first = self.index.remember("An apple is a fruit")
        second = other_index.remember("Another apple is a fruit")
        self.assertNotEqual(
            self.index._physical_id(first.id), other_index._physical_id(second.id)
        )
        self.assertEqual(self.vectors.count, 2)

    def test_rebuild_is_idempotent_and_only_indexes_bound_scope(self):
        self.memory.remember("An apple is a fruit", memory_id="one")
        self.memory.remember("A pear is a fruit", memory_id="two")
        other = MemoryService(
            self.memory_store, owner_id="owner-b", namespace="workspace-a"
        )
        other.remember("An apple belonging to another owner", memory_id="three")
        self.assertEqual(self.index.rebuild(), 2)
        self.assertEqual(self.index.rebuild(), 2)
        self.assertEqual(self.vectors.count, 2)

    def test_clear_removes_vectors_for_bound_memories_only(self):
        first = self.index.remember("An apple is a fruit")
        other_memory = MemoryService(
            self.memory_store, owner_id="owner-b", namespace="workspace-a"
        )
        other_index = MemoryVectorIndex(
            other_memory, self.embeddings, self.vectors, model="fake-v1", dimensions=2
        )
        second = other_index.remember("Another apple")
        self.assertEqual(self.index.clear(), 1)
        self.assertEqual(self.memory.get(first.id), None)
        self.assertIsNotNone(other_memory.get(second.id))
        self.assertEqual(self.vectors.count, 1)

    def test_rebuild_paginates_all_active_memories(self):
        for index in range(5):
            self.memory.remember(
                "Memory number {}".format(index),
                memory_id="rebuild-{}".format(index),
            )
        with patch("idiot.ai.memory_vector_index._MEMORY_PAGE_SIZE", 2):
            self.assertEqual(self.index.rebuild(), 5)
            self.assertEqual(self.index.rebuild(), 5)
        self.assertEqual(self.vectors.count, 5)

    def test_clear_paginates_all_memories_and_preserves_other_scope(self):
        for index in range(5):
            self.index.remember(
                "Own memory {}".format(index),
                memory_id="own-{}".format(index),
            )
        other_memory = MemoryService(
            self.memory_store, owner_id="owner-b", namespace="workspace-a"
        )
        other_index = MemoryVectorIndex(
            other_memory, self.embeddings, self.vectors,
            model="fake-v1", dimensions=2,
        )
        foreign = other_index.remember("Foreign apple memory", memory_id="foreign")
        with patch("idiot.ai.memory_vector_index._MEMORY_PAGE_SIZE", 2):
            self.assertEqual(self.index.clear(), 5)
        self.assertEqual(self.vectors.count, 1)
        self.assertIsNotNone(other_memory.get(foreign.id))
        self.assertEqual(
            [item.entry.id for item in other_index.semantic_search("apple")],
            ["foreign"],
        )

    def test_indexing_failure_does_not_rollback_authoritative_memory(self):
        class FailingVectorStore:
            def upsert(self, records):
                raise RuntimeError("index unavailable")
            def search(self, query_vector, *, top_k=10, metadata_filter=None):
                return ()
            def delete(self, ids):
                return 0

        failing = MemoryVectorIndex(
            self.memory, self.embeddings, FailingVectorStore(), model="fake-v1", dimensions=2
        )
        with self.assertRaisesRegex(RuntimeError, "index unavailable"):
            failing.remember("An apple is a fruit", memory_id="persisted")
        self.assertIsNotNone(self.memory.get("persisted"))

    def test_empty_rebuild_does_not_call_embedding_provider(self):
        class CountingProvider(FakeEmbeddingProvider):
            calls = 0
            def embed(self, request):
                self.calls += 1
                return super().embed(request)

        provider = CountingProvider()
        service = EmbeddingService()
        service.register_provider(provider)
        index = MemoryVectorIndex(
            self.memory, service, self.vectors, model="fake-v1", dimensions=2
        )
        self.assertEqual(index.rebuild(), 0)
        self.assertEqual(provider.calls, 0)


if __name__ == "__main__":
    unittest.main()
