import subprocess
import unittest
from dataclasses import replace

from idiot.eda.install import create_install_plan, execute_install_plan


class ProviderInstallPlanTests(unittest.TestCase):
    def setUp(self):
        self.calls = []

    def which(self, name):
        return {
            "apt-cache": "/usr/bin/apt-cache",
            "apt-get": "/usr/bin/apt-get",
        }.get(name)

    def fake_run(self, command, **kwargs):
        self.calls.append((command, kwargs))
        return subprocess.CompletedProcess(
            command, 0, stdout="kicad:\n  Candidate: 8.0.5+dfsg-1\n", stderr=""
        )

    def test_plan_is_pinned_and_read_only(self):
        plan = create_install_plan(
            "kicad", which=self.which, run=self.fake_run,
            system_name="Linux", machine="x86_64", distro_id="ubuntu",
        )
        self.assertEqual(plan.status, "ready")
        self.assertEqual(plan.package_version, "8.0.5+dfsg-1")
        self.assertEqual(plan.command_preview[-1], "kicad=8.0.5+dfsg-1")
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.calls[0][0][:2], ["/usr/bin/apt-cache", "policy"])
        self.assertNotIn("shell", self.calls[0][1])

    def test_existing_provider_is_reused_without_package_lookup(self):
        plan = create_install_plan(
            "kicad", which=lambda name: "/usr/bin/kicad-cli" if name == "kicad-cli" else self.which(name),
            run=self.fake_run, system_name="Linux", machine="x86_64", distro_id="debian",
        )
        self.assertEqual(plan.status, "already_present")
        self.assertEqual(self.calls, [])

    def test_unsupported_platform_and_distribution_fail_closed(self):
        windows = create_install_plan(
            "kicad", which=self.which, run=self.fake_run,
            system_name="Windows", machine="AMD64", distro_id="ubuntu",
        )
        other_linux = create_install_plan(
            "kicad", which=self.which, run=self.fake_run,
            system_name="Linux", machine="x86_64", distro_id="arch",
        )
        self.assertEqual(windows.reason, "unsupported_host_platform")
        self.assertEqual(other_linux.reason, "unsupported_linux_distribution")

    def test_missing_candidate_blocks(self):
        def no_candidate(command, **kwargs):
            return subprocess.CompletedProcess(command, 0, stdout="Candidate: (none)\n", stderr="")
        plan = create_install_plan(
            "openroad", which=self.which, run=no_candidate,
            system_name="Linux", machine="aarch64", distro_id="ubuntu",
        )
        self.assertEqual(plan.status, "blocked")
        self.assertEqual(plan.reason, "package_candidate_unavailable")

    def test_explicit_version_must_match_candidate(self):
        plan = create_install_plan(
            "kicad", version="7.0", which=self.which, run=self.fake_run,
            system_name="Linux", machine="x86_64", distro_id="ubuntu",
        )
        self.assertEqual(plan.status, "blocked")
        self.assertEqual(plan.reason, "requested_version_not_current_apt_candidate")

    def test_install_requires_trusted_authorization_and_admin(self):
        plan = create_install_plan(
            "kicad", which=self.which, run=self.fake_run,
            system_name="Linux", machine="x86_64", distro_id="ubuntu",
        )
        result = execute_install_plan(plan, authorize=None, run=self.fake_run, is_admin=lambda: True)
        self.assertEqual(result["reason"], "trusted_host_authorizer_required")
        self.assertEqual(len(self.calls), 1)

    def test_denied_authorization_never_runs_installer(self):
        plan = create_install_plan(
            "kicad", which=self.which, run=self.fake_run,
            system_name="Linux", machine="x86_64", distro_id="ubuntu",
        )
        before = len(self.calls)
        result = execute_install_plan(plan, authorize=lambda value: False, run=self.fake_run, is_admin=lambda: True)
        self.assertEqual(result["reason"], "installation_not_authorized")
        self.assertEqual(len(self.calls), before)

    def test_unknown_distribution_is_not_assumed_to_be_apt_compatible(self):
        plan = create_install_plan(
            "kicad", which=self.which, run=self.fake_run,
            system_name="Linux", machine="x86_64", distro_id="",
        )
        self.assertEqual(plan.status, "blocked")
        self.assertEqual(plan.reason, "unsupported_linux_distribution")

    def test_forged_plan_cannot_replace_the_fixed_installer_command(self):
        plan = create_install_plan(
            "kicad", which=self.which, run=self.fake_run,
            system_name="Linux", machine="x86_64", distro_id="ubuntu",
        )
        forged = replace(
            plan,
            command_preview=("/bin/sh", "-c", "touch /tmp/ueif-pwned"),
        )
        result = execute_install_plan(
            forged, authorize=lambda value: True, run=self.fake_run,
            is_admin=lambda: True, which=self.which,
        )
        self.assertEqual(result["reason"], "installation_plan_invalid")
        self.assertEqual(len(self.calls), 1)

    def test_nonzero_package_manager_result_reports_possible_partial_install(self):
        plan = create_install_plan(
            "kicad", which=self.which, run=self.fake_run,
            system_name="Linux", machine="x86_64", distro_id="ubuntu",
        )
        def failed_install(command, **kwargs):
            return subprocess.CompletedProcess(
                command, 100, stdout="partial output", stderr="token=private-value"
            )
        result = execute_install_plan(
            plan, authorize=lambda value: True, run=failed_install,
            is_admin=lambda: True, which=self.which, include_output=True,
        )
        self.assertEqual(result["status"], "partial_install")
        self.assertTrue(result["partial_changes_possible"])
        self.assertEqual(result["return_code"], 100)
        self.assertEqual(result["recovery_action"], "inspect_package_manager_state_then_run_provider_verification")
        self.assertEqual(result["stderr_excerpt"], "token=private-value")

    def test_timeout_reports_partial_state_unknown(self):
        plan = create_install_plan(
            "kicad", which=self.which, run=self.fake_run,
            system_name="Linux", machine="x86_64", distro_id="ubuntu",
        )
        def timed_out(command, **kwargs):
            raise subprocess.TimeoutExpired(command, 1800, output="started")
        result = execute_install_plan(
            plan, authorize=lambda value: True, run=timed_out,
            is_admin=lambda: True, which=self.which, include_output=True,
        )
        self.assertEqual(result["status"], "partial_install")
        self.assertEqual(result["reason"], "installation_timed_out_partial_state_unknown")
        self.assertTrue(result["partial_changes_possible"])
        self.assertEqual(result["recovery_action"], "inspect_package_manager_state_then_run_provider_verification")

    def test_keyboard_interrupt_is_reported_as_cancelled(self):
        plan = create_install_plan(
            "kicad", which=self.which, run=self.fake_run,
            system_name="Linux", machine="x86_64", distro_id="ubuntu",
        )
        def interrupted(command, **kwargs):
            raise KeyboardInterrupt()
        result = execute_install_plan(
            plan, authorize=lambda value: True, run=interrupted,
            is_admin=lambda: True, which=self.which,
        )
        self.assertEqual(result["status"], "cancelled")
        self.assertTrue(result["partial_changes_possible"])
        self.assertEqual(result["recovery_action"], "inspect_package_manager_state_then_run_provider_verification")

    def test_successful_install_is_not_reported_as_qualified(self):
        plan = create_install_plan(
            "kicad", which=self.which, run=self.fake_run,
            system_name="Linux", machine="x86_64", distro_id="ubuntu",
        )
        calls = []
        def install(command, **kwargs):
            calls.append((command, kwargs))
            return subprocess.CompletedProcess(command, 0, stdout="", stderr="")
        result = execute_install_plan(plan, authorize=lambda value: True, run=install, is_admin=lambda: True, which=self.which)
        self.assertEqual(result["status"], "installed_unverified")
        self.assertEqual(calls[0][0][-1], "kicad=8.0.5+dfsg-1")
        self.assertEqual(calls[0][1]["timeout"], 1800)
        self.assertNotIn("shell", calls[0][1])


if __name__ == "__main__":
    unittest.main()
