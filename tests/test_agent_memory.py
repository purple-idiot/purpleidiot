import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from idiot.ai import (
    Agent,
    AgentMemory,
    MemoryCandidate,
    MemoryExtractionService,
    MemoryIntelligence,
    MemoryService,
    MemoryVectorIndex,
    SQLiteMemoryReviewStore,
    SQLiteMemoryStore,
    TextGenerationResponse,
)
from idiot.exceptions import AgentProtocolError
from idiot.ai import Tool


class FixedExtractor:
    def __init__(self, candidates):
        self.candidates = tuple(candidates)
        self.calls = []

    def extract(self, text, *, source_ref):
        self.calls.append((text, source_ref))
        return self.candidates


class FakeEmbeddingService:
    default_provider = "test-embeddings"

    def embed(self, texts, *, model, dimensions):
        return SimpleNamespace(
            vectors=[[1.0, 0.0] for _ in texts],
            provider=self.default_provider,
            model=model,
            dimensions=dimensions,
        )


class FailOnceVectorStore:
    def __init__(self):
        from idiot.ai import InMemoryVectorStore
        self.store = InMemoryVectorStore()
        self.fail = True

    def upsert(self, records):
        if self.fail:
            self.fail = False
            raise RuntimeError("temporary vector outage")
        return self.store.upsert(records)

    def search(self, *args, **kwargs):
        return self.store.search(*args, **kwargs)

    def delete(self, *args, **kwargs):
        return self.store.delete(*args, **kwargs)


class AgentMemoryTests(unittest.TestCase):
    def _candidate(self, *, sensitivity="ordinary"):
        return MemoryCandidate(
            content="The project uses Python.",
            proposed_kind="semantic",
            source_ref="app:source-1",
            confidence=0.95,
            rationale="Explicitly stated in the supplied source.",
            evidence="The project uses Python.",
            fact_key="project.language",
            sensitivity=sensitivity,
        )

    def _build(self, root, *, vector_store=None, owner_id="user-1", namespace="workspace-1", candidate=None):
        memory_store = SQLiteMemoryStore(str(Path(root) / "memory.sqlite3"))
        memory = MemoryService(
            memory_store, owner_id=owner_id, namespace=namespace
        )
        if vector_store is None:
            from idiot.ai import InMemoryVectorStore
            vector_store = InMemoryVectorStore()
        index = MemoryVectorIndex(
            memory, FakeEmbeddingService(), vector_store,
            model="test-model", dimensions=2,
        )
        queue = SQLiteMemoryReviewStore(
            str(Path(root) / "reviews.sqlite3"),
            owner_id=owner_id,
            namespace=namespace,
        )
        extractor = FixedExtractor([candidate or self._candidate()])
        extraction = MemoryExtractionService(
            extractor, intelligence=MemoryIntelligence()
        )
        adapter = AgentMemory(index, extraction, queue)
        return memory_store, memory, index, queue, extractor, adapter

    def test_proposal_is_queued_but_not_persisted_until_explicit_approval(self):
        with tempfile.TemporaryDirectory() as root:
            memory_store, memory, index, queue, extractor, adapter = self._build(root)
            try:
                records = adapter.propose(
                    "The project uses Python.",
                    source_ref="app:source-1",
                )
                self.assertEqual(len(records), 1)
                self.assertEqual(records[0].status, "pending")
                self.assertEqual(memory.list(), ())
                self.assertEqual(
                    extractor.calls,
                    [("The project uses Python.", "app:source-1")],
                )

                approved = adapter.decide(
                    records[0].review_id,
                    action="approve",
                    reviewer="authenticated-user",
                )
                self.assertEqual(approved.status, "approved")
                self.assertEqual(memory.list(), ())

                saved = adapter.commit(records[0].review_id)
                self.assertEqual(saved.content, "The project uses Python.")
                self.assertEqual(queue.get(records[0].review_id).status, "committed")
                self.assertEqual(len(adapter.hybrid_search("project language")), 1)
            finally:
                queue.close()
                memory_store.close()

    def test_rejected_proposal_cannot_be_committed(self):
        with tempfile.TemporaryDirectory() as root:
            memory_store, memory, index, queue, extractor, adapter = self._build(root)
            try:
                record = adapter.propose(
                    "The project uses Python.", source_ref="app:source-1"
                )[0]
                adapter.decide(
                    record.review_id, action="reject", reviewer="authenticated-user"
                )
                with self.assertRaises(ValueError):
                    adapter.commit(record.review_id)
                self.assertEqual(memory.list(), ())
            finally:
                queue.close()
                memory_store.close()

    def test_scope_mismatch_is_rejected(self):
        with tempfile.TemporaryDirectory() as root:
            memory_store = SQLiteMemoryStore(str(Path(root) / "memory.sqlite3"))
            memory = MemoryService(
                memory_store, owner_id="user-1", namespace="workspace-1"
            )
            from idiot.ai import InMemoryVectorStore
            index = MemoryVectorIndex(
                memory, FakeEmbeddingService(), InMemoryVectorStore(),
                model="test-model", dimensions=2,
            )
            queue = SQLiteMemoryReviewStore(
                str(Path(root) / "reviews.sqlite3"),
                owner_id="another-user",
                namespace="workspace-1",
            )
            try:
                extraction = MemoryExtractionService(FixedExtractor([]))
                with self.assertRaisesRegex(ValueError, "scope must match"):
                    AgentMemory(index, extraction, queue)
            finally:
                queue.close()
                memory_store.close()

    def test_vector_failure_after_commit_is_recoverable(self):
        with tempfile.TemporaryDirectory() as root:
            vector_store = FailOnceVectorStore()
            memory_store, memory, index, queue, extractor, adapter = self._build(
                root, vector_store=vector_store
            )
            try:
                record = adapter.propose(
                    "The project uses Python.", source_ref="app:source-1"
                )[0]
                adapter.decide(
                    record.review_id, action="approve", reviewer="authenticated-user"
                )
                with self.assertRaisesRegex(RuntimeError, "temporary vector outage"):
                    adapter.commit(record.review_id)

                saved = memory.list()[0]
                self.assertEqual(saved.content, "The project uses Python.")
                self.assertEqual(queue.get(record.review_id).status, "committed")

                retried = adapter.commit(record.review_id)
                self.assertEqual(retried.id, saved.id)
                self.assertEqual(len(adapter.hybrid_search("project language")), 1)
            finally:
                queue.close()
                memory_store.close()

    def test_agent_run_never_triggers_memory_extraction_or_writes(self):
        with tempfile.TemporaryDirectory() as root:
            memory_store, memory, index, queue, extractor, adapter = self._build(root)
            try:
                class ScriptedAI:
                    def generate_text(self, prompt, **kwargs):
                        return TextGenerationResponse(
                            text='{"type":"final","output":"Done."}',
                            provider="scripted",
                            model="test",
                        )

                agent = Agent("read-only", ScriptedAI(), memory_index=adapter)
                self.assertEqual(agent.run("Do a task.").output, "Done.")
                self.assertEqual(extractor.calls, [])
                self.assertEqual(queue.list(), ())
                self.assertEqual(memory.list(), ())
            finally:
                queue.close()
                memory_store.close()

    def test_secret_candidate_is_never_persisted(self):
        with tempfile.TemporaryDirectory() as root:
            memory_store, memory, index, queue, extractor, adapter = self._build(
                root, candidate=self._candidate(sensitivity="secret")
            )
            try:
                record = adapter.propose(
                    "The project uses Python.", source_ref="app:source-1"
                )[0]
                adapter.decide(
                    record.review_id, action="approve", reviewer="authenticated-user"
                )
                with self.assertRaisesRegex(ValueError, "secret candidates"):
                    adapter.commit(record.review_id)
                self.assertEqual(memory.list(), ())
                self.assertEqual(queue.get(record.review_id).status, "approved")
            finally:
                queue.close()
                memory_store.close()


if __name__ == "__main__":
    unittest.main()
