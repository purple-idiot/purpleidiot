"""Phase 1 core-runtime characterization and regression tests."""

import unittest
from unittest.mock import patch

from idiot.core import Event, EventBus, ModuleMetadata, Runtime, RuntimeConfig
from idiot.exceptions import DuplicateModuleError, MissingModuleDependencyError, RuntimeStartError


class _ObservedRLock:
    """RLock test double that exposes acquisition attempts without changing locking."""

    def __init__(self):
        from threading import Condition, RLock

        self._lock = RLock()
        self._condition = Condition()
        self.attempts = 0

    def __enter__(self):
        with self._condition:
            self.attempts += 1
            self._condition.notify_all()
        self._lock.acquire()
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self._lock.release()

    def wait_for_attempts(self, expected, timeout=5):
        with self._condition:
            return self._condition.wait_for(
                lambda: self.attempts >= expected,
                timeout=timeout,
            )


class _Module:
    def __init__(self, name="sample", dependencies=(), events=None):
        self.metadata = ModuleMetadata(name=name, dependencies=dependencies)
        self.events = events if events is not None else []

    def initialize(self, runtime):
        self.events.append("initialize:" + self.metadata.name)

    def shutdown(self):
        self.events.append("shutdown:" + self.metadata.name)


class _EntryPoint:
    def __init__(self, loaded=None, error=None):
        self.loaded = loaded
        self.error = error

    def load(self):
        if self.error is not None:
            raise self.error
        return self.loaded


class _ModernEntryPoints:
    def __init__(self, selected):
        self.selected = selected
        self.requested_group = None

    def select(self, *, group):
        self.requested_group = group
        return self.selected


class CoreRuntimeCharacterizationTests(unittest.TestCase):
    def test_start_event_handler_exception_leaves_runtime_running(self):
        runtime = Runtime()
        events = []
        runtime.register_module(_Module(events=events))

        def fail(_event):
            raise RuntimeError("start observer failed")

        runtime.events.subscribe("runtime.started", fail)
        with self.assertRaisesRegex(RuntimeError, "start observer failed"):
            runtime.start()

        self.assertEqual(runtime.state.value, "running")
        self.assertEqual(events, ["initialize:sample"])
        runtime.stop()

    def test_stop_event_handler_exception_leaves_runtime_stopped(self):
        runtime = Runtime()
        events = []
        runtime.register_module(_Module(events=events))
        runtime.start()

        def fail(_event):
            raise RuntimeError("stop observer failed")

        runtime.events.subscribe("runtime.stopped", fail)
        with self.assertRaisesRegex(RuntimeError, "stop observer failed"):
            runtime.stop()

        self.assertEqual(runtime.state.value, "stopped")
        self.assertEqual(events, ["initialize:sample", "shutdown:sample"])

    def test_event_handler_exception_stops_dispatch_to_later_handlers(self):
        bus = EventBus()
        received = []

        def fail(_event):
            received.append("first")
            raise RuntimeError("handler failed")

        bus.subscribe("sample", fail)
        bus.subscribe("sample", lambda _event: received.append("second"))

        with self.assertRaisesRegex(RuntimeError, "handler failed"):
            bus.publish("sample")

        self.assertEqual(received, ["first"])

    def test_event_payload_outer_mapping_is_read_only_but_nested_list_is_mutable(self):
        nested = ["before"]
        event = Event("sample", {"nested": nested})

        with self.assertRaises(TypeError):
            event.payload["new"] = True

        event.payload["nested"].append("after")
        self.assertEqual(event.payload["nested"], ["before", "after"])

    def test_discovery_failure_does_not_register_partial_modules(self):
        from idiot.core import ModuleRegistry

        registry = ModuleRegistry()
        first = _EntryPoint(loaded=lambda: _Module("first"))
        second = _EntryPoint(error=RuntimeError("entry point load failed"))
        legacy_entry_points = {"purple_idiot.modules": [first, second]}

        with patch(
            "idiot.core.registry.package_metadata.entry_points",
            return_value=legacy_entry_points,
        ):
            with self.assertRaisesRegex(RuntimeError, "entry point load failed"):
                registry.discover()

        self.assertEqual(registry.names(), ())



    def test_discovery_duplicate_does_not_commit_staged_modules(self):
        from idiot.core import ModuleRegistry

        registry = ModuleRegistry()
        registry.register(_Module("existing"))
        entries = [
            _EntryPoint(loaded=lambda: _Module("staged")),
            _EntryPoint(loaded=lambda: _Module("existing")),
        ]

        with patch(
            "idiot.core.registry.package_metadata.entry_points",
            return_value={"purple_idiot.modules": entries},
        ):
            with self.assertRaises(DuplicateModuleError):
                registry.discover()

        self.assertEqual(registry.names(), ("existing",))

    def test_modern_entry_point_select_api_is_used(self):
        from idiot.core import ModuleRegistry

        registry = ModuleRegistry()
        available = _ModernEntryPoints([_EntryPoint(loaded=lambda: _Module("modern"))])

        with patch(
            "idiot.core.registry.package_metadata.entry_points",
            return_value=available,
        ):
            discovered = registry.discover(group="example.modules")

        self.assertEqual(available.requested_group, "example.modules")
        self.assertEqual(tuple(module.metadata.name for module in discovered), ("modern",))

    def test_dependency_resolution_failure_leaves_runtime_created(self):
        runtime = Runtime()
        runtime.register_module(_Module("dependent", dependencies=("missing",)))

        with self.assertRaises(MissingModuleDependencyError):
            runtime.start()

        self.assertEqual(runtime.state.value, "created")

    def test_stopping_created_runtime_transitions_to_stopped(self):
        runtime = Runtime()

        result = runtime.stop()

        self.assertIs(result, runtime)
        self.assertEqual(runtime.state.value, "stopped")

    def test_whitespace_only_runtime_environment_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "environment"):
            RuntimeConfig(environment="   ")

    def test_repeated_unsubscribe_is_safe(self):
        bus = EventBus()
        received = []
        unsubscribe = bus.subscribe("sample", received.append)

        unsubscribe()
        unsubscribe()
        bus.publish("sample")

        self.assertEqual(received, [])


if __name__ == "__main__":
    unittest.main()


class CoreRuntimeReentrancyCharacterizationTests(unittest.TestCase):
    def test_module_registration_is_rejected_during_initialization(self):
        from idiot.exceptions import RuntimeStateError

        runtime = Runtime()
        events = []

        class RegisteringModule(_Module):
            def initialize(self, active_runtime):
                super().initialize(active_runtime)
                active_runtime.register_module(_Module("late", events))

        runtime.register_module(RegisteringModule("registrar", events=events))
        with self.assertRaises(RuntimeStartError) as raised:
            runtime.start()

        self.assertIsInstance(raised.exception.__cause__, RuntimeStateError)
        self.assertEqual(runtime.modules.names(), ("registrar",))
        self.assertEqual(events, ["initialize:registrar", "shutdown:registrar"])
        self.assertEqual(runtime.state.value, "failed")



    def test_direct_module_registry_registration_is_rejected_during_initialization(self):
        from idiot.exceptions import RuntimeStateError

        runtime = Runtime()
        events = []

        class DirectRegisteringModule(_Module):
            def initialize(self, active_runtime):
                super().initialize(active_runtime)
                active_runtime.modules.register(_Module("late", events))

        runtime.register_module(DirectRegisteringModule("registrar", events=events))
        with self.assertRaises(RuntimeStartError) as raised:
            runtime.start()

        self.assertIsInstance(raised.exception.__cause__, RuntimeStateError)
        self.assertEqual(runtime.modules.names(), ("registrar",))
        self.assertEqual(events, ["initialize:registrar", "shutdown:registrar"])
        self.assertEqual(runtime.state.value, "failed")

    def test_module_cannot_stop_runtime_during_initialization(self):
        from idiot.exceptions import RuntimeStateError

        runtime = Runtime()
        events = []

        class StoppingModule(_Module):
            def initialize(self, active_runtime):
                events.append("initialize:stopping")
                active_runtime.stop()

        runtime.register_module(StoppingModule("stopping", events=events))
        with self.assertRaises(RuntimeStartError) as raised:
            runtime.start()

        self.assertIsInstance(raised.exception.__cause__, RuntimeStateError)
        self.assertEqual(
            events,
            ["initialize:stopping", "shutdown:stopping"],
        )
        self.assertEqual(runtime.state.value, "failed")




class CoreRuntimeRecoveryCharacterizationTests(unittest.TestCase):
    def test_startup_rollback_continues_after_shutdown_failure(self):
        runtime = Runtime()
        events = []

        class RollbackFailingModule(_Module):
            def initialize(self, active_runtime):
                events.append("initialize:broken")
                raise RuntimeError("primary initialization error")

            def shutdown(self):
                events.append("shutdown:broken")
                raise RuntimeError("rollback cleanup error")

        runtime.register_module(_Module("first", events=events))
        runtime.register_module(
            RollbackFailingModule("broken", dependencies=("first",), events=events)
        )

        with self.assertRaisesRegex(RuntimeStartError, "runtime initialization failed") as raised:
            runtime.start()

        self.assertIsInstance(raised.exception.__cause__, RuntimeError)
        self.assertEqual(len(raised.exception.cleanup_errors), 1)
        self.assertIsInstance(raised.exception.cleanup_errors[0], RuntimeError)
        self.assertEqual(str(raised.exception.cleanup_errors[0]), "rollback cleanup error")
        self.assertEqual(
            events,
            [
                "initialize:first",
                "initialize:broken",
                "shutdown:broken",
                "shutdown:first",
            ],
        )
        self.assertEqual(runtime.state.value, "failed")

    def test_dependency_failure_can_be_repaired_before_retry(self):
        runtime = Runtime()
        events = []
        runtime.register_module(
            _Module("dependent", dependencies=("missing",), events=events)
        )

        with self.assertRaises(MissingModuleDependencyError):
            runtime.start()

        self.assertEqual(runtime.state.value, "created")
        runtime.register_module(_Module("missing", events=events))
        runtime.start()

        self.assertEqual(events, ["initialize:missing", "initialize:dependent"])
        runtime.stop()

    def test_unsubscribing_later_handler_during_publish_keeps_current_snapshot(self):
        bus = EventBus()
        received = []
        unsubscribe_second = None

        def first(_event):
            received.append("first")
            unsubscribe_second()

        bus.subscribe("sample", first)
        unsubscribe_second = bus.subscribe(
            "sample", lambda _event: received.append("second")
        )

        bus.publish("sample")
        bus.publish("sample")

        self.assertEqual(received, ["first", "second", "first"])




class CoreRuntimeBoundaryCharacterizationTests(unittest.TestCase):
    def test_reentrant_start_is_rejected_and_rolls_back(self):
        from idiot.exceptions import RuntimeStateError

        runtime = Runtime()
        events = []

        class ReentrantModule(_Module):
            def initialize(self, active_runtime):
                events.append("initialize")
                active_runtime.start()

            def shutdown(self):
                events.append("shutdown")

        runtime.register_module(ReentrantModule("reentrant", events=events))
        with self.assertRaises(RuntimeStartError) as raised:
            runtime.start()

        self.assertIsInstance(raised.exception.__cause__, RuntimeStateError)
        self.assertEqual(events, ["initialize", "shutdown"])
        self.assertEqual(runtime.state.value, "failed")

    def test_stopped_event_exception_is_included_in_shutdown_aggregation(self):
        from idiot.exceptions import RuntimeShutdownError

        runtime = Runtime()
        events = []

        class ShutdownFailingModule(_Module):
            def shutdown(self):
                events.append("shutdown")
                raise ValueError("module shutdown failed")

        runtime.register_module(ShutdownFailingModule("bad", events=events))
        runtime.start()

        def fail_observer(_event):
            raise RuntimeError("stopped observer failed")

        runtime.events.subscribe("runtime.stopped", fail_observer)
        with self.assertRaises(RuntimeShutdownError) as raised:
            runtime.stop()

        self.assertEqual(len(raised.exception.errors), 2)
        self.assertIsInstance(raised.exception.errors[0], ValueError)
        self.assertIsInstance(raised.exception.errors[1], RuntimeError)
        self.assertIsInstance(raised.exception.__cause__, RuntimeError)
        self.assertEqual(runtime.state.value, "stopped")
        self.assertEqual(events, ["initialize:bad", "shutdown"])

    def test_module_metadata_rejects_duplicate_dependencies(self):
        with self.assertRaisesRegex(ValueError, "duplicates"):
            ModuleMetadata(
                name="dependent",
                dependencies=("base", "base"),
            )

    def test_module_metadata_rejects_whitespace_name_and_version(self):
        with self.assertRaisesRegex(ValueError, "module name"):
            ModuleMetadata(name="   ")
        with self.assertRaisesRegex(ValueError, "module version"):
            ModuleMetadata(name="valid", version="   ")

    def test_runtime_config_recursively_freezes_set_values(self):
        config = RuntimeConfig(settings={"features": {"one", "two"}})
        self.assertEqual(config.settings["features"], frozenset({"one", "two"}))
        with self.assertRaises(AttributeError):
            config.settings["features"].add("three")

    def test_runtime_config_rejects_mutable_custom_objects(self):
        class MutableSetting:
            def __init__(self):
                self.value = 1

        with self.assertRaisesRegex(TypeError, "immutable scalar"):
            RuntimeConfig(settings={"custom": MutableSetting()})


class CoreRuntimeConcurrencyCharacterizationTests(unittest.TestCase):
    def test_concurrent_start_calls_initialize_module_once(self):
        from threading import Event, Lock, Thread

        runtime = Runtime()
        observed_lock = _ObservedRLock()
        runtime._lifecycle_lock = observed_lock
        second_call_ready = Event()
        first_initialize_entered = Event()
        release_initialize = Event()
        guard = Lock()
        counts = {"initialize": 0, "started_events": 0}
        failures = []

        class BlockingModule(_Module):
            def initialize(self, active_runtime):
                with guard:
                    counts["initialize"] += 1
                first_initialize_entered.set()
                if not release_initialize.wait(timeout=5):
                    raise TimeoutError("test did not release initialization")

        runtime.register_module(BlockingModule("blocking"))
        observed_lock.attempts = 0
        runtime.events.subscribe(
            "runtime.started",
            lambda _event: counts.__setitem__(
                "started_events", counts["started_events"] + 1
            ),
        )

        def first_start():
            try:
                runtime.start()
            except Exception as exc:
                failures.append(exc)

        def second_start():
            second_call_ready.set()
            try:
                runtime.start()
            except Exception as exc:
                failures.append(exc)

        first = Thread(target=first_start)
        first.start()
        self.assertTrue(first_initialize_entered.wait(timeout=5))

        second = Thread(target=second_start)
        second.start()
        self.assertTrue(second_call_ready.wait(timeout=5))
        self.assertTrue(observed_lock.wait_for_attempts(2, timeout=5))
        release_initialize.set()

        first.join(timeout=10)
        second.join(timeout=10)

        self.assertFalse(first.is_alive())
        self.assertFalse(second.is_alive())
        self.assertEqual(failures, [])
        self.assertEqual(counts["initialize"], 1)
        self.assertEqual(counts["started_events"], 1)
        self.assertEqual(runtime.state.value, "running")
        runtime.stop()

    def test_handler_subscribed_during_publish_starts_on_next_publish(self):
        bus = EventBus()
        received = []

        def late_handler(_event):
            received.append("late")

        def first_handler(_event):
            received.append("first")
            bus.subscribe("sample", late_handler)

        bus.subscribe("sample", first_handler)
        bus.publish("sample")
        self.assertEqual(received, ["first"])

        bus.publish("sample")
        self.assertEqual(received, ["first", "first", "late"])



class CoreRegistryAndEventBoundaryCharacterizationTests(unittest.TestCase):
    def test_provider_registry_rejects_whitespace_explicit_name(self):
        from idiot.core import ProviderRegistry

        registry = ProviderRegistry()
        provider = type("Provider", (), {"name": "valid"})()

        with self.assertRaisesRegex(ValueError, "provider name"):
            registry.register(provider, name="   ")

        self.assertEqual(registry.names(), ())

    def test_unsubscribe_closure_removes_only_its_own_duplicate_registration(self):
        bus = EventBus()
        received = []
        handler = lambda _event: received.append("called")

        unsubscribe_first = bus.subscribe("sample", handler)
        bus.subscribe("sample", handler)

        unsubscribe_first()
        bus.publish("sample")
        self.assertEqual(received, ["called"])

        # An unsubscribe closure owns only its own subscription token. Calling
        # it again must not remove the other duplicate registration.
        unsubscribe_first()
        bus.publish("sample")
        self.assertEqual(received, ["called", "called"])

    def test_string_module_dependencies_are_rejected(self):
        with self.assertRaisesRegex(TypeError, "not a string"):
            ModuleMetadata(name="dependent", dependencies="base")



class CoreRegistryValidationCharacterizationTests(unittest.TestCase):
    def test_empty_explicit_provider_name_is_rejected(self):
        from idiot.core import ProviderRegistry

        registry = ProviderRegistry()
        provider = type("Provider", (), {"name": "provider-name"})()

        with self.assertRaisesRegex(ValueError, "provider name"):
            registry.register(provider, name="")

        self.assertEqual(registry.names(), ())

    def test_non_string_dependency_is_rejected_at_metadata_boundary(self):
        with self.assertRaisesRegex(TypeError, "dependency names"):
            ModuleMetadata(name="dependent", dependencies=(42,))



    def test_module_metadata_rejects_non_string_dependency_and_name_fields(self):
        with self.assertRaisesRegex(TypeError, "module name"):
            ModuleMetadata(name=42)
        with self.assertRaisesRegex(TypeError, "module version"):
            ModuleMetadata(name="valid", version=1)
        with self.assertRaisesRegex(ValueError, "dependency names"):
            ModuleMetadata(name="valid", dependencies=(" ",))

    def test_runtime_config_rejects_non_string_environment_and_keys(self):
        with self.assertRaisesRegex(TypeError, "environment"):
            RuntimeConfig(environment=7)
        with self.assertRaisesRegex(TypeError, "setting keys"):
            RuntimeConfig(settings={1: "invalid"})

    def test_provider_registry_rejects_non_string_names(self):
        from idiot.core import ProviderRegistry

        registry = ProviderRegistry()
        provider = type("Provider", (), {"name": 123})()
        with self.assertRaisesRegex(TypeError, "provider name"):
            registry.register(provider)

    def test_runtime_rejects_non_string_name(self):
        with self.assertRaisesRegex(TypeError, "runtime name"):
            Runtime(name=123)

    def test_runtime_config_rejects_non_mapping_settings(self):
        with self.assertRaisesRegex(TypeError, "settings must be a mapping"):
            RuntimeConfig(settings=[("valid", "but-not-a-mapping")])



class CoreRuntimeContextAndDispatchCharacterizationTests(unittest.TestCase):
    def test_context_manager_startup_failure_does_not_call_stop(self):
        runtime = Runtime()
        events = []

        class FailingModule(_Module):
            def initialize(self, active_runtime):
                events.append("initialize")
                raise RuntimeError("startup failed")

            def shutdown(self):
                events.append("shutdown")

        runtime.register_module(FailingModule("failing", events=events))
        with self.assertRaises(RuntimeStartError):
            with runtime:
                self.fail("context body must not run")

        self.assertEqual(events, ["initialize", "shutdown"])
        self.assertEqual(runtime.state.value, "failed")

    def test_context_manager_shutdown_error_masks_body_error(self):
        from idiot.exceptions import RuntimeShutdownError

        runtime = Runtime()
        events = []

        class ShutdownFailingModule(_Module):
            def shutdown(self):
                events.append("shutdown")
                raise ValueError("cleanup failed")

        runtime.register_module(ShutdownFailingModule("bad", events=events))
        with self.assertRaisesRegex(LookupError, "body failed") as raised:
            with runtime:
                raise LookupError("body failed")

        self.assertIsInstance(raised.exception.__cause__, RuntimeShutdownError)
        self.assertEqual(len(raised.exception.__cause__.errors), 1)
        self.assertIsInstance(raised.exception.__cause__.errors[0], ValueError)
        self.assertEqual(events, ["initialize:bad", "shutdown"])
        self.assertEqual(runtime.state.value, "stopped")



    def test_context_manager_preserves_body_error_when_stopped_observer_fails(self):
        runtime = Runtime()
        runtime.register_module(_Module())

        def fail_observer(_event):
            raise RuntimeError("stop observer failed")

        runtime.events.subscribe("runtime.stopped", fail_observer)
        with self.assertRaisesRegex(LookupError, "body failed") as raised:
            with runtime:
                raise LookupError("body failed")

        self.assertIsInstance(raised.exception.__cause__, RuntimeError)
        self.assertEqual(str(raised.exception.__cause__), "stop observer failed")
        self.assertEqual(runtime.state.value, "stopped")

    def test_nested_event_publish_dispatches_depth_first(self):
        bus = EventBus()
        received = []

        def first(event):
            received.append("first:" + event.name)
            if event.name == "outer":
                bus.publish("inner")

        bus.subscribe("outer", first)
        bus.subscribe("inner", lambda event: received.append("inner:" + event.name))
        bus.publish("outer")

        self.assertEqual(received, ["first:outer", "inner:inner"])



class CoreRuntimeLifecycleSynchronizationTests(unittest.TestCase):
    def test_lifecycle_observer_cannot_reenter_transition(self):
        from idiot.exceptions import RuntimeStateError

        runtime = Runtime()
        events = []
        runtime.register_module(_Module(events=events))
        observed = []

        def stop_from_started(_event):
            with self.assertRaises(RuntimeStateError):
                runtime.stop()
            observed.append(runtime.state.value)

        runtime.events.subscribe("runtime.started", stop_from_started)
        runtime.start()

        self.assertEqual(observed, ["running"])
        self.assertEqual(runtime.state.value, "running")
        self.assertEqual(events, ["initialize:sample"])
        runtime.stop()

    def test_concurrent_stop_waits_for_start_and_runs_once(self):
        from threading import Event, Thread

        runtime = Runtime()
        observed_lock = _ObservedRLock()
        runtime._lifecycle_lock = observed_lock
        initialize_entered = Event()
        release_initialize = Event()
        shutdown_count = []

        class BlockingModule(_Module):
            def initialize(self, active_runtime):
                initialize_entered.set()
                if not release_initialize.wait(timeout=5):
                    raise TimeoutError("test did not release initialization")

            def shutdown(self):
                shutdown_count.append("shutdown")

        runtime.register_module(BlockingModule("blocking"))
        observed_lock.attempts = 0

        start_thread = Thread(target=runtime.start)
        start_thread.start()
        self.assertTrue(initialize_entered.wait(timeout=5))

        stop_results = []
        stop_thread = Thread(target=lambda: stop_results.append(runtime.stop()))
        stop_thread.start()
        self.assertTrue(observed_lock.wait_for_attempts(2, timeout=5))
        release_initialize.set()

        start_thread.join(timeout=10)
        stop_thread.join(timeout=10)
        self.assertFalse(start_thread.is_alive())
        self.assertFalse(stop_thread.is_alive())
        self.assertEqual(stop_results, [runtime])
        self.assertEqual(shutdown_count, ["shutdown"])
        self.assertEqual(runtime.state.value, "stopped")
