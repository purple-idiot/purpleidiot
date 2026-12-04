import os
import tempfile
import time
import unittest
from unittest.mock import patch

from idiot.ai import (
    EmbeddingResponse,
    EmbeddingService,
    MemoryService,
    MemoryVectorIndex,
    SQLiteMemoryStore,
    SQLiteVectorStore,
)


class DurableEmbeddingProvider:
    name = "durable-test"

    def embed(self, request):
        vectors = []
        for content in request.texts:
            lowered = content.lower()
            if "orchard" in lowered or "apple" in lowered or "fruit" in lowered:
                vectors.append([1.0, 0.0])
            else:
                vectors.append([0.0, 1.0])
        return EmbeddingResponse(
            vectors=vectors, provider=self.name, model=request.model
        )


class MemoryVectorReliabilityTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.memory_path = os.path.join(self.directory.name, "memories.sqlite3")
        self.vector_path = os.path.join(self.directory.name, "vectors.sqlite3")
        self.provider = DurableEmbeddingProvider()
        self.embeddings = EmbeddingService()
        self.embeddings.register_provider(self.provider)

    def tearDown(self):
        self.directory.cleanup()

    def _open_index(self):
        memory_store = SQLiteMemoryStore(self.memory_path)
        vector_store = SQLiteVectorStore(self.vector_path)
        memory = MemoryService(
            memory_store, owner_id="owner-a", namespace="workspace-a"
        )
        index = MemoryVectorIndex(
            memory, self.embeddings, vector_store,
            model="durable-v1", dimensions=2,
        )
        return memory_store, vector_store, memory, index

    def test_memory_and_vector_index_survive_independent_store_restart(self):
        memory_store, vector_store, memory, index = self._open_index()
        entry = index.remember("Apples grow in an orchard", kind="semantic")
        memory_store.close()
        vector_store.close()

        memory_store, vector_store, memory, index = self._open_index()
        try:
            results = index.semantic_search("fruit from an orchard")
            self.assertEqual([item.entry.id for item in results], [entry.id])
            self.assertEqual(results[0].entry.content, entry.content)
            self.assertEqual(vector_store.count, 1)
        finally:
            memory_store.close()
            vector_store.close()

    def test_sync_recovers_memory_after_transient_vector_upsert_failure(self):
        memory_store, vector_store, memory, index = self._open_index()

        class FailOnceVectorStore:
            def __init__(self, wrapped):
                self.wrapped = wrapped
                self.fail = True

            def upsert(self, records):
                if self.fail:
                    self.fail = False
                    raise RuntimeError("temporary vector outage")
                return self.wrapped.upsert(records)

            def search(self, *args, **kwargs):
                return self.wrapped.search(*args, **kwargs)

            def delete(self, ids):
                return self.wrapped.delete(ids)

        failing = MemoryVectorIndex(
            memory, self.embeddings, FailOnceVectorStore(vector_store),
            model="durable-v1", dimensions=2,
        )
        try:
            with self.assertRaisesRegex(RuntimeError, "temporary vector outage"):
                failing.remember("Apple orchard fruit", memory_id="recover-me")
            self.assertIsNotNone(memory.get("recover-me"))
            self.assertEqual(failing.sync("recover-me"), 1)
            results = failing.semantic_search("fruit")
            self.assertEqual([item.entry.id for item in results], ["recover-me"])
        finally:
            memory_store.close()
            vector_store.close()

    def test_rebuild_repairs_a_missing_vector_without_duplicate_records(self):
        memory_store, vector_store, memory, index = self._open_index()
        try:
            entry = index.remember("Apple orchard fruit", memory_id="rebuild-me")
            self.assertEqual(vector_store.delete([index._physical_id(entry.id)]), 1)
            self.assertEqual(index.rebuild(), 1)
            self.assertEqual(index.rebuild(), 1)
            self.assertEqual(vector_store.count, 1)
            self.assertEqual(
                [item.entry.id for item in index.semantic_search("fruit")],
                ["rebuild-me"],
            )
        finally:
            memory_store.close()
            vector_store.close()

    def test_expiry_purge_removes_expired_vector(self):
        memory_store, vector_store, memory, index = self._open_index()
        try:
            expired = index.remember(
                "Apple orchard fruit", memory_id="expires", ttl_seconds=0.01
            )
            time.sleep(0.03)
            memory.remember("Unrelated meeting notes", memory_id="active")
            self.assertEqual(index.purge_expired(), 1)
            self.assertIsNone(memory.get(expired.id))
            self.assertEqual(vector_store.count, 0)
        finally:
            memory_store.close()
            vector_store.close()

    def test_clear_removes_only_the_bound_scope_vectors(self):
        memory_store, vector_store, memory, index = self._open_index()
        other_memory = MemoryService(
            memory_store, owner_id="owner-b", namespace="workspace-a"
        )
        other_index = MemoryVectorIndex(
            other_memory, self.embeddings, vector_store,
            model="durable-v1", dimensions=2,
        )
        try:
            own = index.remember("Apple orchard fruit", memory_id="own")
            foreign = other_index.remember("Another apple fruit", memory_id="foreign")
            self.assertEqual(index.clear(), 1)
            self.assertIsNone(memory.get(own.id))
            self.assertIsNotNone(other_memory.get(foreign.id))
            self.assertEqual(vector_store.count, 1)
            self.assertEqual(
                [item.entry.id for item in other_index.semantic_search("fruit")],
                ["foreign"],
            )
        finally:
            memory_store.close()
            vector_store.close()

    def test_expiry_purge_paginates_all_expired_memories_and_preserves_other_scope(self):
        memory_store, vector_store, memory, index = self._open_index()
        other_memory = MemoryService(
            memory_store, owner_id="owner-b", namespace="workspace-a"
        )
        other_index = MemoryVectorIndex(
            other_memory, self.embeddings, vector_store,
            model="durable-v1", dimensions=2,
        )
        try:
            expired = [
                index.remember(
                    "Expired orchard memory {}".format(number),
                    memory_id="expired-{}".format(number),
                    ttl_seconds=0.01,
                )
                for number in range(5)
            ]
            active = index.remember("Active own memory", memory_id="active-own")
            foreign = other_index.remember(
                "Active foreign memory", memory_id="active-foreign"
            )
            time.sleep(0.03)
            with patch("idiot.ai.memory_vector_index._MEMORY_PAGE_SIZE", 2):
                self.assertEqual(index.purge_expired(), 5)
            self.assertTrue(all(memory.get(item.id) is None for item in expired))
            self.assertIsNotNone(memory.get(active.id))
            self.assertIsNotNone(other_memory.get(foreign.id))
            self.assertEqual(vector_store.count, 2)
            self.assertEqual(
                {item.entry.id for item in other_index.semantic_search("memory")},
                {"active-foreign"},
            )
        finally:
            memory_store.close()
            vector_store.close()

    def test_vector_count_mismatch_from_embedding_provider_fails_closed(self):
        memory_store, vector_store, memory, index = self._open_index()
        try:
            memory.remember("First apple")
            memory.remember("Second apple")

            class ShortEmbeddingService:
                default_provider = "durable-test"

                def embed(self, texts, model=None, dimensions=None):
                    return EmbeddingResponse(
                        vectors=[[1.0, 0.0]],
                        provider="durable-test",
                        model=model,
                    )

            broken = MemoryVectorIndex(
                memory, ShortEmbeddingService(), vector_store,
                model="durable-v1", dimensions=2,
            )
            with self.assertRaisesRegex(ValueError, "vector count"):
                broken.rebuild()
            self.assertEqual(vector_store.count, 0)
        finally:
            memory_store.close()
            vector_store.close()


if __name__ == "__main__":
    unittest.main()
