import unittest

from idiot.quenting.host_preflight import run_host_preflight


class QuentingHostPreflightTests(unittest.TestCase):
    def test_report_is_machine_readable_and_does_not_claim_cloud_auth(self):
        report = run_host_preflight()
        self.assertEqual(report["schema_version"], "1.0")
        self.assertIn("python", report)
        self.assertIn("packages", report)
        self.assertIn("executables", report)
        self.assertIn("readiness", report)
        self.assertIn("no_credentials_or_cloud_access_checked", report["scope"])

    def test_reports_base_and_qpdk_python_compatibility_separately(self):
        report = run_host_preflight()
        self.assertIsInstance(report["python"]["base_package_compatible"], bool)
        self.assertIsInstance(report["python"]["qpdk_extra_compatible"], bool)


if __name__ == "__main__":
    unittest.main()
