"""Q11.5 adapter management and integrated release-gate tests."""
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from idiot.quenting.studio_adapters import QuentingAdapterNotFoundError, QuentingAdapterStore
from idiot.studio.server import create_app


class QuentingAdapterStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = QuentingAdapterStore(Path(self.temp.name) / "adapters")

    def tearDown(self):
        self.temp.cleanup()

    def register(self, **extra):
        payload = {
            "adapter_id": "local.simulator",
            "display_name": "Local Simulator",
            "kind": "qpu",
            "version": "1.0",
            "state": "configured",
            "capabilities": ["status", "qasm3"],
            "permissions": ["read_status", "read_results"],
        }
        payload.update(extra)
        return self.store.register_adapter(payload)

    def test_registry_persists_metadata_and_requires_explicit_selection(self):
        adapter = self.register()
        self.assertEqual(adapter["state"], "configured")
        self.assertEqual(self.store.release_gate()["status"], "blocked")
        selected = self.store.select_adapter("local.simulator")
        self.assertEqual(selected["selected_adapter_id"], "local.simulator")
        self.assertEqual(self.store.release_gate()["status"], "ready_for_operator_review")
        reopened = QuentingAdapterStore(Path(self.temp.name) / "adapters")
        self.assertEqual(reopened.list_adapters()["selected_adapter_id"], "local.simulator")

    def test_only_configured_adapters_can_be_selected(self):
        self.register(state="offline")
        with self.assertRaises(ValueError):
            self.store.select_adapter("local.simulator")

    def test_permissions_are_allowlisted_and_unique(self):
        with self.assertRaises(ValueError):
            self.register(permissions=["submit_job", "root_access"])
        with self.assertRaises(ValueError):
            self.register(permissions=["read_status", "read_status"])

    def test_updates_and_clear_selection(self):
        self.register()
        self.store.select_adapter("local.simulator")
        updated = self.store.update_adapter("local.simulator", {"state": "disabled"})
        self.assertEqual(updated["state"], "disabled")
        self.assertEqual(self.store.release_gate()["status"], "blocked")
        self.assertIsNone(self.store.clear_selection()["selected_adapter_id"])

    def test_unknown_adapter(self):
        with self.assertRaises(QuentingAdapterNotFoundError):
            self.store.get_adapter("missing")


class QuentingAdapterApiTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.client = TestClient(create_app(Path(self.temp.name) / "studio"))

    def tearDown(self):
        self.client.close()
        self.temp.cleanup()

    def test_register_select_gate_and_ui_routes(self):
        created = self.client.post("/api/quenting/adapters", json={
            "adapter_id": "provider.one",
            "display_name": "Provider One",
            "kind": "instrument",
            "version": "2.0",
            "state": "configured",
            "capabilities": ["measure", "status"],
            "permissions": ["read_status", "read_results"],
            "credential_reference": "vault://provider-one",
        })
        self.assertEqual(created.status_code, 200, created.text)
        self.assertEqual(self.client.get("/api/quenting/release-gate").json()["status"], "blocked")
        selected = self.client.post("/api/quenting/adapters/provider.one/select")
        self.assertEqual(selected.status_code, 200, selected.text)
        gate = self.client.get("/api/quenting/release-gate").json()
        self.assertEqual(gate["status"], "ready_for_operator_review")
        self.assertEqual(self.client.get("/api/quenting/adapters").json()["selected_adapter_id"], "provider.one")
        self.assertEqual(self.client.get("/quenting/adapters").status_code, 200)

    def test_rejects_unknown_permission_and_secret_value_field(self):
        bad = self.client.post("/api/quenting/adapters", json={
            "adapter_id": "bad.adapter", "display_name": "Bad", "kind": "other",
            "permissions": ["admin"],
        })
        self.assertEqual(bad.status_code, 400)
        secret = self.client.post("/api/quenting/adapters", json={
            "adapter_id": "secret.adapter", "display_name": "Secret", "kind": "other",
            "api_key": "must-not-be-accepted",
        })
        self.assertEqual(secret.status_code, 400)


if __name__ == "__main__":
    unittest.main()
