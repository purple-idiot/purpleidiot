from enum import Enum
from typing import Optional

from ..exceptions import RuntimeShutdownError, RuntimeStartError, RuntimeStateError
from .config import RuntimeConfig
from .events import EventBus
from .registry import ModuleRegistry, ProviderRegistry


class RuntimeState(str, Enum):
    CREATED = "created"
    RUNNING = "running"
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

    @property
    def state(self):
        return self._state

    def register_module(self, module):
        if self._state is not RuntimeState.CREATED:
            raise RuntimeStateError("modules can only be registered before the runtime starts")
        return self.modules.register(module)

    def discover_modules(self, group="purple_idiot.modules"):
        if self._state is not RuntimeState.CREATED:
            raise RuntimeStateError("modules can only be discovered before the runtime starts")
        return self.modules.discover(group=group)

    def start(self):
        if self._state is RuntimeState.RUNNING:
            return self
        if self._state is not RuntimeState.CREATED:
            raise RuntimeStateError(f"cannot start a runtime in state '{self._state.value}'")
        ordered_modules = self.modules.ordered()
        initialized = []
        try:
            for module in ordered_modules:
                initialized.append(module)
                module.initialize(self)
        except Exception as exc:
            for module in reversed(initialized):
                try:
                    module.shutdown()
                except Exception:
                    pass
            self._state = RuntimeState.FAILED
            raise RuntimeStartError("runtime initialization failed") from exc
        self._initialized = initialized
        self._state = RuntimeState.RUNNING
        self.events.publish("runtime.started")
        return self

    def stop(self):
        if self._state is RuntimeState.STOPPED:
            return self
        if self._state is RuntimeState.FAILED:
            raise RuntimeStateError("a failed runtime cannot be stopped")
        errors = []
        for module in reversed(self._initialized):
            try:
                module.shutdown()
            except Exception as exc:
                errors.append(exc)
        self._initialized = []
        self._state = RuntimeState.STOPPED
        self.events.publish("runtime.stopped")
        if errors:
            raise RuntimeShutdownError(errors)
        return self

    def __enter__(self):
        return self.start()

    def __exit__(self, exc_type, exc_value, traceback):
        self.stop()
        return False
