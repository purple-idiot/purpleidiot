from ..core.contracts import ModuleMetadata
from .service import CreativeService


class CreativeModule:
    metadata = ModuleMetadata(
        name="creative",
        version="0.2.0",
        description="Creative project and scene development services.",
    )

    def __init__(self):
        self.service = CreativeService()
        self._runtime = None

    def initialize(self, runtime):
        self._runtime = runtime
        ai_module = runtime.modules.get("ai", default=None)
        self.service = CreativeService(ai_module.service if ai_module else None)

    def shutdown(self):
        self._runtime = None
