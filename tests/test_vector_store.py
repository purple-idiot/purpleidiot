import unittest

from idiot.ai import InMemoryVectorStore, VectorRecord, VectorSearchResult


class VectorRecordTests(unittest.TestCase):
    def test_record_normalizes_vector_and_metadata(self):
        metadata = {
            "kind": "note",
            "nested": {"labels": ["one"], "details": {"owner": "ai"}},
        }
        record = VectorRecord("one", "first note", [1, 0], metadata)
        metadata["kind"] = "changed"
        metadata["nested"]["labels"].append("changed")
        metadata["nested"]["details"]["owner"] = "changed"
        self.assertEqual(record.vector, (1.0, 0.0))
        self.assertEqual(record.metadata["kind"], "note")
        self.assertEqual(record.metadata["nested"]["labels"], ("one",))
        self.assertEqual(record.metadata["nested"]["details"]["owner"], "ai")
        with self.assertRaises(TypeError):
            record.metadata["kind"] = "changed"
        with self.assertRaises(TypeError):
            record.metadata["nested"]["details"]["owner"] = "changed"
        with self.assertRaises(AttributeError):
            record.metadata["nested"]["labels"].append("changed")

    def test_record_rejects_invalid_fields_and_vectors(self):
        for args in (
            (" ", "text", [1.0]),
            ("id", " ", [1.0]),
            ("id", "text", []),
            ("id", "text", [0.0, 0.0]),
            ("id", "text", [True]),
            ("id", "text", [float("nan")]),
        ):
            with self.subTest(args=args):
                with self.assertRaises((TypeError, ValueError)):
                    VectorRecord(*args)


class InMemoryVectorStoreTests(unittest.TestCase):
    def setUp(self):
        self.store = InMemoryVectorStore()
        self.store.upsert(
            [
                VectorRecord("a", "apple", [1.0, 0.0], {"kind": "fruit"}),
                VectorRecord("b", "banana", [0.8, 0.2], {"kind": "fruit"}),
                VectorRecord("c", "car", [0.0, 1.0], {"kind": "vehicle"}),
                VectorRecord("d", "pear", [-1.0, 0.0], {"kind": "fruit"}),
            ]
        )

    def test_upsert_and_replace_existing_record(self):
        self.assertEqual(self.store.count, 4)
        self.assertEqual(
            self.store.upsert([VectorRecord("a", "green apple", [1.0, 0.0], {})]),
            1,
        )
        self.assertEqual(self.store.count, 4)
        self.assertEqual(self.store.search([1.0, 0.0])[0].record.text, "green apple")

    def test_search_returns_cosine_ranked_results(self):
        results = self.store.search([1.0, 0.0], top_k=3)
        self.assertEqual([result.record.id for result in results], ["a", "b", "c"])
        self.assertAlmostEqual(results[0].score, 1.0)
        self.assertGreater(results[1].score, results[2].score)

    def test_search_supports_metadata_equality_filter(self):
        results = self.store.search([1.0, 0.0], metadata_filter={"kind": "fruit"})
        self.assertEqual({result.record.id for result in results}, {"a", "b", "d"})

    def test_search_ties_are_deterministic(self):
        store = InMemoryVectorStore()
        store.upsert(
            [
                VectorRecord("z", "z", [1.0, 0.0]),
                VectorRecord("a", "a", [1.0, 0.0]),
            ]
        )
        self.assertEqual(
            [result.record.id for result in store.search([1.0, 0.0])],
            ["a", "z"],
        )

    def test_search_validates_query_and_top_k(self):
        with self.assertRaises(ValueError):
            self.store.search([0.0, 0.0])
        with self.assertRaises(ValueError):
            self.store.search([1.0, 0.0], top_k=0)
        with self.assertRaises(ValueError):
            self.store.search([1.0], top_k=True)
        with self.assertRaises(ValueError):
            self.store.search([1.0])
        with self.assertRaises(TypeError):
            self.store.search([1.0, 0.0], metadata_filter=[])

    def test_upsert_is_atomic_for_invalid_batch(self):
        before = self.store.count
        with self.assertRaises(ValueError):
            self.store.upsert(
                [
                    VectorRecord("new", "new", [1.0, 0.0]),
                    VectorRecord("bad", "bad", [1.0, 0.0, 0.0]),
                ]
            )
        self.assertEqual(self.store.count, before)
        with self.assertRaises(ValueError):
            self.store.upsert(
                [
                    VectorRecord("same", "one", [1.0, 0.0]),
                    VectorRecord("same", "two", [0.0, 1.0]),
                ]
            )
        self.assertEqual(self.store.count, before)

    def test_delete_returns_number_of_existing_records_removed(self):
        self.assertEqual(self.store.delete(["a", "missing", "a"]), 1)
        self.assertEqual(self.store.count, 3)
        self.assertEqual(self.store.delete(["b", "c", "d"]), 3)
        self.assertEqual(self.store.count, 0)

    def test_delete_validates_ids(self):
        with self.assertRaises(TypeError):
            self.store.delete("a")
        with self.assertRaises(ValueError):
            self.store.delete([" "])

    def test_cosine_search_handles_very_large_finite_values(self):
        store = InMemoryVectorStore()
        store.upsert([VectorRecord("large", "large values", [1e308, 1e308])])
        result = store.search([1e308, 1e308])[0]
        self.assertAlmostEqual(result.score, 1.0)

    def test_search_on_empty_store_returns_empty_tuple(self):
        self.assertEqual(InMemoryVectorStore().search([1.0, 0.0]), ())


class VectorSearchResultTests(unittest.TestCase):
    def test_result_requires_record_and_finite_score(self):
        record = VectorRecord("id", "text", [1.0])
        self.assertEqual(VectorSearchResult(record, 0.5).score, 0.5)
        with self.assertRaises(TypeError):
            VectorSearchResult({}, 0.5)
        with self.assertRaises(ValueError):
            VectorSearchResult(record, float("nan"))


if __name__ == "__main__":
    unittest.main()
