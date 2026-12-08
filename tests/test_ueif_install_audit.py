import json
import os
import stat
import subprocess
import tempfile
import unittest

from idiot.eda.audit import JsonlInstallAuditStore, redact
from idiot.eda.install import create_install_plan
from idiot.eda.lifecycle import ProviderLifecycleService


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
            records = store.read_verified()
            self.assertEqual(len(records), 2)
            self.assertEqual(records[0]["event_digest"], first)
            self.assertEqual(records[1]["event_digest"], second)
            self.assertEqual(records[1]["status"], "installed_unverified")
            self.assertNotIn("do-not-store", json.dumps(records[1]))
            if os.name == "posix":
                self.assertEqual(stat.S_IMODE(os.stat(path).st_mode), 0o600)

    def test_lifecycle_persists_redacted_bounded_installer_output(self):
        with tempfile.TemporaryDirectory() as directory:
            store = JsonlInstallAuditStore(os.path.join(directory, "audit.jsonl"))
            def which(name):
                return {
                    "apt-cache": "/usr/bin/apt-cache",
                    "apt-get": "/usr/bin/apt-get",
                }.get(name)
            def run(command, **kwargs):
                return subprocess.CompletedProcess(
                    command, 0, stdout="Candidate: 8.0.5+dfsg-1\n", stderr=""
                )
            def planner(provider_id, version=None, which=None, run=None):
                return create_install_plan(
                    provider_id, version=version, which=which, run=run,
                    system_name="Linux", machine="x86_64", distro_id="ubuntu",
                )
            def installer(plan, **kwargs):
                return {
                    "status": "partial_install",
                    "reason": "partial_state",
                    "stdout_excerpt": "Bearer secret-token-value",
                    "stderr_excerpt": "token=private-value",
                }
            service = ProviderLifecycleService(
                authorize_install=lambda plan: True,
                is_admin=lambda: True,
                which=which,
                run=run,
                planner=planner,
                installer=installer,
                audit_store=store,
                audit_actor=lambda: "test-operator",
            )
            plan = service.plan_install("kicad")
            result = service.request_install(plan["plan_id"])
            self.assertEqual(result["status"], "partial_install")
            self.assertNotIn("stdout_excerpt", result)
            with open(store.path, "r", encoding="utf-8") as handle:
                audit_text = handle.read()
            self.assertNotIn("secret-token-value", audit_text)
            self.assertNotIn("private-value", audit_text)
            self.assertIn("[REDACTED]", audit_text)

    def test_detects_modified_audit_records(self):
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "audit.jsonl")
            store = JsonlInstallAuditStore(path)
            store.append({"event_type": "install_outcome", "status": "installed_unverified"})
            with open(path, "r", encoding="utf-8") as handle:
                content = handle.read()
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(content.replace("installed_unverified", "available"))
            with self.assertRaisesRegex(ValueError, "digest mismatch"):
                store.read_verified()

    def test_rejects_oversized_records(self):
        with tempfile.TemporaryDirectory() as directory:
            store = JsonlInstallAuditStore(os.path.join(directory, "audit.jsonl"))
            with self.assertRaises(ValueError):
                store.append({"field{}".format(index): "x" * 4096 for index in range(5)})


if __name__ == "__main__":
    unittest.main()
