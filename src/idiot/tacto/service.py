"""Application-facing TACTO service lifecycle boundary."""


class TactoService:
    """Service facade bound to the owning Purple Idiot runtime.

    Domain workflows are added in subsequent TACTO milestones. Keeping the
    service boundary small here ensures the module can be registered and
    lifecycle-tested without optional dependencies or external systems.
    """

    def __init__(self):
        self._runtime = None

    @property
    def runtime(self):
        """Return the owning runtime, or None before startup/after shutdown."""
        return self._runtime

    @property
    def initialized(self):
        return self._runtime is not None

    def bind_runtime(self, runtime):
        if runtime is None:
            raise TypeError("runtime must not be None")
        if self._runtime is not None and self._runtime is not runtime:
            raise RuntimeError("TACTO service is already bound to another runtime")
        self._runtime = runtime
        return self

    def unbind_runtime(self):
        self._runtime = None
        return self
