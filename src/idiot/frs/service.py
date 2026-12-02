"""Application-facing FRS service and backend lifecycle."""

from ..exceptions import FRSBackendNotConfiguredError, FRSStateError


class FRSService:
    def __init__(self, config=None, backend=None):
        self.config = config
        self.backend = backend
        self._runtime = None
        self._running = False

    @property
    def running(self):
        return self._running

    def configure(self, config):
        if self._running:
            raise FRSStateError("cannot change FRS configuration while running")
        self.config = config
        return self

    def use_backend(self, backend):
        if self._running:
            raise FRSStateError("cannot replace the FRS backend while running")
        if not callable(getattr(backend, "start", None)) or not callable(
            getattr(backend, "stop", None)
        ):
            raise TypeError("backend must implement start(config, event_handler) and stop()")
        self.backend = backend
        return self

    def start(self, event_handler=None):
        if self._running:
            return self
        if self.config is None:
            raise FRSStateError("configure FRS cameras before starting")
        if self.backend is None:
            raise FRSBackendNotConfiguredError(
                "no FRS backend is configured; install and register a compatible backend"
            )
        self.backend.start(self.config, event_handler)
        self._running = True
        return self

    def stop(self):
        if self._running:
            try:
                self.backend.stop()
            finally:
                self._running = False
        return self

    def bind_runtime(self, runtime):
        self._runtime = runtime
        return self
