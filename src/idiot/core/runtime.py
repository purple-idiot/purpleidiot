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
        if not name or not name.strip():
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
                for module in reversed(initialized):
                    try:
                        module.shutdown()
                    except Exception:
                        # Preserve the initialization exception as the primary
                        # failure; cleanup aggregation is a separate contract.
                        pass
                self._initialized = []
                self._state = RuntimeState.FAILED
                self._transition_active = False
                raise RuntimeStartError("runtime initialization failed") from exc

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
                self.events.publish("runtime.stopped")
            finally:
                self._transition_active = False

            if errors:
                raise RuntimeShutdownError(errors)
            return self

    def __enter__(self):
        return self.start()

    def __exit__(self, exc_type, exc_value, traceback):
        self.stop()
        return False
