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


class RenderCoordinator:
    """Coordinates immutable render requests and an optional backend.

    Job records are held in memory by this default coordinator. Hosts that need
    restart recovery should persist the same immutable records in their own job
    store; project serialization deliberately does not include operational jobs.
    """

    AUDIO_WARNING = "Audio tracks are preserved in the timeline but are not included in this video-only render."

    def __init__(self, backend: RenderBackend, asset_reader: RenderAssetReader):
        if not isinstance(backend, RenderBackend):
            raise TypeError("backend must implement RenderBackend")
        if not isinstance(asset_reader, RenderAssetReader):
            raise TypeError("asset_reader must implement RenderAssetReader")
        backend_id = getattr(backend, "backend_id", None)
        if not isinstance(backend_id, str) or not backend_id.strip():
            raise ValueError("render backend must expose a non-empty backend_id")
        self.backend = backend
        self.asset_reader = asset_reader
        self._jobs = {}
        self._requests = {}
        self._results = {}

    @staticmethod
    def _safe_diagnostic(value):
        if value is None:
            return None
        # Diagnostics are useful to operators but must not leak credentials or
        # machine-specific paths through the public job status.
        import re

        message = " ".join(str(value).split())
        message = re.sub(r"(?i)https?://[^\s/@]+:[^\s/@]+@", "[redacted]@", message)
        message = re.sub(r"(?i)(api[_-]?key|token|password|secret)=([^\s&]+)", r"\1=[redacted]", message)
        message = re.sub(r"(?<!\w)(?:[A-Za-z]:\\\\|/)(?:[^\s:]+[/\\\\])*[^\s:]+", "[path]", message)
        return message[:2048] or None

    @staticmethod
    def _find_sequence(project, sequence_id):
        for sequence in project.sequences:
            if sequence.sequence_id == sequence_id:
                return sequence
        raise ValueError("edit sequence was not found in the project")

    @classmethod
    def build_request(cls, project, sequence_id: str, profile: RenderProfile):
        from .models import CreativeProject
        from .timeline_validation import validate_timeline

        if not isinstance(project, CreativeProject):
            raise TypeError("project must be a CreativeProject instance")
        if not isinstance(profile, RenderProfile):
            raise TypeError("profile must be a RenderProfile instance")
        issues = validate_timeline(project)
        if issues:
            codes = ", ".join(sorted({issue.code for issue in issues}))
            raise ValueError("project timeline is not renderable: {}".format(codes))
        sequence = cls._find_sequence(project, sequence_id)
        referenced_ids = {
            clip.asset_id
            for track in sequence.tracks
            for clip in track.clips
        }
        project_assets = {asset.asset_id: asset for asset in project.assets}
        manifest = []
        for asset_id in sorted(referenced_ids):
            asset = project_assets.get(asset_id)
            if asset is None:
                raise ValueError("render sequence references an asset outside the project")
            if not asset.storage_provider or not asset.storage_key:
                raise ValueError("render sequence contains an asset without stored binary content")
            manifest.append(RenderAssetReference(
                asset_id=asset.asset_id,
                storage_provider=asset.storage_provider,
                storage_key=asset.storage_key,
                category=asset.category,
                checksum_sha256=asset.checksum_sha256,
                byte_size=asset.byte_size,
                mime_type=asset.mime_type,
            ))
        warnings = ()
        if any(
            track.track_type.value == "audio" and track.clips
            for track in sequence.tracks
        ):
            warnings = (cls.AUDIO_WARNING,)
        return RenderRequest(
            project_id=project.project_id,
            sequence=sequence,
            profile=profile,
            assets=tuple(manifest),
            warnings=warnings,
        )

    def submit(self, project, sequence_id: str, profile: RenderProfile) -> RenderJob:
        request = self.build_request(project, sequence_id, profile)
        handle = self.backend.submit(request, self.asset_reader)
        if not isinstance(handle, str) or not handle.strip():
            raise ValueError("render backend returned an invalid job handle")
        job = RenderJob(
            request_id=request.request_id,
            backend_id=self.backend.backend_id,
            backend_handle=handle,
            status=RenderJobStatus(RenderJobState.QUEUED),
        )
        self._requests[request.request_id] = request
        self._jobs[job.job_id] = job
        return job

    def get_job(self, job_id: str) -> RenderJob:
        try:
            return self._jobs[job_id]
        except KeyError as exc:
            raise ValueError("render job was not found") from exc

    def get_request(self, job_id: str) -> RenderRequest:
        job = self.get_job(job_id)
        return self._requests[job.request_id]

    @staticmethod
    def _validate_transition(previous: RenderJobStatus, current: RenderJobStatus):
        allowed = {
            RenderJobState.QUEUED: {RenderJobState.RUNNING, RenderJobState.CANCELLED},
            RenderJobState.RUNNING: {
                RenderJobState.SUCCEEDED,
                RenderJobState.FAILED,
                RenderJobState.CANCELLED,
            },
            RenderJobState.SUCCEEDED: set(),
            RenderJobState.FAILED: set(),
            RenderJobState.CANCELLED: set(),
        }
        if current.state == previous.state:
            pass
        elif current.state not in allowed[previous.state]:
            raise ValueError("render backend reported an invalid job state transition")
        if previous.progress is not None and current.progress is not None:
            if current.progress < previous.progress:
                raise ValueError("render backend progress must be monotonic")
        if previous.state in (
            RenderJobState.SUCCEEDED,
            RenderJobState.FAILED,
            RenderJobState.CANCELLED,
        ) and current != previous:
            raise ValueError("terminal render job status cannot change")

    def refresh(self, job_id: str) -> RenderJob:
        job = self.get_job(job_id)
        if job.status.state in (
            RenderJobState.SUCCEEDED,
            RenderJobState.FAILED,
            RenderJobState.CANCELLED,
        ):
            return job
        reported = self.backend.get_status(job.backend_handle)
        if not isinstance(reported, RenderJobStatus):
            raise TypeError("render backend get_status must return RenderJobStatus")
        reported = RenderJobStatus(
            state=reported.state,
            progress=reported.progress,
            diagnostic=self._safe_diagnostic(reported.diagnostic),
        )
        self._validate_transition(job.status, reported)
        updated = RenderJob(
            request_id=job.request_id,
            backend_id=job.backend_id,
            backend_handle=job.backend_handle,
            job_id=job.job_id,
            status=reported,
        )
        self._jobs[job_id] = updated
        return updated

    def cancel(self, job_id: str) -> RenderJob:
        job = self.get_job(job_id)
        if job.status.state in (
            RenderJobState.SUCCEEDED,
            RenderJobState.FAILED,
            RenderJobState.CANCELLED,
        ):
            return job
        self.backend.cancel(job.backend_handle)
        return self.refresh(job_id)

    def finalize(self, job_id: str, project, storage, creative_service) -> RenderResult:
        from .models import CreativeProject, MediaAssetCategory

        if not isinstance(project, CreativeProject):
            raise TypeError("project must be a CreativeProject instance")
        job = self.get_job(job_id)
        if job_id in self._results:
            return self._results[job_id]
        if job.status.state is not RenderJobState.SUCCEEDED:
            raise ValueError("only a successfully completed render can be finalized")
        request = self.get_request(job_id)
        if project.project_id != request.project_id:
            raise ValueError("render output must be registered in the originating project")
        output = self.backend.open_output(job.backend_handle)
        if not callable(getattr(output, "read", None)):
            raise TypeError("render backend output must be a readable binary stream")
        extension = request.profile.container.lower().lstrip(".")
        display_name = "{}-render.{}".format(request.sequence.name, extension)
        with output:
            asset = creative_service.import_asset(
                project,
                storage,
                output,
                display_name,
                MediaAssetCategory.VIDEO,
                mime_type="video/{}".format(extension),
            )
        warnings = request.warnings
        result = RenderResult(
            job_id=job_id,
            output_asset_id=asset.asset_id,
            warnings=warnings,
        )
        self._results[job_id] = result
        return result
