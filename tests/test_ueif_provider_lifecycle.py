import io
import subprocess
import unittest

from idiot.eda.lifecycle import ProviderLifecycleService
from idiot.eda.install import create_install_plan
from idiot.eda.cli import main


class RecordingAuditStore:
    def __init__(self):
        self.events = []

    def append(self, event):
        self.events.append(dict(event))

    def read_verified(self):
        return list(self.events)


class ProviderLifecycleServiceTests(unittest.TestCase):
    def setUp(self):
        self.commands = []

    def which(self, name):
        return {
            "kicad-cli": "/opt/eda/kicad-cli",
            "apt-cache": "/usr/bin/apt-cache",
            "apt-get": "/usr/bin/apt-get",
        }.get(name)

    def planner(self, provider_id, version=None, which=None, run=None):
        return create_install_plan(
            provider_id, version=version, which=which, run=run,
            system_name="Linux", machine="x86_64", distro_id="ubuntu",
        )

    def fake_run(self, command, **kwargs):
        self.commands.append(command)
        if command[0] == "/usr/bin/apt-cache":
            return subprocess.CompletedProcess(
                command, 0, stdout="Candidate: 8.0.5+dfsg-1\n", stderr=""
            )
        return subprocess.CompletedProcess(command, 0, stdout="KiCad 9.0", stderr="")

    def test_list_and_inspect_are_read_only(self):
        service = ProviderLifecycleService(which=self.which, run=self.fake_run, planner=self.planner)
        result = service.inspect_provider("kicad")
        self.assertEqual(result["status"], "available")
        self.assertEqual(result["version"], "KiCad 9.0")
        self.assertEqual(self.commands, [["/opt/eda/kicad-cli", "version"]])
        listed = service.list_providers()
        self.assertEqual(len(listed["providers"]), 4)
        self.assertEqual(len(self.commands), 2)

    def test_plan_does_not_install_and_request_requires_host_authority(self):
        service = ProviderLifecycleService(which=self.which, run=self.fake_run, planner=self.planner, audit_store=RecordingAuditStore())
        plan = service.plan_install("klayout")
        self.assertEqual(plan["status"], "ready")
        self.assertEqual(self.commands[-1][:2], ["/usr/bin/apt-cache", "policy"])
        self.assertEqual(len(self.commands), 1)
        result = service.request_install(plan["plan_id"])
        self.assertEqual(result["reason"], "trusted_host_authorizer_required")
        self.assertEqual(len(self.commands), 1)

    def test_request_install_consumes_plan_and_uses_host_callbacks(self):
        installs = []
        def installer(plan, **kwargs):
            installs.append((plan, kwargs))
            return {"status": "installed_unverified"}
        service = ProviderLifecycleService(
            authorize_install=lambda plan: True,
            is_admin=lambda: True,
            which=self.which,
            run=self.fake_run,
            installer=installer,
            planner=self.planner,
            audit_store=RecordingAuditStore(),
            audit_actor=lambda: "unit-test-operator",
        )
        plan = service.plan_install("klayout")
        result = service.request_install(plan["plan_id"])
        self.assertEqual(result["status"], "installed_unverified")
        self.assertEqual(result["audit_status"], "recorded")
        self.assertEqual(len(installs), 1)
        self.assertIs(installs[0][1]["authorize"], service._authorize_install)
        self.assertEqual(
            service.request_install(plan["plan_id"])["reason"],
            "installation_plan_not_found",
        )

    def test_install_outcome_logs_are_not_returned_to_api_caller(self):
        audit = RecordingAuditStore()
        def installer(plan, **kwargs):
            return {
                "status": "partial_install",
                "reason": "partial_state",
                "stdout_excerpt": "token=secret-output",
                "stderr_excerpt": "package step failed",
            }
        service = ProviderLifecycleService(
            authorize_install=lambda plan: True,
            is_admin=lambda: True,
            which=self.which,
            run=self.fake_run,
            installer=installer,
            planner=self.planner,
            audit_store=audit,
            audit_actor=lambda: "operator-2",
        )
        plan = service.plan_install("klayout")
        result = service.request_install(plan["plan_id"])
        self.assertEqual(result["status"], "partial_install")
        self.assertNotIn("stdout_excerpt", result)
        self.assertNotIn("stderr_excerpt", result)
        self.assertEqual(audit.events[0]["event_type"], "install_requested")
        self.assertEqual(audit.events[1]["event_type"], "install_outcome")
        self.assertEqual(audit.events[1]["actor"], "operator-2")
        self.assertEqual(audit.events[1]["stdout_excerpt"], "token=secret-output")

    def test_audit_write_failure_prevents_installer_execution(self):
        class BrokenAuditStore:
            def append(self, event):
                raise OSError("disk unavailable")
        calls = []
        def installer(plan, **kwargs):
            calls.append(plan.plan_id)
            return {"status": "installed_unverified"}
        service = ProviderLifecycleService(
            authorize_install=lambda plan: True,
            is_admin=lambda: True,
            which=self.which,
            run=self.fake_run,
            installer=installer,
            planner=self.planner,
            audit_store=BrokenAuditStore(),
        )
        plan = service.plan_install("klayout")
        result = service.request_install(plan["plan_id"])
        self.assertEqual(result["reason"], "install_audit_write_failed")
        self.assertEqual(calls, [])

    def test_install_is_blocked_when_durable_audit_store_is_missing(self):
        calls = []
        def installer(plan, **kwargs):
            calls.append(plan.plan_id)
            return {"status": "installed_unverified"}
        service = ProviderLifecycleService(
            authorize_install=lambda plan: True,
            is_admin=lambda: True,
            which=self.which,
            run=self.fake_run,
            installer=installer,
            planner=self.planner,
        )
        plan = service.plan_install("klayout")
        result = service.request_install(plan["plan_id"])
        self.assertEqual(result["reason"], "trusted_install_audit_store_required")
        self.assertEqual(calls, [])

    def test_unknown_provider_is_rejected(self):
        service = ProviderLifecycleService(which=self.which, run=self.fake_run)
        with self.assertRaises(ValueError):
            service.inspect_provider("unknown")
        with self.assertRaises(ValueError):
            service.plan_install("unknown")

    def test_explicit_provider_verification_is_audited(self):
        audit = RecordingAuditStore()
        service = ProviderLifecycleService(
            which=self.which,
            run=self.fake_run,
            planner=self.planner,
            audit_store=audit,
            audit_actor=lambda: "doctor-operator",
        )
        result = service.verify_provider("kicad")
        self.assertEqual(result["status"], "available")
        self.assertEqual(result["audit_status"], "recorded")
        self.assertEqual(audit.events[0]["event_type"], "provider_verification")
        self.assertEqual(audit.events[0]["actor"], "doctor-operator")
        self.assertEqual(audit.events[0]["probe_status"], "passed")

    def test_install_audit_can_be_read_through_sdk(self):
        audit = RecordingAuditStore()
        service = ProviderLifecycleService(
            which=self.which,
            run=self.fake_run,
            planner=self.planner,
            audit_store=audit,
        )
        plan = service.plan_install("klayout")
        service.request_install(plan["plan_id"])
        result = service.read_install_audit()
        self.assertEqual(result["status"], "verified")
        self.assertEqual(len(result["events"]), 2)

    def test_cli_list_and_plan_never_install(self):
        service = ProviderLifecycleService(which=self.which, run=self.fake_run, audit_store=RecordingAuditStore())
        output = io.StringIO()
        self.assertEqual(main(["providers", "list"], service=service, output=output), 0)
        self.assertIn('"providers"', output.getvalue())
        output = io.StringIO()
        self.assertEqual(main(["plan-install", "kicad"], service=service, output=output), 0)
        self.assertIn('"command_preview"', output.getvalue())
        output = io.StringIO()
        self.assertEqual(main(["audit"], service=service, output=output), 0)
        self.assertIn('"status": "verified"', output.getvalue())
        self.assertTrue(all(command[0] != "/usr/bin/apt-get" for command in self.commands))


if __name__ == "__main__":
    unittest.main()
