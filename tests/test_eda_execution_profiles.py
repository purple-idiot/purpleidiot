import unittest

from idiot.eda import (
    ExecutionProfileRecord,
    LocalExecutable,
    LocalExecutionProfile,
    LocalExecutionProfileRegistry,
)


def make_profile(profile_id="local-dev"):
    return LocalExecutionProfile(
        profile_id=profile_id,
        display_name="Local development runner",
        platform="linux-x86_64",
        working_directory="/var/lib/purple-idiot/work",
        executables=(
            LocalExecutable("kicad-cli", "/usr/bin/kicad-cli"),
            LocalExecutable("ngspice", "/opt/eda/bin/ngspice"),
        ),
    )


class LocalExecutionProfileTests(unittest.TestCase):
    def test_profile_is_immutable_and_serializable(self):
        profile = make_profile()
        self.assertEqual(profile.executable("ngspice").path, "/opt/eda/bin/ngspice")
        self.assertEqual(profile.to_dict()["profile_id"], "local-dev")
        with self.assertRaises(AttributeError):
            profile.profile_id = "changed"

    def test_executable_paths_must_be_absolute_and_without_traversal(self):
        with self.assertRaisesRegex(ValueError, "absolute"):
            LocalExecutable("tool", "bin/tool")
        with self.assertRaisesRegex(ValueError, "traversal"):
            LocalExecutable("tool", "/opt/../bin/tool")

    def test_profile_rejects_duplicate_or_untyped_executables(self):
        with self.assertRaisesRegex(ValueError, "unique"):
            LocalExecutionProfile(
                "bad", "Bad", "linux-x86_64", "/tmp/work",
                (LocalExecutable("tool", "/usr/bin/tool"),
                 LocalExecutable("tool", "/opt/tool")),
            )
        with self.assertRaises(TypeError):
            LocalExecutionProfile("bad", "Bad", "linux-x86_64", "/tmp/work", ("tool",))

    def test_profile_rejects_duplicate_registration(self):
        registry = LocalExecutionProfileRegistry()
        registry.register(make_profile())
        with self.assertRaisesRegex(ValueError, "already registered"):
            registry.register(make_profile())

    def test_lifecycle_requires_explicit_enable_and_disable(self):
        ticks = iter(("t1", "t2", "t3", "t4"))
        registry = LocalExecutionProfileRegistry(clock=lambda: next(ticks))
        configured = registry.register(make_profile())
        self.assertEqual(configured.state, "configured")
        self.assertEqual(configured.created_at, "t1")
        enabled = registry.enable("local-dev")
        self.assertEqual(enabled.state, "enabled")
        self.assertEqual(enabled.created_at, "t1")
        self.assertEqual(enabled.updated_at, "t2")
        disabled = registry.disable("local-dev")
        self.assertEqual(disabled.state, "disabled")
        self.assertEqual(disabled.updated_at, "t3")
        self.assertEqual(registry.enable("local-dev").state, "enabled")

    def test_enabled_profile_cannot_be_removed(self):
        registry = LocalExecutionProfileRegistry()
        registry.register(make_profile())
        registry.enable("local-dev")
        with self.assertRaisesRegex(ValueError, "must be disabled"):
            registry.remove("local-dev")
        registry.disable("local-dev")
        removed = registry.remove("local-dev")
        self.assertEqual(removed.profile.profile_id, "local-dev")
        self.assertEqual(len(registry), 0)

    def test_unknown_executable_and_profile_fail_closed(self):
        profile = make_profile()
        with self.assertRaises(KeyError):
            profile.executable("arbitrary-command")
        registry = LocalExecutionProfileRegistry()
        with self.assertRaises(KeyError):
            registry.get("missing")

    def test_windows_absolute_paths_are_accepted_as_host_configuration(self):
        executable = LocalExecutable("tool", r"C:\EDA\bin\tool.exe")
        self.assertEqual(executable.path, r"C:\EDA\bin\tool.exe")


if __name__ == "__main__":
    unittest.main()
