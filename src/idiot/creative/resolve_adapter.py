"""Optional, side-effect-free DaVinci Resolve handoff adapter.

The baseline integration uses portable OTIO packages. It never launches Resolve,
connects to a Resolve scripting endpoint, or mutates an external project.
"""

import os
import stat
from dataclasses import dataclass
from typing import Optional, Tuple

from .otio_adapter import OpenTimelineIOAdapter
from .production_package import ProductionPackage, verify_production_package


class ResolveIntegrationError(ValueError):
    """Raised when a Resolve handoff or import proposal is invalid."""


@dataclass(frozen=True)
class ResolveCapabilities:
    """Capabilities known to the host; unknown application state stays unknown."""

    otio_handoff: bool
    resolve_detected: Optional[bool] = None
    resolve_scripting: Optional[bool] = None
    workflow_integration: bool = False

    def __post_init__(self):
        for name in (
            "otio_handoff",
            "resolve_detected",
            "resolve_scripting",
            "workflow_integration",
        ):
            value = getattr(self, name)
            if value is not None and not isinstance(value, bool):
                raise TypeError("{} must be a boolean or None".format(name))


@dataclass(frozen=True)
class ResolveHandoff:
    """Verified package paths and instructions for a user-driven Resolve import."""

    package: ProductionPackage
    package_directory: str
    timeline_path: str
    instructions: str


@dataclass(frozen=True)
class ResolveImportProposal:
    """An OTIO import proposal; the host must explicitly apply its sequence."""

    sequence: object
    source_path: str
    notes: Tuple[str, ...] = ()


class DaVinciResolveAdapter:
    """Provider-neutral DaVinci Resolve integration over OpenTimelineIO."""

    adapter_id = "davinci-resolve"
    display_name = "DaVinci Resolve"
    adapter_category = "application"

    def __init__(self, otio_adapter=None):
        self._otio_adapter = otio_adapter or OpenTimelineIOAdapter()

    def capabilities(
        self,
        *,
        resolve_detected=None,
        resolve_scripting=None,
    ):
        """Return a report without probing paths, importing SDKs, or contacting Resolve.

        The optional application-state values must come from an explicit host probe.
        This adapter itself deliberately performs no application detection.
        """
        return ResolveCapabilities(
            otio_handoff=OpenTimelineIOAdapter.is_available(),
            resolve_detected=resolve_detected,
            resolve_scripting=resolve_scripting,
            workflow_integration=False,
        )

    def prepare_handoff(self, package_directory):
        """Verify a portable package and return paths for manual import in Resolve."""
        package = verify_production_package(package_directory)
        root = os.path.realpath(package.root_path)
        timeline = os.path.realpath(package.timeline_path)
        if os.path.commonpath((root, timeline)) != root:
            raise ResolveIntegrationError("verified timeline is outside the package root")
        if not os.path.isfile(timeline):
            raise ResolveIntegrationError("verified OTIO timeline is unavailable")
        return ResolveHandoff(
            package=package,
            package_directory=root,
            timeline_path=timeline,
            instructions=(
                "In DaVinci Resolve, use File > Import Timeline and select "
                "the supplied timeline.otio file. Media is stored beside the "
                "timeline in this portable package. Resolve is not launched "
                "or modified by this handoff."
            ),
        )

    def propose_import(
        self,
        timeline_path,
        *,
        asset_resolver=None,
        fallback_frame_rate_numerator=None,
        fallback_frame_rate_denominator=1,
    ):
        """Read a user-exported OTIO file and return a proposal, never a project mutation."""
        if not isinstance(timeline_path, (str, os.PathLike)):
            raise TypeError("timeline_path must be a filesystem path")
        supplied = os.path.abspath(os.path.expanduser(os.fspath(timeline_path)))
        try:
            info = os.lstat(supplied)
        except OSError as exc:
            raise ResolveIntegrationError("OTIO timeline is inaccessible") from exc
        if not stat.S_ISREG(info.st_mode):
            raise ResolveIntegrationError("OTIO timeline must be a regular, non-symlink file")
        if not supplied.lower().endswith(".otio"):
            raise ResolveIntegrationError("Resolve import proposal requires an .otio file")

        sequence = self._otio_adapter.read_from_file(
            supplied,
            asset_resolver=asset_resolver,
            fallback_frame_rate_numerator=fallback_frame_rate_numerator,
            fallback_frame_rate_denominator=fallback_frame_rate_denominator,
        )
        notes = (
            "Resolve-specific grades, effects, Fusion compositions, titles, "
            "retiming, keyframes, and markers are not represented by this "
            "baseline interchange contract. Review the timeline in the host "
            "before applying the proposed sequence.",
        )
        return ResolveImportProposal(
            sequence=sequence,
            source_path=os.path.realpath(supplied),
            notes=notes,
        )


__all__ = [
    "DaVinciResolveAdapter",
    "ResolveCapabilities",
    "ResolveHandoff",
    "ResolveImportProposal",
    "ResolveIntegrationError",
]
