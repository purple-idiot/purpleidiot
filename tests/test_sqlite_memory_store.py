import os
import tempfile
import unittest

from idiot.ai import MemoryEntry, MemoryService, SQLiteMemoryStore
from idiot.ai.memory import memory_snapshot_digest


class SQLiteMemoryStoreTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.directory.name, "memory.sqlite3")
        self.store = SQLiteMemoryStore(self.path)
        self.memory = MemoryService(
            self.store, owner_id="user-a", namespace="workspace-a",
            working_ttl_seconds=3600,
        )

    def tearDown(self):
        self.store.close()
        self.directory.cleanup()

    def test_records_persist_after_reopening_database(self):
        saved = self.memory.remember(
            "The user prefers concise technical updates.",
            kind="semantic",
            memory_id="preference-1",
            source="explicit-user-preference",
            metadata={"confidence": "explicit"},
        )
        self.store.close()
        self.store = SQLiteMemoryStore(self.path)
        self.memory = MemoryService(
            self.store, owner_id="user-a", namespace="workspace-a"
        )

        restored = self.memory.get("preference-1")
        self.assertEqual(restored, saved)
        self.assertEqual(restored.source, "explicit-user-preference")
        self.assertEqual(restored.metadata["confidence"], "explicit")

    def test_owner_and_namespace_are_enforced_for_all_reads_and_deletes(self):
        self.memory.remember("Alpha workspace memory", memory_id="same-id")
        other_owner = MemoryService(
            self.store, owner_id="user-b", namespace="workspace-a"
        )
        other_workspace = MemoryService(
            self.store, owner_id="user-a", namespace="workspace-b"
        )
        other_owner.remember("Other owner memory", memory_id="same-id")
        other_workspace.remember("Other workspace memory", memory_id="same-id")

        self.assertEqual(self.memory.get("same-id").content, "Alpha workspace memory")
        self.assertIsNone(other_owner.get("not-present"))
        self.assertEqual(
            [item.content for item in other_owner.list()],
            ["Other owner memory"],
        )
        self.assertEqual(
            [item.content for item in other_workspace.search("workspace")],
            ["Other workspace memory"],
        )
        self.assertTrue(self.memory.forget("same-id"))
        self.assertIsNone(self.memory.get("same-id"))
        self.assertEqual(other_owner.get("same-id").content, "Other owner memory")
        self.assertEqual(
            other_workspace.get("same-id").content, "Other workspace memory"
        )

    def test_memory_kinds_and_working_default_retention(self):
        episodic = self.memory.remember("A meeting happened", kind="episodic")
        semantic = self.memory.remember("The project uses Python", kind="semantic")
        working = self.memory.remember("Current task context", kind="working")

        self.assertIsNone(episodic.expires_at)
        self.assertIsNone(semantic.expires_at)
        self.assertIsNotNone(working.expires_at)
        self.assertEqual(
            {item.kind for item in self.memory.list()},
            {"episodic", "semantic", "working"},
        )
        self.assertEqual(
            [item.kind for item in self.memory.list(kind="working")],
            ["working"],
        )

    def test_list_supports_stable_offset_pagination(self):
        for number in range(5):
            self.memory.remember("Paged memory {}".format(number), memory_id="page-{}".format(number))
        all_ids = [entry.id for entry in self.memory.list(limit=10)]
        first = self.memory.list(limit=2, offset=0)
        second = self.memory.list(limit=2, offset=2)
        third = self.memory.list(limit=2, offset=4)
        self.assertEqual([entry.id for entry in first + second + third], all_ids)
        with self.assertRaises(ValueError):
            self.memory.list(offset=-1)
        with self.assertRaises(ValueError):
            self.memory.list(offset=True)

    def test_search_is_scoped_case_insensitive_and_kind_filterable(self):
        self.memory.remember(
            "Purple Idiot uses a modular architecture",
            kind="semantic",
            source="architecture.md",
        )
        self.memory.remember("A conversation about lunch", kind="episodic")
        matches = self.memory.search("PURPLE IDIOT", kind="semantic")
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0].source, "architecture.md")
        self.assertEqual(self.memory.search("purple idiot", kind="episodic"), ())

    def test_expired_entries_are_hidden_and_can_be_purged(self):
        entry = self.memory.remember(
            "Temporary working context", kind="working", ttl_seconds=30
        )
        self.assertEqual(len(self.memory.list()), 1)
        self.assertEqual(
            self.store.purge_expired(
                owner_id="user-a",
                namespace="workspace-a",
                now=entry.expires_at,
            ),
            1,
        )
        self.assertIsNone(self.memory.get(entry.id))
        self.assertEqual(self.memory.list(include_expired=True), ())


    def test_expired_records_are_hidden_from_default_list_and_search(self):
        expired = MemoryEntry(
            id="expired",
            owner_id="user-a",
            namespace="workspace-a",
            kind="working",
            content="Old task context",
            created_at="2020-01-01T00:00:00+00:00",
            expires_at="2020-01-02T00:00:00+00:00",
        )
        self.store.put(expired)

        self.assertEqual(self.memory.list(), ())
        self.assertEqual(self.memory.search("Old task"), ())
        self.assertEqual(
            [item.id for item in self.memory.list(include_expired=True)],
            ["expired"],
        )

    def test_expiry_purge_cannot_delete_another_scope(self):
        expired = MemoryEntry(
            id="expired-other",
            owner_id="user-b",
            namespace="workspace-a",
            kind="working",
            content="Other owner's old context",
            created_at="2020-01-01T00:00:00+00:00",
            expires_at="2020-01-02T00:00:00+00:00",
        )
        self.store.put(expired)
        self.assertEqual(self.memory.purge_expired(), 0)
        self.assertEqual(
            [
                item.id
                for item in self.store.list(
                    owner_id="user-b",
                    namespace="workspace-a",
                    include_expired=True,
                )
            ],
            ["expired-other"],
        )

    def test_clear_only_removes_the_bound_scope(self):
        self.memory.remember("One")
        self.memory.remember("Two")
        other = MemoryService(
            self.store, owner_id="user-a", namespace="workspace-b"
        )
        other.remember("Keep this")
        self.assertEqual(self.memory.clear(), 2)
        self.assertEqual(self.memory.list(), ())
        self.assertEqual(len(other.list()), 1)

    def test_validation_rejects_invalid_scope_kind_and_retention(self):
        with self.assertRaises(ValueError):
            MemoryService(self.store, owner_id="", namespace="workspace-a")
        with self.assertRaises(ValueError):
            self.memory.remember("content", kind="working-memory")
        with self.assertRaises(ValueError):
            self.memory.remember("content", ttl_seconds=0)
        with self.assertRaises(ValueError):
            self.memory.list(limit=0)
        with self.assertRaises(ValueError):
            self.memory.search(" ")
        with self.assertRaises(TypeError):
            self.memory.remember("content", metadata=[])

    def test_non_json_metadata_is_rejected_without_writing(self):
        with self.assertRaises(ValueError):
            self.memory.remember(
                "This must not be persisted", metadata={"not-json": object()}
            )
        self.assertEqual(self.memory.list(), ())

    def test_snapshot_write_is_idempotent_for_same_memory_id_and_intent(self):
        saved = self.memory.remember_if_snapshot(
            "Approved memory",
            expected_snapshot=memory_snapshot_digest(()),
            kind="semantic",
            memory_id="review:stable-id",
            source="conversation:stable",
            metadata={"candidate_id": "candidate-stable"},
        )
        retried = self.memory.remember_if_snapshot(
            "Approved memory",
            expected_snapshot="0" * 64,
            kind="semantic",
            memory_id="review:stable-id",
            source="conversation:stable",
            metadata={"candidate_id": "candidate-stable"},
            idempotent=True,
        )
        self.assertEqual(retried, saved)
        self.assertEqual(len(self.memory.list()), 1)

    def test_idempotent_snapshot_retry_requires_stable_memory_id(self):
        with self.assertRaisesRegex(ValueError, "caller-supplied stable memory_id"):
            self.memory.remember_if_snapshot(
                "Stable content",
                expected_snapshot=memory_snapshot_digest(()),
                idempotent=True,
            )

    def test_snapshot_retry_requires_explicit_idempotency(self):
        self.memory.remember_if_snapshot(
            "Stable content",
            expected_snapshot=memory_snapshot_digest(()),
            kind="semantic",
            memory_id="review:explicit-retry",
        )
        with self.assertRaisesRegex(ValueError, "explicit idempotent retry"):
            self.memory.remember_if_snapshot(
                "Stable content",
                expected_snapshot=memory_snapshot_digest(()),
                kind="semantic",
                memory_id="review:explicit-retry",
            )

    def test_snapshot_write_rejects_memory_id_collision_with_different_intent(self):
        self.memory.remember("First approved content", kind="semantic", memory_id="review:collision")
        with self.assertRaisesRegex(ValueError, "different content or provenance"):
            self.memory.remember_if_snapshot(
                "Different content",
                expected_snapshot=memory_snapshot_digest(()),
                kind="semantic",
                memory_id="review:collision",
                idempotent=True,
            )
        self.assertEqual(len(self.memory.list()), 1)

    def test_close_is_idempotent_and_operations_after_close_fail(self):
        self.store.close()
        self.store.close()
        with self.assertRaises(RuntimeError):
            self.memory.list()



    def test_expired_records_are_hidden_from_direct_get(self):
        expired = MemoryEntry(
            id="expired-direct",
            owner_id="user-a",
            namespace="workspace-a",
            kind="working",
            content="Expired direct lookup",
            created_at="2020-01-01T00:00:00+00:00",
            expires_at="2020-01-02T00:00:00+00:00",
        )
        self.store.put(expired)

        self.assertIsNone(self.memory.get("expired-direct"))
        self.assertEqual(
            [item.id for item in self.memory.list(include_expired=True)],
            ["expired-direct"],
        )

    def test_metadata_is_deeply_immutable_and_detached_from_input(self):
        labels = ["one"]
        original = {"nested": {"labels": labels}}
        saved = self.memory.remember("Nested metadata", metadata=original)

        labels.append("mutated-after-save")
        original["nested"]["extra"] = "also mutated"

        self.assertEqual(saved.metadata["nested"]["labels"], ("one",))
        self.assertNotIn("extra", saved.metadata["nested"])
        with self.assertRaises(TypeError):
            saved.metadata["nested"]["extra"] = "blocked"
        with self.assertRaises(AttributeError):
            saved.metadata["nested"]["labels"].append("blocked")

        restored = self.memory.get(saved.id)
        self.assertEqual(restored.metadata["nested"]["labels"], ("one",))
        self.assertNotIn("extra", restored.metadata["nested"])

    def test_metadata_rejects_non_json_values_and_non_string_keys(self):
        with self.assertRaises(ValueError):
            MemoryEntry(
                id="bad-metadata",
                owner_id="user-a",
                namespace="workspace-a",
                kind="semantic",
                content="Invalid metadata",
                metadata={"nested": {1: "not a JSON object key"}},
            )
        with self.assertRaises(ValueError):
            MemoryEntry(
                id="bad-float",
                owner_id="user-a",
                namespace="workspace-a",
                kind="semantic",
                content="Invalid metadata",
                metadata={"score": float("nan")},
            )

if __name__ == "__main__":
    unittest.main()
