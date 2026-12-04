import os
import tempfile
import unittest

from idiot.ai import SQLiteVectorStore, VectorRecord


class SQLiteVectorStoreTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.directory.name, "vectors.sqlite3")
        self.store = SQLiteVectorStore(self.path)
        self.store.upsert(
            [
                VectorRecord("a", "apple", [1.0, 0.0], {"kind": "fruit"}),
                VectorRecord("b", "banana", [0.8, 0.2], {"kind": "fruit"}),
                VectorRecord("c", "car", [0.0, 1.0], {"kind": "vehicle"}),
            ]
        )

    def tearDown(self):
        self.store.close()
        self.directory.cleanup()

    def test_records_persist_after_reopening_database(self):
        self.store.close()
        reopened = SQLiteVectorStore(self.path)
        try:
            self.assertEqual(reopened.count, 3)
            results = reopened.search([1.0, 0.0], top_k=2)
            self.assertEqual([item.record.id for item in results], ["a", "b"])
            self.assertEqual(results[0].record.text, "apple")
            self.assertEqual(results[0].record.metadata["kind"], "fruit")
        finally:
            reopened.close()

    def test_upsert_replaces_record_without_changing_count(self):
        self.assertEqual(
            self.store.upsert(
                [VectorRecord("a", "green apple", [1.0, 0.0], {"kind": "fruit"})]
            ),
            1,
        )
        self.assertEqual(self.store.count, 3)
        self.assertEqual(self.store.search([1.0, 0.0])[0].record.text, "green apple")

    def test_search_ranks_cosine_similarity_and_filters_metadata(self):
        results = self.store.search(
            [1.0, 0.0], top_k=5, metadata_filter={"kind": "fruit"}
        )
        self.assertEqual([item.record.id for item in results], ["a", "b"])
        self.assertAlmostEqual(results[0].score, 1.0)

    def test_search_has_deterministic_ties(self):
        self.store.upsert(
            [
                VectorRecord("z", "z", [1.0, 0.0]),
                VectorRecord("d", "d", [1.0, 0.0]),
            ]
        )
        self.assertEqual(
            [item.record.id for item in self.store.search([1.0, 0.0])][:2],
            ["a", "d"],
        )

    def test_upsert_rejects_dimension_mismatch_atomically(self):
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
            self.store.upsert([VectorRecord("bad-dim", "bad", [1.0, 0.0, 0.0])])
        self.assertEqual(self.store.count, before)

    def test_vector_record_rejects_non_json_metadata_before_upsert(self):
        before = self.store.count
        with self.assertRaises(TypeError):
            VectorRecord("invalid", "invalid", [1.0, 0.0], {"bad": object()})
        with self.assertRaises(TypeError):
            VectorRecord(
                "invalid-nested",
                "invalid",
                [1.0, 0.0],
                {"nested": {"bad": object()}},
            )
        self.assertEqual(self.store.count, before)

    def test_delete_returns_number_of_existing_records_removed(self):
        self.assertEqual(self.store.delete(["a", "missing", "a"]), 1)
        self.assertEqual(self.store.count, 2)
        self.assertEqual(self.store.delete(["b", "c"]), 2)
        self.assertEqual(self.store.count, 0)
        self.assertEqual(
            self.store.upsert([VectorRecord("new-dim", "new", [1.0, 0.0, 0.0])]),
            1,
        )

    def test_validates_search_arguments(self):
        with self.assertRaises(ValueError):
            self.store.search([0.0, 0.0])
        with self.assertRaises(ValueError):
            self.store.search([1.0, 0.0], top_k=0)
        with self.assertRaises(ValueError):
            self.store.search([1.0], top_k=True)
        with self.assertRaises(TypeError):
            self.store.search([1.0, 0.0], metadata_filter=[])

    def test_context_manager_closes_store(self):
        store = SQLiteVectorStore(":memory:")
        with store as entered:
            self.assertIs(entered, store)
            self.assertEqual(store.count, 0)
        with self.assertRaises(RuntimeError):
            _ = store.count

    def test_close_is_idempotent_and_operations_after_close_fail(self):
        self.store.close()
        self.store.close()
        with self.assertRaises(RuntimeError):
            self.store.search([1.0, 0.0])
        with self.assertRaises(RuntimeError):
            self.store.delete(["a"])

    def test_constructor_validates_path_and_timeout(self):
        for path, timeout in (("", 1), ("db.sqlite", -1), ("db.sqlite", float("nan"))):
            with self.subTest(path=path, timeout=timeout):
                with self.assertRaises(ValueError):
                    SQLiteVectorStore(path, timeout=timeout)


if __name__ == "__main__":
    unittest.main()
