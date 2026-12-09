import json
import tempfile
import unittest
from pathlib import Path

from idiot.agent_workstation import AuditEvent, AuditIntegrityError, JsonlAuditLog


class WorkstationAuditTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "events.jsonl"
        self.log = JsonlAuditLog(self.path)

    def tearDown(self):
        self.temp.cleanup()

    def test_append_verify_and_list_preserve_hash_chain(self):
        first = AuditEvent("event-1", "task_created", "director", "task-1")
        first_result = self.log.append(first)
        second = AuditEvent("event-2", "task_assigned", "controller", "task-1",
                            {"worker": "core_developer"},
                            previous_hash=first_result["event_hash"])
        self.log.append(second)
        verified = self.log.verify()
        self.assertEqual(verified["records"], 2)
        self.assertEqual(len(verified["head_hash"]), 64)
        self.assertEqual(len(self.log.list_events()), 2)

    def test_append_rejects_wrong_predecessor(self):
        with self.assertRaises(AuditIntegrityError):
            self.log.append(AuditEvent("event-1", "task_created", "director", "task-1",
                                       previous_hash="f" * 64))

    def test_tampering_is_detected(self):
        self.log.append(AuditEvent("event-1", "task_created", "director", "task-1"))
        record = json.loads(self.path.read_text(encoding="utf-8"))
        record["event"]["actor"] = "attacker"
        self.path.write_text(json.dumps(record) + "\n", encoding="utf-8")
        with self.assertRaises(AuditIntegrityError):
            self.log.verify()

    def test_malformed_json_is_detected(self):
        self.path.write_text("{broken\n", encoding="utf-8")
        with self.assertRaises(AuditIntegrityError):
            self.log.verify()

    def test_invalid_limits_are_rejected(self):
        for limit in (0, -1, 10001, True):
            with self.subTest(limit=limit):
                with self.assertRaises(ValueError):
                    self.log.list_events(limit=limit)


if __name__ == "__main__":
    unittest.main()
