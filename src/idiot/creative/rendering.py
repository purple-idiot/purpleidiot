from dataclasses import dataclass, field
from enum import Enum
from typing import BinaryIO, Optional, Protocol, Tuple, runtime_checkable
from uuid import uuid4
from math import gcd

from .models import EditSequence, MediaAssetCategory


@dataclass(frozen=True)
class RenderProfile:
    container: str
    video_codec: str
    width: int
    height: int
    frame_rate_numerator: Optional[int] = None
    frame_rate_denominator: Optional[int] = None
    audio_codec: Optional[str] = "aac"
    audio_sample_rate: int = 48000
    audio_channels: int = 2

    def __post_init__(self):
        if not isinstance(self.container, str) or not self.container.strip():
            raise ValueError("render container must be a non-empty string")
        if not isinstance(self.video_codec, str) or not self.video_codec.strip():
            raise ValueError("video codec must be a non-empty string")
        for name, value in (("width", self.width), ("height", self.height)):
            if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
                raise ValueError("{} must be a positive integer".format(name))
        numerator = self.frame_rate_numerator
        denominator = self.frame_rate_denominator
        if (numerator is None) != (denominator is None):
            raise ValueError("frame rate numerator and denominator must be supplied together")
        if self.audio_codec is not None and (
            not isinstance(self.audio_codec, str) or not self.audio_codec.strip()
        ):
            raise ValueError("audio codec must be a non-empty string or None")
        if (
            isinstance(self.audio_sample_rate, bool)
            or not isinstance(self.audio_sample_rate, int)
            or self.audio_sample_rate not in (44100, 48000, 96000)
        ):
            raise ValueError("audio sample rate must be 44100, 48000, or 96000 Hz")
        if (
            isinstance(self.audio_channels, bool)
            or not isinstance(self.audio_channels, int)
            or self.audio_channels != 2
        ):
            raise ValueError("initial audio rendering supports stereo output only")
        if numerator is not None:
            if (
                isinstance(numerator, bool)
                or not isinstance(numerator, int)
                or numerator <= 0
                or isinstance(denominator, bool)
                or not isinstance(denominator, int)
                or denominator <= 0
            ):
                raise ValueError("render frame rate must be a positive rational value")
            divisor = gcd(numerator, denominator)
            object.__setattr__(self, "frame_rate_numerator", numerator // divisor)
            object.__setattr__(self, "frame_rate_denominator", denominator // divisor)


@dataclass(frozen=True)
class RenderAssetReference:
    asset_id: str
    storage_provider: str
    storage_key: str
    category: MediaAssetCategory
    checksum_sha256: Optional[str] = None
    byte_size: Optional[int] = None
    mime_type: Optional[str] = None

    def __post_init__(self):
        for name, value in (
            ("asset_id", self.asset_id),
            ("storage_provider", self.storage_provider),
            ("storage_key", self.storage_key),
        ):
            if not isinstance(value, str) or not value.strip():
                raise ValueError("{} must be a non-empty string".format(name))
        try:
            category = (
                self.category
                if isinstance(self.category, MediaAssetCategory)
                else MediaAssetCategory(self.category)
            )
        except (TypeError, ValueError) as exc:
            raise ValueError("unsupported render asset category") from exc
        if self.checksum_sha256 is not None:
            checksum = self.checksum_sha256
            if (
                not isinstance(checksum, str)
                or len(checksum) != 64
                or any(char not in "0123456789abcdefABCDEF" for char in checksum)
            ):
                raise ValueError("checksum_sha256 must contain 64 hexadecimal characters")
            object.__setattr__(self, "checksum_sha256", checksum.lower())
        if self.byte_size is not None and (
            isinstance(self.byte_size, bool)
            or not isinstance(self.byte_size, int)
            or self.byte_size < 0
        ):
            raise ValueError("byte_size must be a non-negative integer or None")
        if self.mime_type is not None and (
            not isinstance(self.mime_type, str) or not self.mime_type.strip()
        ):
            raise ValueError("mime_type must be a non-empty string or None")
        object.__setattr__(self, "category", category)


@dataclass(frozen=True)
class RenderRequest:
    project_id: str
    sequence: EditSequence
    profile: RenderProfile
    assets: Tuple[RenderAssetReference, ...]
    request_id: str = field(default_factory=lambda: str(uuid4()))
    warnings: Tuple[str, ...] = ()

    def __post_init__(self):
        for name, value in (("project_id", self.project_id), ("request_id", self.request_id)):
            if not isinstance(value, str) or not value.strip():
                raise ValueError("{} must be a non-empty string".format(name))
        if not isinstance(self.sequence, EditSequence):
            raise TypeError("sequence must be an EditSequence instance")
        if not isinstance(self.profile, RenderProfile):
            raise TypeError("profile must be a RenderProfile instance")
        assets = tuple(self.assets)
        if any(not isinstance(asset, RenderAssetReference) for asset in assets):
            raise TypeError("render request assets must be RenderAssetReference instances")
        asset_ids = [asset.asset_id for asset in assets]
        if len(set(asset_ids)) != len(asset_ids):
            raise ValueError("render request asset IDs must be unique")
        referenced_ids = {
            clip.asset_id
            for track in self.sequence.tracks
            for clip in track.clips
        }
        if set(asset_ids) != referenced_ids:
            raise ValueError("render request asset manifest must exactly match sequence references")
        warnings = tuple(self.warnings)
        if any(not isinstance(item, str) or not item.strip() for item in warnings):
            raise ValueError("render request warnings must be non-empty strings")
        object.__setattr__(self, "assets", assets)
        object.__setattr__(self, "warnings", warnings)


class RenderJobState(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass(frozen=True)
class RenderJobStatus:
    state: RenderJobState
    progress: Optional[int] = None
    diagnostic: Optional[str] = None

    def __post_init__(self):
        try:
            state = self.state if isinstance(self.state, RenderJobState) else RenderJobState(self.state)
        except (TypeError, ValueError) as exc:
            raise ValueError("unsupported render job state") from exc
        if self.progress is not None and (
            isinstance(self.progress, bool)
            or not isinstance(self.progress, int)
            or not 0 <= self.progress <= 100
        ):
            raise ValueError("render progress must be an integer from 0 to 100")
        if self.diagnostic is not None:
            if not isinstance(self.diagnostic, str):
                raise TypeError("render diagnostic must be a string or None")
            if len(self.diagnostic) > 2048:
                raise ValueError("render diagnostic must not exceed 2048 characters")
        object.__setattr__(self, "state", state)


@dataclass(frozen=True)
class RenderJob:
    request_id: str
    backend_id: str
    backend_handle: str
    status: RenderJobStatus
    job_id: str = field(default_factory=lambda: str(uuid4()))

    def __post_init__(self):
        for name, value in (
            ("request_id", self.request_id),
            ("backend_id", self.backend_id),
            ("backend_handle", self.backend_handle),
            ("job_id", self.job_id),
        ):
            if not isinstance(value, str) or not value.strip():
                raise ValueError("{} must be a non-empty string".format(name))
        if not isinstance(self.status, RenderJobStatus):
            raise TypeError("status must be a RenderJobStatus instance")


@dataclass(frozen=True)
class RenderResult:
    job_id: str
    output_asset_id: str
    warnings: Tuple[str, ...] = ()

    def __post_init__(self):
        for name, value in (("job_id", self.job_id), ("output_asset_id", self.output_asset_id)):
            if not isinstance(value, str) or not value.strip():
                raise ValueError("{} must be a non-empty string".format(name))
        warnings = tuple(self.warnings)
        if any(not isinstance(item, str) or not item.strip() for item in warnings):
            raise ValueError("render result warnings must be non-empty strings")
        object.__setattr__(self, "warnings", warnings)


@runtime_checkable
class RenderAssetReader(Protocol):
    """Host-provided resolver for immutable asset references captured by a request."""

    def open(
        self,
        asset_id: str,
        storage_provider: str,
        storage_key: str,
    ) -> BinaryIO:
        ...


@runtime_checkable
class RenderBackend(Protocol):
    """Optional renderer adapter; no concrete media engine is required by core."""

    backend_id: str

    def submit(self, request: RenderRequest, asset_reader: RenderAssetReader) -> str:
        ...

    def get_status(self, backend_handle: str) -> RenderJobStatus:
        ...

    def cancel(self, backend_handle: str) -> bool:
        ...

    def open_output(self, backend_handle: str) -> BinaryIO:
        ...
