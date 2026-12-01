from ..core.contracts import ModuleMetadata
from .service import AIService


class AIModule:
    metadata = ModuleMetadata(
        name="ai",
        version="0.2.0",
        description="Provider-neutral generative AI and agent orchestration services.",
    )

    def __init__(self):
        self.service = AIService()
        self._runtime = None

    def initialize(self, runtime):
        self._runtime = runtime
        self.service.bind_provider_registry(runtime.providers)

    def shutdown(self):
        self._runtime = None
