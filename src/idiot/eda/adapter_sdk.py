"""Developer-facing base class for authoring UEIF adapters.

The SDK is an ergonomic layer over the existing EDAAdapter protocol. It does not
load plugins, execute tools, install providers, or grant trust to adapter code.
"""
from abc import ABC, abstractmethod

from .contracts import EDARequest, ToolCapabilities


class AdapterBase(ABC):
    """Typed starting point for a host-supplied UEIF adapter.

    Subclasses provide submit/status/cancel behavior. The base implementation
    validates the common request envelope against declared capabilities before
    subclass-specific validation runs.
    """

    def __init__(self, capabilities: ToolCapabilities):
        if not isinstance(capabilities, ToolCapabilities):
            raise TypeError("capabilities must be a ToolCapabilities instance")
        self._capabilities = capabilities

    @property
    def capabilities(self) -> ToolCapabilities:
        """Return the immutable adapter capability declaration."""
        return self._capabilities

    def validate(self, request: EDARequest) -> None:
        """Validate common request identity, operation and input media types."""
        if not isinstance(request, EDARequest):
            raise TypeError("request must be an EDARequest")
        if request.operation not in self.capabilities.operations:
            raise ValueError("adapter does not declare the requested operation")
        supported = self.capabilities.input_formats
        if supported:
            unsupported = sorted({
                artifact.media_type
                for artifact in request.input_artifacts
                if artifact.media_type not in supported
            })
            if unsupported:
                raise ValueError(
                    "adapter does not declare support for input format: {}".format(
                        ", ".join(unsupported)
                    )
                )

    @abstractmethod
    def submit(self, request: EDARequest) -> str:
        """Submit a validated request and return a provider-scoped job ID."""
        raise NotImplementedError

    @abstractmethod
    def status(self, job_id: str) -> str:
        """Return a canonical UEIF job state for a provider-scoped job ID."""
        raise NotImplementedError

    @abstractmethod
    def cancel(self, job_id: str) -> bool:
        """Request cancellation; True means accepted, not necessarily completed."""
        raise NotImplementedError


__all__ = ["AdapterBase"]
