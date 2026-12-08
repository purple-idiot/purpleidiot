import json
import os
import stat
import tempfile
import unittest

from idiot.eda.audit import JsonlInstallAuditStore, redact


class InstallAuditStoreTests(unittest.TestCase):
    def test_redacts_sensitive_fields_and_inline_secrets(self):
        value = redact({
            "actor": "operator",
            "api_key": "must-not-appear",
            "stdout_excerpt": "Bearer abc.def token=inline-secret",
        })
        self.assertEqual(value["api_key"], "[REDACTED]")
        self.assertNotIn("must-not-appear", json.dumps(value))
        self.assertNotIn("abc.def", json.dumps(value))
        self.assertNotIn("inline-secret", json.dumps(value))

    def test_appends_digest_bound_records_with_owner_only_permissions(self):
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "audit", "install.jsonl")
            store = JsonlInstallAuditStore(path)
            first = store.append({
                "event_type": "install_requested",
                "provider_id": "kicad",
                "actor": "operator-1",
            })
            second = store.append({
                "event_type": "install_outcome",
                "provider_id": "kicad",
                "status": "installed_unverified",
                "stdout_excerpt": "token=do-not-store",
            })
            with open(path, "r", encoding="utf-8") as handle:
                records = [json.loads(line) for line in handle]
            self.assertEqual(len(records), 2)
            self.assertEqual(records[0]["event_digest"], first)
            self.assertEqual(records[1]["event_digest"], second)
            self.assertEqual(records[1]["status"], "installed_unverified")
            self.assertNotIn("do-not-store", json.dumps(records[1]))
            if os.name == "posix":
                self.assertEqual(stat.S_IMODE(os.stat(path).st_mode), 0o600)

    def test_rejects_oversized_records(self):
        with tempfile.TemporaryDirectory() as directory:
            store = JsonlInstallAuditStore(os.path.join(directory, "audit.jsonl"))
            with self.assertRaises(ValueError):
                store.append({"output": "x" * 20000})


if __name__ == "__main__":
    unittest.main()
