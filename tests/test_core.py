import unittest
from unittest.mock import patch

import idiot
from idiot.core import Event, EventBus, ModuleMetadata, ModuleRegistry, ProviderRegistry, Runtime, RuntimeConfig
from idiot.exceptions import (
    CircularModuleDependencyError,
    DuplicateModuleError,
    DuplicateProviderError,
    MissingModuleDependencyError,
    RuntimeStateError,
    RuntimeShutdownError,
    RuntimeStartError,
)


class RecordingModule:
    def __init__(self, name, events, dependencies=()):
        self.metadata = ModuleMetadata(name=name, dependencies=dependencies)
        self.events = events

    def initialize(self, runtime):
        self.events.append("start:" + self.metadata.name)

    def shutdown(self):
        self.events.append("stop:" + self.metadata.name)


class FailingModule(RecordingModule):
    def initialize(self, runtime):
        self.events.append("start:" + self.metadata.name)
        raise RuntimeError("initialization failed")


class ShutdownFailingModule(RecordingModule):
    def shutdown(self):
        self.events.append("stop:" + self.metadata.name)
        raise RuntimeError("shutdown failed")


class EntryPoint:
    def load(self):
        return lambda: RecordingModule("discovered", [])


class CoreTests(unittest.TestCase):
    def test_create_registers_builtin_modules(self):
        runtime = idiot.create()
        self.assertEqual(runtime.modules.names(), ("ai", "creative", "frs"))

    def test_entry_point_module_discovery(self):
        registry = ModuleRegistry()
        with patch(
            "idiot.core.registry.package_metadata.entry_points",
            return_value={"purple_idiot.modules": [EntryPoint()]},
        ):
            discovered = registry.discover()
        self.assertEqual(len(discovered), 1)
        self.assertEqual(registry.names(), ("discovered",))

    def test_runtime_configuration_is_deeply_read_only_for_builtin_containers(self):
        config = RuntimeConfig(settings={"feature": {"flags": ["a", "b"]}})
        with self.assertRaises(TypeError):
            config.settings["new"] = True
        with self.assertRaises(TypeError):
            config.settings["feature"]["new"] = True
        self.assertEqual(config.settings["feature"]["flags"], ("a", "b"))

    def test_runtime_lifecycle_uses_reverse_shutdown_order(self):
        events = []
        runtime = Runtime()
        runtime.register_module(RecordingModule("first", events))
        runtime.register_module(RecordingModule("second", events, ("first",)))
        runtime.start()
        runtime.stop()
        self.assertEqual(
            events,
            ["start:first", "start:second", "stop:second", "stop:first"],
        )

    def test_startup_failure_rolls_back_initialized_modules_in_reverse_order(self):
        events = []
        runtime = Runtime()
        runtime.register_module(RecordingModule("first", events))
        runtime.register_module(FailingModule("second", events, ("first",)))
        with self.assertRaises(RuntimeStartError):
            runtime.start()
        self.assertEqual(
            events,
            ["start:first", "start:second", "stop:second", "stop:first"],
        )
        self.assertEqual(runtime.state.value, "failed")

    def test_shutdown_attempts_every_module_and_aggregates_errors(self):
        events = []
        runtime = Runtime()
        runtime.register_module(ShutdownFailingModule("first", events))
        runtime.register_module(RecordingModule("second", events, ("first",)))
        runtime.start()
        with self.assertRaises(RuntimeShutdownError) as raised:
            runtime.stop()
        self.assertEqual(len(raised.exception.errors), 1)
        self.assertEqual(events, ["start:first", "start:second", "stop:second", "stop:first"])
        self.assertEqual(runtime.state.value, "stopped")

    def test_module_dependencies_are_resolved(self):
        runtime = Runtime()
        events = []
        runtime.register_module(RecordingModule("second", events, ("first",)))
        runtime.register_module(RecordingModule("first", events))
        runtime.start()
        self.assertEqual(events, ["start:first", "start:second"])

    def test_duplicate_module_is_rejected(self):
        runtime = Runtime()
        runtime.register_module(RecordingModule("core", []))
        with self.assertRaises(DuplicateModuleError):
            runtime.register_module(RecordingModule("core", []))

    def test_missing_dependency_is_rejected(self):
        runtime = Runtime()
        runtime.register_module(RecordingModule("dependent", [], ("missing",)))
        with self.assertRaises(MissingModuleDependencyError):
            runtime.start()

    def test_dependency_cycle_is_rejected(self):
        runtime = Runtime()
        runtime.register_module(RecordingModule("a", [], ("b",)))
        runtime.register_module(RecordingModule("b", [], ("a",)))
        with self.assertRaises(CircularModuleDependencyError):
            runtime.start()

    def test_modules_cannot_be_registered_after_start(self):
        runtime = Runtime().start()
        with self.assertRaises(RuntimeStateError):
            runtime.register_module(RecordingModule("late", []))

    def test_provider_registry_enforces_unique_names(self):
        registry = ProviderRegistry()
        provider = type("Provider", (), {"name": "local"})()
        registry.register(provider)
        self.assertIs(registry.get("local"), provider)
        with self.assertRaises(DuplicateProviderError):
            registry.register(provider)

    def test_event_bus_subscribe_publish_unsubscribe(self):
        bus = EventBus()
        received = []
        unsubscribe = bus.subscribe("sample", received.append)
        event = bus.publish(Event("sample", {"value": 7}))
        unsubscribe()
        bus.publish("sample")
        self.assertEqual(received, [event])
        self.assertEqual(received[0].payload["value"], 7)


if __name__ == "__main__":
    unittest.main()
