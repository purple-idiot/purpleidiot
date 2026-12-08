import subprocess
import unittest

from idiot.eda.preflight import build_provider_preflight_report


class ProviderPreflightTests(unittest.TestCase):
    def test_reports_four_fixed_provider_version_probes_without_design_execution(self):
        calls = []

        def which(executable):
            return None if executable == "klayout" else "/opt/eda/" + executable

        def run(command, **kwargs):
            calls.append((command, kwargs))
            return subprocess.CompletedProcess(command, 0, stdout="EDA Tool 1.2.3", stderr="")

        report = build_provider_preflight_report(which=which, run=run)
        self.assertEqual(report["mode"], "version_preflight_only")
        self.assertEqual(report["overall_status"], "preflight_only")
        self.assertEqual(report["qualification"], "not_qualified")
        self.assertFalse(report["design_operations_attempted"])
        self.assertEqual(
            [item["provider"] for item in report["providers"]],
            ["kicad", "klayout", "ngspice", "openroad"],
        )
        self.assertEqual(
            [item["status"] for item in report["providers"]],
            ["available", "blocked", "available", "available"],
        )
        self.assertEqual(report["providers"][1]["blocker"], "executable_not_found_on_path")
        self.assertEqual(len(calls), 3)
        for command, kwargs in calls:
            self.assertIsInstance(command, list)
            self.assertNotIn("shell", kwargs)
            self.assertEqual(kwargs["timeout"], 10)
        self.assertTrue(all(item["live_smoke"] == "not_attempted" for item in report["providers"]))

    def test_version_probe_timeout_is_blocked_not_a_pass(self):
        def run(command, **kwargs):
            raise subprocess.TimeoutExpired(command, kwargs["timeout"])

        report = build_provider_preflight_report(
            which=lambda executable: "/opt/eda/" + executable,
            run=run,
        )
        self.assertTrue(all(item["status"] == "blocked" for item in report["providers"]))
        self.assertTrue(all(
            item["blocker"] == "version_probe_timed_out"
            for item in report["providers"]
        ))
        self.assertTrue(all(item["live_smoke"] == "not_attempted" for item in report["providers"]))

    def test_nonzero_or_empty_version_probe_is_blocked(self):
        def run(command, **kwargs):
            return subprocess.CompletedProcess(command, 1, stdout="", stderr="")

        report = build_provider_preflight_report(
            which=lambda executable: "/opt/eda/" + executable,
            run=run,
        )
        self.assertTrue(all(item["status"] == "blocked" for item in report["providers"]))
        self.assertTrue(all(
            item["blocker"] == "version_probe_returned_no_version"
            for item in report["providers"]
        ))


if __name__ == "__main__":
    unittest.main()
