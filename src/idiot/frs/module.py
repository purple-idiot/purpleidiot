from ..core.contracts import ModuleMetadata
from .service import FRSService


class FRSModule:
    metadata = ModuleMetadata(
        name="frs",
        version="0.2.0",
        description="Provider-neutral face detection, recognition, tracking and camera workflows.",
    )

    def __init__(self, config=None, backend=None):
        self.service = FRSService(config=config, backend=backend)
        self._runtime = None

    def initialize(self, runtime):
        self._runtime = runtime
        self.service.bind_runtime(runtime)

    def shutdown(self):
        self.service.stop()
        self._runtime = None
