"""Explicit in-process adapter registry for the Unified EDA Integration Framework.

The registry never discovers, imports, or executes adapter code. Hosts construct
trusted adapter instances and register them deliberately.
"""
from typing import Tuple, runtime_checkable, Protocol

from .contracts import EDARequest, ToolCapabilities


@runtime_checkable
class EDAAdapter(Protocol):
    """Host-supplied adapter contract used by the registry and EDA service."""

    @property
    def capabilities(self):
        """Return the adapter's immutable ToolCapabilities declaration."""
        ...

    def validate(self, request: EDARequest):
        """Validate a request against the adapter's supported domain/tool inputs."""
        ...

    def submit(self, request: EDARequest) -> str:
        """Submit a validated request and return a provider-scoped job identifier."""
        ...

    def status(self, job_id: str) -> str:
        """Return the canonical provider job state for a submitted job."""
        ...

    def cancel(self, job_id: str) -> bool:
        """Request cancellation; True means the request was accepted, not completed."""
        ...


class AdapterRegistry:
    """Deterministic registry of explicitly supplied adapter instances."""

    def __init__(self):
        self._adapters = {}

    def register(self, adapter, replace=False):
        """Register an adapter instance by its declared adapter_id.

        Duplicate IDs fail closed unless replace=True is explicitly supplied.
        """
        if not isinstance(adapter, EDAAdapter):
            raise TypeError(
                "adapter must implement capabilities, validate, submit, status and cancel"
            )
        capabilities = adapter.capabilities
        if not isinstance(capabilities, ToolCapabilities):
            raise TypeError("adapter.capabilities must be ToolCapabilities")
        adapter_id = capabilities.adapter_id
        if adapter_id in self._adapters and not replace:
            raise ValueError("adapter_id is already registered: {}".format(adapter_id))
        self._adapters[adapter_id] = adapter
        return adapter

    def unregister(self, adapter_id):
        """Remove and return a registered adapter, or raise KeyError."""
        if not isinstance(adapter_id, str) or not adapter_id.strip():
            raise ValueError("adapter_id must be a non-empty string")
        return self._adapters.pop(adapter_id.strip())

    def get(self, adapter_id):
        """Return one explicitly registered adapter, or raise KeyError."""
        if not isinstance(adapter_id, str) or not adapter_id.strip():
            raise ValueError("adapter_id must be a non-empty string")
        return self._adapters[adapter_id.strip()]

    def find(self, operation=None, input_format=None, output_format=None):
        """Return adapters matching every supplied capability filter.

        Results are sorted by adapter_id for deterministic host selection.
        An omitted filter imposes no constraint; no adapter is selected implicitly.
        """
        for value, label in (
            (operation, "operation"),
            (input_format, "input_format"),
            (output_format, "output_format"),
        ):
            if value is not None and (not isinstance(value, str) or not value.strip()):
                raise ValueError("{} must be a non-empty string when supplied".format(label))
        matches = []
        for adapter_id in sorted(self._adapters):
            capabilities = self._adapters[adapter_id].capabilities
            if operation is not None and operation not in capabilities.operations:
                continue
            if input_format is not None and input_format not in capabilities.input_formats:
                continue
            if output_format is not None and output_format not in capabilities.output_formats:
                continue
            matches.append(self._adapters[adapter_id])
        return tuple(matches)

    def list_capabilities(self) -> Tuple[ToolCapabilities, ...]:
        """Return immutable capability declarations in deterministic ID order."""
        return tuple(
            self._adapters[adapter_id].capabilities
            for adapter_id in sorted(self._adapters)
        )

    def __len__(self):
        return len(self._adapters)

    def __contains__(self, adapter_id):
        return adapter_id in self._adapters


__all__ = ["EDAAdapter", "AdapterRegistry"]
