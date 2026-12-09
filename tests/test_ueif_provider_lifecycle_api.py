import tempfile
import unittest
from pathlib import Path
import subprocess

try:
    from fastapi.testclient import TestClient
    from idiot.studio.server import create_app
except ImportError:  # pragma: no cover
    TestClient = None
    create_app = None

from idiot.eda.lifecycle import ProviderLifecycleService
from idiot.eda.install import create_install_plan


class RecordingAuditStore:
    def __init__(self):
        self.events = []

    def append(self, event):
        self.events.append(dict(event))

    def read_verified(self):
        return list(self.events)


@unittest.skipIf(TestClient is None, "Studio test dependencies are not installed")
class ProviderLifecycleApiTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.temporary_directory.cleanup()

    @staticmethod
    def which(name):
        return {
            "apt-cache": "/usr/bin/apt-cache",
            "apt-get": "/usr/bin/apt-get",
        }.get(name)

    @staticmethod
    def planner(provider_id, version=None, which=None, run=None):
        return create_install_plan(
            provider_id, version=version, which=which, run=run,
            system_name="Linux", machine="x86_64", distro_id="ubuntu",
        )

    @staticmethod
    def fake_run(command, **kwargs):
        return subprocess.CompletedProcess(
            command, 0, stdout="Candidate: 8.0.5+dfsg-1\n", stderr=""
        )

    def test_api_exposes_read_only_provider_inspection_and_denies_install_by_default(self):
        service = ProviderLifecycleService(which=self.which, run=self.fake_run, planner=self.planner)
        client = TestClient(create_app(
            Path(self.temporary_directory.name) / "workspace",
            eda_provider_lifecycle=service,
        ))
        try:
            providers = client.get("/api/eda/providers")
            self.assertEqual(providers.status_code, 200)
            self.assertEqual(len(providers.json()["providers"]), 4)
            audit = client.get("/api/eda/install-audit")
            self.assertEqual(audit.status_code, 200)
            self.assertEqual(audit.json()["status"], "not_configured")
            plan = client.post(
                "/api/eda/providers/kicad/install-plan", json={}
            )
            self.assertEqual(plan.status_code, 200)
            self.assertEqual(plan.json()["status"], "ready")
            denied = client.post(
                "/api/eda/providers/install/{}".format(plan.json()["plan_id"])
            )
            self.assertEqual(denied.status_code, 403)
            self.assertEqual(denied.json()["reason"], "trusted_host_authorizer_required")
        finally:
            client.close()

    def test_api_install_uses_only_injected_host_authorization(self):
        calls = []
        def installer(plan, **kwargs):
            calls.append(plan.plan_id)
            return {"status": "installed_unverified", "provider_id": plan.provider_id}
        service = ProviderLifecycleService(
            authorize_install=lambda plan: True,
            is_admin=lambda: True,
            which=self.which,
            run=self.fake_run,
            installer=installer,
            planner=self.planner,
            audit_store=RecordingAuditStore(),
            audit_actor=lambda: "api-test-operator",
        )
        client = TestClient(create_app(
            Path(self.temporary_directory.name) / "workspace",
            eda_provider_lifecycle=service,
        ))
        try:
            plan = client.post(
                "/api/eda/providers/kicad/install-plan", json={}
            ).json()
            result = client.post(
                "/api/eda/providers/install/{}".format(plan["plan_id"])
            )
            self.assertEqual(result.status_code, 200, result.text)
            self.assertEqual(result.json()["status"], "installed_unverified")
            self.assertEqual(calls, [plan["plan_id"]])
        finally:
            client.close()


if __name__ == "__main__":
    unittest.main()
