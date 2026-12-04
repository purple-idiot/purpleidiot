import unittest

from idiot.ai import (
    AIService,
    Document,
    DocumentChunk,
    GroundedAnswer,
    InMemoryVectorStore,
    RAGService,
    TextChunker,
)
from idiot.ai.contracts import TextGenerationResponse
from idiot.ai.embeddings import EmbeddingResponse


class FakeEmbeddingProvider:
    name = "fake-embeddings"

    def embed(self, request):
        return EmbeddingResponse(
            vectors=[[1.0, 0.0] for _ in request.texts],
            provider=self.name,
            model="fake",
        )


class FakeTextProvider:
    name = "fake-text"

    def __init__(self, text="The framework is modular."):
        self.text = text
        self.last_request = None

    def generate_text(self, request):
        self.last_request = request
        return TextGenerationResponse(
            text=self.text,
            provider=self.name,
            model="fake",
        )


def make_ai(text="The framework is modular."):
    ai = AIService()
    ai.embeddings.register_provider(FakeEmbeddingProvider())
    ai.register_provider(FakeTextProvider(text))
    return ai


class DocumentTests(unittest.TestCase):
    def test_document_validates_and_freezes_metadata(self):
        metadata = {"team": "core"}
        document = Document("doc-1", "Document body", title="Overview", metadata=metadata)
        metadata["team"] = "changed"
        self.assertEqual(document.metadata["team"], "core")
        with self.assertRaises(TypeError):
            document.metadata["team"] = "changed"

    def test_document_and_chunk_metadata_are_deeply_immutable(self):
        metadata = {
            "nested": {
                "tags": ["core"],
                "settings": {"enabled": True},
            }
        }
        document = Document("doc-deep", "Document body", metadata=metadata)
        chunk = DocumentChunk(
            "chunk-deep", "doc-deep", 0, "Chunk body", metadata=metadata
        )

        metadata["nested"]["tags"].append("mutated")
        metadata["nested"]["settings"]["enabled"] = False

        for record in (document, chunk):
            self.assertEqual(record.metadata["nested"]["tags"], ("core",))
            self.assertTrue(record.metadata["nested"]["settings"]["enabled"])
            with self.assertRaises(TypeError):
                record.metadata["nested"]["settings"]["enabled"] = False
            with self.assertRaises(AttributeError):
                record.metadata["nested"]["tags"].append("mutated")

    def test_document_rejects_invalid_fields(self):
        with self.assertRaises(ValueError):
            Document(" ", "body")
        with self.assertRaises(ValueError):
            Document("doc", " ")
        with self.assertRaises(TypeError):
            Document("doc", "body", metadata=[])


class TextChunkerTests(unittest.TestCase):
    def test_chunks_respect_size_and_overlap(self):
        document = Document("doc", "one two three four five six seven eight nine ten")
        chunks = TextChunker(chunk_size=18, overlap=5).chunk(document)
        self.assertGreater(len(chunks), 1)
        self.assertTrue(all(len(chunk.text) <= 18 for chunk in chunks))
        self.assertEqual([chunk.index for chunk in chunks], list(range(len(chunks))))
        self.assertEqual(len({chunk.id for chunk in chunks}), len(chunks))
        self.assertTrue(any(
            set(chunks[index].text.split()) & set(chunks[index + 1].text.split())
            for index in range(len(chunks) - 1)
        ))

    def test_chunker_handles_long_unbroken_text(self):
        chunks = TextChunker(chunk_size=4, overlap=1).chunk(Document("doc", "abcdefghij"))
        self.assertEqual([chunk.text for chunk in chunks], ["abcd", "defg", "ghij"])

    def test_chunker_validates_configuration(self):
        for kwargs in (
            {"chunk_size": 0},
            {"chunk_size": 5, "overlap": 5},
            {"chunk_size": 5, "overlap": -1},
            {"chunk_size": True},
        ):
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(ValueError):
                    TextChunker(**kwargs)


class RAGServiceTests(unittest.TestCase):
    def setUp(self):
        self.ai = make_ai()
        self.store = InMemoryVectorStore()
        self.rag = RAGService(
            self.ai,
            self.store,
            chunker=TextChunker(chunk_size=24, overlap=4),
        )

    def test_ingest_embeds_and_stores_document_chunks_with_metadata(self):
        result = self.rag.ingest(
            Document(
                "guide",
                "Purple Idiot is a modular framework for developers.",
                title="Developer guide",
                source="guide.md",
                metadata={"workspace": "purple"},
            )
        )
        self.assertGreater(result.chunk_count, 1)
        self.assertEqual(result.stored_count, result.chunk_count)
        self.assertEqual(self.store.count, result.chunk_count)
        first = self.store.search([1.0, 0.0])[0].record
        self.assertEqual(first.metadata["document_id"], "guide")
        self.assertEqual(first.metadata["title"], "Developer guide")
        self.assertEqual(first.metadata["workspace"], "purple")

    def test_reingesting_shorter_document_removes_old_chunks(self):
        long_text = "one two three four five six seven eight nine ten eleven twelve"
        self.rag.ingest(Document("guide", long_text))
        self.assertGreater(self.store.count, 1)
        result = self.rag.ingest(Document("guide", "A short replacement."))
        self.assertEqual(self.store.count, 1)
        self.assertEqual(self.store.count, result.chunk_count)

    def test_retrieve_uses_embedding_service_and_metadata_filter(self):
        self.rag.ingest(Document("guide", "Purple Idiot is modular.", metadata={"kind": "guide"}))
        self.rag.ingest(Document("note", "Another framework note.", metadata={"kind": "note"}))
        results = self.rag.retrieve("What is Purple Idiot?", metadata_filter={"kind": "guide"})
        self.assertTrue(results)
        self.assertTrue(all(item.record.metadata["kind"] == "guide" for item in results))

    def test_answer_uses_retrieved_context_and_returns_sources(self):
        answer_rag = RAGService(
            self.ai,
            self.store,
            chunker=TextChunker(chunk_size=100, overlap=10),
        )
        answer_rag.ingest(
            Document("guide", "Purple Idiot is a modular framework.", title="Guide")
        )
        answer = answer_rag.answer("What is Purple Idiot?")
        self.assertIsInstance(answer, GroundedAnswer)
        self.assertEqual(answer.answer, "The framework is modular.")
        self.assertFalse(answer.abstained)
        self.assertTrue(answer.sources)
        provider = self.ai._providers.get("fake-text")
        self.assertIn("Purple Idiot is a modular framework.", provider.last_request.prompt)
        self.assertIn("[source:", provider.last_request.prompt)

    def test_answer_abstains_without_retrieved_sources(self):
        answer = self.rag.answer("What is in the empty knowledge base?")
        self.assertTrue(answer.abstained)
        self.assertEqual(answer.answer, "")
        self.assertEqual(answer.sources, ())

    def test_answer_validates_context_limit(self):
        with self.assertRaises(ValueError):
            self.rag.answer("question", max_context_chars=0)

    def test_invalid_dependencies_are_rejected(self):
        with self.assertRaises(TypeError):
            RAGService(object(), self.store)
        with self.assertRaises(TypeError):
            RAGService(self.ai, object())


if __name__ == "__main__":
    unittest.main()
