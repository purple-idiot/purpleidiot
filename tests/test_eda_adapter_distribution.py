import hashlib
import os
import tempfile
import unittest
import zipfile

from idiot.eda.adapter_distribution import (
    AdapterDistributionManifest, AdapterDistributionService,
    pip_install_adapter_wheel,
)


class Audit:
    def __init__(self):
        self.events = []
    def append(self, event):
        self.events.append(dict(event))


def wheel(root):
    filename = "sample_adapter-1.2.0-py3-none-any.whl"
    path = os.path.join(root, filename)
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr(
            "sample_adapter-1.2.0.dist-info/METADATA",
            "Metadata-Version: 2.1\nName: sample-adapter\nVersion: 1.2.0\n\n",
        )
        archive.writestr("sample_adapter/__init__.py", "# fixture\n")
    with open(path, "rb") as handle:
        digest = hashlib.sha256(handle.read()).hexdigest()
    manifest = AdapterDistributionManifest(
        "sample.adapter", "sample-adapter", "1.2.0",
        filename, digest, "1.0.0", "1.0.0",
    )
    return path, manifest


class AdapterDistributionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path, self.manifest = wheel(self.temp.name)
        self.audit = Audit()

    def tearDown(self):
        self.temp.cleanup()

    def service(self, **kwargs):
        return AdapterDistributionService(
            self.temp.name, [self.manifest], audit_store=self.audit, **kwargs
        )

    def test_manifest_rejects_invalid_digest_and_incompatible_api(self):
        with self.assertRaises(ValueError):
            AdapterDistributionManifest(
                "sample.adapter", "sample-adapter", "1.2.0",
                self.manifest.wheel_filename, "bad", "1.0.0", "1.0.0",
            )
        with self.assertRaises(ValueError):
            AdapterDistributionManifest(
                "sample.adapter", "sample-adapter", "1.2.0",
                self.manifest.wheel_filename, self.manifest.sha256, "2.0.0", "2.1.0",
            )

    def test_plan_is_hash_pinned_offline_and_does_not_load_adapter(self):
        plan = self.service().plan_install("sample.adapter")
        self.assertEqual(plan["sha256"], self.manifest.sha256)
        self.assertFalse(plan["network_access"])
        self.assertFalse(plan["dependency_resolution"])
        self.assertEqual(plan["action"], "install_or_update")

    def test_digest_mismatch_blocks_plan(self):
        with open(self.path, "ab") as handle:
            handle.write(b"tamper")
        with self.assertRaisesRegex(ValueError, "digest"):
            self.service().plan_install("sample.adapter")

    def test_metadata_mismatch_blocks_plan_even_with_matching_digest(self):
        with zipfile.ZipFile(self.path, "w") as archive:
            archive.writestr(
                "other-1.2.0.dist-info/METADATA",
                "Metadata-Version: 2.1\nName: other\nVersion: 1.2.0\n\n",
            )
        with open(self.path, "rb") as handle:
            digest = hashlib.sha256(handle.read()).hexdigest()
        wrong = AdapterDistributionManifest(
            "sample.adapter", "sample-adapter", "1.2.0",
            self.manifest.wheel_filename, digest, "1.0.0", "1.0.0",
        )
        service = AdapterDistributionService(self.temp.name, [wrong])
        with self.assertRaisesRegex(ValueError, "name"):
            service.plan_install("sample.adapter")

    def test_symlink_wheel_is_rejected(self):
        os.unlink(self.path)
        os.symlink(os.path.join(self.temp.name, "missing.whl"), self.path)
        with self.assertRaisesRegex(ValueError, "unavailable"):
            self.service().plan_install("sample.adapter")

    def test_wheel_interpreter_startup_hooks_are_rejected(self):
        with zipfile.ZipFile(self.path, "w") as archive:
            archive.writestr(
                "sample_adapter-1.2.0.dist-info/METADATA",
                "Metadata-Version: 2.1\\nName: sample-adapter\\nVersion: 1.2.0\\n\\n",
            )
            archive.writestr("sample_adapter.pth", "import os\\n")
        with open(self.path, "rb") as handle:
            digest = hashlib.sha256(handle.read()).hexdigest()
        manifest = AdapterDistributionManifest(
            "sample.adapter", "sample-adapter", "1.2.0",
            self.manifest.wheel_filename, digest, "1.0.0", "1.0.0",
        )
        service = AdapterDistributionService(self.temp.name, [manifest])
        with self.assertRaisesRegex(ValueError, "startup hook"):
            service.plan_install("sample.adapter")

    def test_install_requires_host_authority_and_consumes_plan(self):
        service = self.service()
        plan = service.plan_install("sample.adapter")
        result = service.install(plan["plan_id"])
        self.assertEqual(result["reason"], "trusted_host_authorizer_required")
        self.assertEqual(service.install(plan["plan_id"])["reason"], "distribution_plan_not_found")

    def test_admin_denial_prevents_installer(self):
        calls = []
        service = self.service(
            is_admin=lambda: False,
            authorize_install=lambda plan: True,
            installer=lambda plan, path: calls.append(path) or {"status": "installed_unverified"},
        )
        plan = service.plan_install("sample.adapter")
        self.assertEqual(service.install(plan["plan_id"])["reason"], "administrator_privileges_required")
        self.assertEqual(calls, [])

    def test_explicit_install_is_audited_and_does_not_import(self):
        calls = []
        service = self.service(
            is_admin=lambda: True,
            authorize_install=lambda plan: True,
            installer=lambda plan, path: calls.append((plan, path)) or {
                "status": "installed_unverified", "reason": "wheel_installed_import_not_attempted",
                "private_output": "must not leak",
            },
            audit_actor=lambda: "test-admin",
        )
        plan = service.plan_install("sample.adapter")
        result = service.install(plan["plan_id"])
        self.assertEqual(result["status"], "installed_unverified")
        self.assertEqual(result["audit_status"], "recorded")
        self.assertEqual(len(calls), 1)
        self.assertEqual(self.audit.events[0]["event_type"], "adapter_distribution_requested")
        self.assertEqual(self.audit.events[1]["event_type"], "adapter_distribution_outcome")
        self.assertEqual(self.audit.events[0]["actor"], "test-admin")
        self.assertNotIn("private_output", result)

    def test_audit_failure_prevents_installer(self):
        class BrokenAudit:
            def append(self, event):
                raise OSError("offline")
        calls = []
        service = AdapterDistributionService(
            self.temp.name, [self.manifest], is_admin=lambda: True,
            authorize_install=lambda plan: True,
            installer=lambda plan, path: calls.append(path) or {"status": "installed_unverified"},
            audit_store=BrokenAudit(),
        )
        plan = service.plan_install("sample.adapter")
        self.assertEqual(service.install(plan["plan_id"])["reason"], "distribution_audit_write_failed")
        self.assertEqual(calls, [])

    def test_default_installer_uses_fixed_offline_command(self):
        from idiot.eda.adapter_distribution import AdapterDistributionPlan
        plan = AdapterDistributionPlan(
            "sample.adapter", "sample-adapter", "1.2.0",
            self.manifest.wheel_filename, self.manifest.sha256, "1.0.0", "a" * 64,
        )
        calls = []
        class Completed:
            returncode = 0
        result = pip_install_adapter_wheel(
            plan, "/trusted/sample.whl",
            run=lambda command, **kwargs: calls.append((command, kwargs)) or Completed(),
            python_executable="/usr/bin/python",
        )
        command, kwargs = calls[0]
        self.assertEqual(result["status"], "installed_unverified")
        self.assertIn("--no-index", command)
        self.assertIn("--no-deps", command)
        self.assertIn("--upgrade", command)
        self.assertNotIn("shell", kwargs)


if __name__ == "__main__":
    unittest.main()
