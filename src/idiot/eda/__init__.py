"""Unified EDA Integration Framework (UEIF) neutral contracts.

The package is opt-in and has no mandatory external dependencies. Domain-specific
models and provider execution are deliberately outside this initial contract layer.
"""
from .contracts import (
    EDA_CONTRACT_SCHEMA_VERSION,
    UEIF_PROJECT_FORMAT,
    DesignRef,
    PayloadRef,
    ArtifactRef,
    ProjectManifest,
    ToolCapabilities,
    EDARequest,
    EDAResult,
)
from .registry import EDAAdapter, AdapterRegistry

__all__ = [
    "EDA_CONTRACT_SCHEMA_VERSION",
    "UEIF_PROJECT_FORMAT",
    "DesignRef",
    "PayloadRef",
    "ArtifactRef",
    "ProjectManifest",
    "ToolCapabilities",
    "EDARequest",
    "EDAResult",
    "EDAAdapter",
    "AdapterRegistry",
]
