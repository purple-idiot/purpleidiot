from enum import Enum
from threading import RLock
from typing import Optional

from ..exceptions import RuntimeShutdownError, RuntimeStartError, RuntimeStateError
from .config import RuntimeConfig
from .events import EventBus
from .registry import ModuleRegistry, ProviderRegistry


class RuntimeState(str, Enum):
    CREATED = "created"
    STARTING = "starting"
    RUNNING = "running"
    STOPPING = "stopping"
    STOPPED = "stopped"
    FAILED = "failed"


class Runtime:
    def __init__(self, name="purple-idiot", config: Optional[RuntimeConfig] = None):
        if not isinstance(name, str):
            raise TypeError("runtime name must be a string")
        if not name.strip():
            raise ValueError("runtime name must not be empty")
        self.name = name
        self.config = config or RuntimeConfig()
        self.modules = ModuleRegistry()
        self.providers = ProviderRegistry()
        self.events = EventBus()
        self._state = RuntimeState.CREATED
        self._initialized = []
        self._lifecycle_lock = RLock()
        self._transition_active = False

    @property
    def state(self):
        return self._state

    def register_module(self, module):
        with self._lifecycle_lock:
            if self._state is not RuntimeState.CREATED or self._transition_active:
                raise RuntimeStateError("modules can only be registered before the runtime starts")
            return self.modules.register(module)

    def discover_modules(self, group="purple_idiot.modules"):
        with self._lifecycle_lock:
            if self._state is not RuntimeState.CREATED or self._transition_active:
                raise RuntimeStateError("modules can only be discovered before the runtime starts")
            return self.modules.discover(group=group)

    def start(self):
        with self._lifecycle_lock:
            if self._transition_active:
                raise RuntimeStateError("runtime lifecycle transitions cannot be re-entered")
            if self._state is RuntimeState.RUNNING:
                return self
            if self._state is not RuntimeState.CREATED:
                raise RuntimeStateError(
                    f"cannot start a runtime in state '{self._state.value}'"
                )

            # Resolve dependencies before entering STARTING so a configuration
            # error remains repairable without forcing the runtime into FAILED.
            ordered_modules = self.modules.ordered()
            self._transition_active = True
            self._state = RuntimeState.STARTING
            initialized = []
            try:
                for module in ordered_modules:
                    # Include the current module so its shutdown hook can clean
                    # up resources acquired before initialize() raised.
                    initialized.append(module)
                    module.initialize(self)
            except Exception as exc:
                rollback_errors = []
                for module in reversed(initialized):
                    try:
                        module.shutdown()
                    except Exception as cleanup_error:
                        rollback_errors.append(cleanup_error)
                self._initialized = []
                self._state = RuntimeState.FAILED
                self._transition_active = False
                raise RuntimeStartError(
                    "runtime initialization failed",
                    cleanup_errors=rollback_errors,
                ) from exc

            self._initialized = initialized
            self._state = RuntimeState.RUNNING
            try:
                self.events.publish("runtime.started")
            finally:
                self._transition_active = False
            return self

    def stop(self):
        with self._lifecycle_lock:
            if self._transition_active:
                raise RuntimeStateError("runtime lifecycle transitions cannot be re-entered")
            if self._state is RuntimeState.STOPPED:
                return self
            if self._state is RuntimeState.FAILED:
                raise RuntimeStateError("a failed runtime cannot be stopped")

            self._transition_active = True
            self._state = RuntimeState.STOPPING
            errors = []
            try:
                for module in reversed(self._initialized):
                    try:
                        module.shutdown()
                    except Exception as exc:
                        errors.append(exc)
                self._initialized = []
                self._state = RuntimeState.STOPPED
                observer_error = None
                try:
                    self.events.publish("runtime.stopped")
                except Exception as exc:
                    observer_error = exc
            finally:
                self._transition_active = False

            if errors:
                if observer_error is not None:
                    errors.append(observer_error)
                    raise RuntimeShutdownError(errors) from observer_error
                raise RuntimeShutdownError(errors)
            if observer_error is not None:
                raise observer_error
            return self

    def __enter__(self):
        return self.start()

    def __exit__(self, exc_type, exc_value, traceback):
        try:
            self.stop()
        except Exception as shutdown_error:
            if exc_value is not None:
                # Preserve the exception from the with-body as the primary
                # failure while retaining cleanup failure as its explicit cause.
                raise exc_value from shutdown_error
            raise
        return False
