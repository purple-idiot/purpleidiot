import time
import unittest

from idiot.ai import (
    EmbeddingResponse,
    EmbeddingService,
    InMemoryVectorStore,
    MemoryService,
    MemoryVectorIndex,
    SQLiteMemoryStore,
)
from idiot.exceptions import ProviderNotConfiguredError


class RetrievalEmbeddingProvider:
    name = "retrieval-test"

    def embed(self, request):
        vectors = []
        for text in request.texts:
            lowered = text.lower()
            if "orchard" in lowered and "apple" not in lowered:
                vectors.append([0.8, 0.6])
            elif any(word in lowered for word in ("apple", "fruit", "sweet")):
                vectors.append([1.0, 0.0])
            else:
                vectors.append([0.0, 1.0])
        return EmbeddingResponse(
            vectors=vectors, provider=self.name, model=request.model
        )


class MemoryRetrievalTests(unittest.TestCase):
    def setUp(self):
        self.store = SQLiteMemoryStore(":memory:")
        self.memory = MemoryService(
            self.store, owner_id="owner-a", namespace="workspace-a"
        )
        self.embeddings = EmbeddingService()
        self.embeddings.register_provider(RetrievalEmbeddingProvider())
        self.vectors = InMemoryVectorStore()
        self.index = MemoryVectorIndex(
            self.memory, self.embeddings, self.vectors,
            model="retrieval-v1", dimensions=2,
        )

    def tearDown(self):
        self.store.close()

    def test_semantic_search_retrieves_paraphrased_memory(self):
        entry = self.index.remember(
            "Apples are crisp orchard produce", kind="semantic"
        )
        results = self.index.semantic_search("sweet fruit", limit=5)
        self.assertEqual([item.entry.id for item in results], [entry.id])
        self.assertGreater(results[0].score, 0.7)
        self.assertEqual(results[0].entry.content, entry.content)

    def test_kind_filter_is_applied_to_semantic_search(self):
        semantic = self.index.remember("Apple fruit fact", kind="semantic")
        self.index.remember("Apple fruit episode", kind="episodic")
        results = self.index.semantic_search("sweet fruit", kind="semantic")
        self.assertEqual([item.entry.id for item in results], [semantic.id])

    def test_hybrid_search_fuses_lexical_and_semantic_rankings(self):
        exact = self.index.remember("Apple is a fruit", kind="semantic")
        semantic_only = self.index.remember("Orchard produce is sweet", kind="semantic")
        results = self.index.hybrid_search("apple", limit=5)
        self.assertEqual(results[0].entry.id, exact.id)
        self.assertEqual(results[0].lexical_rank, 1)
        self.assertEqual(results[0].semantic_rank, 1)
        self.assertEqual(results[1].entry.id, semantic_only.id)
        self.assertIsNone(results[1].lexical_rank)
        self.assertEqual(results[1].semantic_rank, 2)
        self.assertGreater(results[0].score, results[1].score)

    def test_deleted_memory_vector_is_cleaned_and_never_returned(self):
        entry = self.index.remember("Apple orchard fruit")
        self.memory.forget(entry.id)
        # Keep the scope non-empty so retrieval examines and cleans the stale vector.
        self.memory.remember("Meeting notes unrelated to fruit", memory_id="other")
        results = self.index.semantic_search("sweet fruit")
        self.assertEqual(results, ())
        self.assertEqual(self.vectors.count, 0)

    def test_replaced_memory_with_stale_vector_is_not_returned(self):
        old = self.index.remember("Apple orchard fruit", memory_id="stable")
        self.memory.remember("Meeting notes about a server", memory_id="stable")
        results = self.index.semantic_search("sweet fruit")
        self.assertEqual(results, ())
        self.assertEqual(self.vectors.count, 0)
        self.assertNotEqual(old.created_at, self.memory.get("stable").created_at)

    def test_owner_and_namespace_are_isolated_in_shared_vector_store(self):
        other_memory = MemoryService(
            self.store, owner_id="owner-b", namespace="workspace-b"
        )
        other_index = MemoryVectorIndex(
            other_memory, self.embeddings, self.vectors,
            model="retrieval-v1", dimensions=2,
        )
        own = self.index.remember("Apple orchard fruit")
        other_index.remember("Apple orchard fruit belonging elsewhere")
        results = self.index.semantic_search("sweet fruit")
        self.assertEqual([item.entry.id for item in results], [own.id])

    def test_empty_scope_needs_no_embedding_provider(self):
        service = EmbeddingService()
        index = MemoryVectorIndex(
            self.memory, service, self.vectors,
            model="retrieval-v1", dimensions=2,
        )
        self.assertEqual(index.semantic_search("anything"), ())
        self.assertEqual(index.hybrid_search("anything"), ())

    def test_nonempty_scope_without_provider_fails_explicitly(self):
        service = EmbeddingService()
        self.memory.remember("A stored memory")
        index = MemoryVectorIndex(
            self.memory, service, self.vectors,
            model="retrieval-v1", dimensions=2,
        )
        with self.assertRaises(ProviderNotConfiguredError):
            index.semantic_search("stored")
        with self.assertRaises(ProviderNotConfiguredError):
            index.hybrid_search("stored")

    def test_expired_memory_is_not_returned(self):
        entry = self.index.remember(
            "Apple orchard fruit", kind="working", ttl_seconds=0.01
        )
        time.sleep(0.03)
        self.assertEqual(self.index.semantic_search("sweet fruit"), ())
        self.assertIsNone(self.memory.get(entry.id))

    def test_search_validates_query_kind_and_limit(self):
        with self.assertRaises(ValueError):
            self.index.semantic_search(" ")
        with self.assertRaises(ValueError):
            self.index.semantic_search("apple", limit=0)
        with self.assertRaises(ValueError):
            self.index.semantic_search("apple", kind="unknown")
        with self.assertRaises(ValueError):
            self.index.hybrid_search("apple", rrf_k=0)


if __name__ == "__main__":
    unittest.main()
