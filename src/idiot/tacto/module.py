"""Purple Idiot module entry point for TACTO."""

from ..core.contracts import ModuleMetadata
from .service import TactoService


class Tacto:
    """Opt-in module boundary for end-to-end product engineering."""

    metadata = ModuleMetadata(
        name="tacto",
        version="0.1.0",
        description=(
            "Product engineering lifecycle foundations from definition through "
            "design, verification, manufacturing planning, and quality."
        ),
    )

    def __init__(self):
        self.service = TactoService()
        self._runtime = None

    def initialize(self, runtime):
        if self._runtime is not None and self._runtime is not runtime:
            raise RuntimeError("TACTO is already attached to another runtime")
        self.service.bind_runtime(runtime)
        self._runtime = runtime

    def shutdown(self):
        self.service.unbind_runtime()
        self._runtime = None
