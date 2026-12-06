"""Opt-in discovery and explicit loading of installed platform-model plugins.

Entry-point enumeration reads package metadata only. It never calls EntryPoint.load().
Loading imports and executes third-party code in-process and therefore requires
an explicit approval decision by the host application.
"""
from dataclasses import dataclass, field
from importlib.metadata import entry_points
from typing import Any

from .platform_model import PlatformModelCapabilities, PlatformModelPlugin

PLATFORM_MODEL_ENTRY_POINT_GROUP = "idiot.quenting.platform_models"


@dataclass(frozen=True)
class InstalledPlatformPlugin:
    """Metadata for one installed entry point; discovery does not load its code."""

    name: str
    value: str
    group: str
    distribution: str = None
    version: str = None
    _entry_point: Any = field(default=None, repr=False, compare=False)


class PlatformPluginCatalog:
    """Discover installed plugin declarations and load only after explicit approval.

    The host application owns package installation, code review, dependency
    isolation and the approval decision. This class does not provide a sandbox.
    """

    def __init__(self, group=PLATFORM_MODEL_ENTRY_POINT_GROUP):
        if not isinstance(group, str) or not group.strip():
            raise ValueError("group must be a non-empty string")
        self.group = group

    def discover(self):
        """Return entry-point metadata without importing or executing plugins."""
        available = entry_points()
        if hasattr(available, "select"):
            candidates = available.select(group=self.group)
        else:  # Python 3.9 compatibility
            candidates = available.get(self.group, ())

        discovered = []
        for entry_point in candidates:
            distribution = None
            version = None
            dist = getattr(entry_point, "dist", None)
            if dist is not None:
                metadata = getattr(dist, "metadata", None)
                if metadata is not None:
                    distribution = metadata.get("Name")
                version = getattr(dist, "version", None)
            discovered.append(InstalledPlatformPlugin(
                name=entry_point.name,
                value=entry_point.value,
                group=entry_point.group,
                distribution=distribution,
                version=version,
                _entry_point=entry_point,
            ))
        return tuple(sorted(
            discovered,
            key=lambda item: (item.distribution or "", item.name, item.value),
        ))

    def load(self, candidate, approved=False):
        """Load one discovered plugin only after host approval.

        Calling EntryPoint.load() imports and executes package code in this
        process. Approval is an explicit host/user decision, not a security
        sandbox or a substitute for package review.
        """
        if not isinstance(candidate, InstalledPlatformPlugin):
            raise TypeError("candidate must be an InstalledPlatformPlugin")
        if approved is not True:
            raise PermissionError(
                "plugin loading requires explicit host approval (approved=True)"
            )
        if candidate.group != self.group or candidate._entry_point is None:
            raise ValueError("candidate was not discovered by this catalog")

        plugin = candidate._entry_point.load()
        if not isinstance(plugin, PlatformModelPlugin):
            raise TypeError(
                "loaded object must expose capabilities, validate(device), and evaluate(device)"
            )
        if not isinstance(plugin.capabilities, PlatformModelCapabilities):
            raise TypeError("loaded plugin capabilities must be PlatformModelCapabilities")
        return plugin
