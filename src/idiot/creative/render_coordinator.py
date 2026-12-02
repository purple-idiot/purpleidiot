import re
from threading import RLock

from ..exceptions import (
    RenderJobNotFoundError,
    RenderLifecycleError,
    RenderSubmissionError,
)
from .models import CreativeProject, EditSequence, MediaAsset
from .rendering import (
    RenderAssetReference,
    RenderJob,
    RenderJobState,
    RenderJobStatus,
    RenderProfile,
    RenderRequest,
    RenderResult,
)
from .service import CreativeService
from .timeline_validation import validate_timeline





def _safe_render_diagnostic(value):
    """Bound diagnostics and redact secrets, URLs, and machine-local paths."""
    if value is None or not isinstance(value, str):
        return None
    message = " ".join(value.split())
    message = re.sub(r"(?i)https?://\S+", "[url]", message)
    message = re.sub(
        r"(?i)(authorization\s*[:=]\s*bearer|bearer)\s+[^\s,;]+",
        r"\1 [redacted]",
        message,
    )
    message = re.sub(
        r"(?i)(api[_-]?key|token|password|secret)(\s*[=:]\s*)[^\s,;]+",
        r"\1\2[redacted]",
        message,
    )
    message = re.sub(r"(?<!\w)[A-Za-z]:\\[^\s]+", "[path]", message)
    message = re.sub(r"(?<!\w)/(?:[^/\s]+/)*[^/\s]+", "[path]", message)
    return message[:2048] or None

class StorageAssetReader:
    """Resolve captured asset references through registered storage providers."""

    def __init__(self, storage_providers, asset_manifest):
        self._storage_providers = dict(storage_providers)
        self._asset_manifest = {
            asset.asset_id: asset for asset in asset_manifest
        }

    def open(self, asset_id, storage_provider, storage_key):
        reference = self._asset_manifest.get(asset_id)
        if (
            reference is None
            or reference.storage_provider != storage_provider
            or reference.storage_key != storage_key
        ):
            raise RenderLifecycleError(
                "renderer requested an asset outside its immutable manifest"
            )
        provider = self._storage_providers.get(storage_provider)
        if provider is None:
            raise RenderLifecycleError(
                "render input storage provider is not registered"
            )
        return provider.open(storage_key)


class RenderCoordinator:
    """In-memory coordinator for optional asynchronous render backends.

    The caller polls refresh(); no worker threads or background scheduler are
    created by this class. Job persistence remains the host's responsibility.
    """

    _TERMINAL_STATES = {
        RenderJobState.SUCCEEDED,
        RenderJobState.FAILED,
        RenderJobState.CANCELLED,
    }

    def __init__(
        self,
        backends,
        storage_providers,
        *,
        creative_service=None,
    ):
        self._backends = dict(backends)
        self._storage_providers = dict(storage_providers)
        for backend_id, backend in self._backends.items():
            if (
                not isinstance(backend_id, str)
                or not backend_id.strip()
                or getattr(backend, "backend_id", None) != backend_id
                or any(
                    not callable(getattr(backend, method, None))
                    for method in ("submit", "get_status", "cancel", "open_output")
                )
            ):
                raise ValueError("backend registry entries must implement the render backend contract")
        for provider_id, provider in self._storage_providers.items():
            if (
                not isinstance(provider_id, str)
                or not provider_id.strip()
                or getattr(provider, "provider_id", None) != provider_id
                or any(
                    not callable(getattr(provider, method, None))
                    for method in ("exists", "open")
                )
            ):
                raise ValueError("storage registry entries must expose matching IDs and read methods")
        self._creative_service = creative_service or CreativeService()
        self._jobs = {}
        self._requests = {}
        self._backends_by_job = {}
        self._readers = {}
        self._results = {}
        self._lock = RLock()

    def _get_job_record(self, job_id):
        with self._lock:
            job = self._jobs.get(job_id)
        if job is None:
            raise RenderJobNotFoundError("render job was not found")
        return job

    def get_job(self, job_id):
        return self._get_job_record(job_id)

    def get_request(self, job_id):
        self._get_job_record(job_id)
        with self._lock:
            return self._requests[job_id]

    def get_result(self, job_id):
        self._get_job_record(job_id)
        with self._lock:
            return self._results.get(job_id)

    def submit(
        self,
        project: CreativeProject,
        sequence_id: str,
        profile: RenderProfile,
        backend_id: str,
    ) -> RenderJob:
        if not isinstance(project, CreativeProject):
            raise TypeError("project must be a CreativeProject instance")
        if not isinstance(profile, RenderProfile):
            raise TypeError("profile must be a RenderProfile instance")
        backend = self._backends.get(backend_id)
        if backend is None:
            raise RenderSubmissionError("render backend is not registered")

        sequence = next(
            (
                item for item in project.sequences
                if isinstance(item, EditSequence) and item.sequence_id == sequence_id
            ),
            None,
        )
        if sequence is None:
            raise RenderSubmissionError("edit sequence was not found")
        all_issues = validate_timeline(project)
        issues = tuple(
            issue for issue in all_issues
            if issue.sequence_id == sequence_id or issue.sequence_id is None
        )
        if issues:
            raise RenderSubmissionError(
                "selected edit sequence failed validation", issues=issues
            )

        video_clip_count = sum(
            len(track.clips)
            for track in sequence.tracks
            if track.track_type.value == "video"
        )
        if video_clip_count == 0:
            raise RenderSubmissionError(
                "video-only rendering requires at least one video clip"
            )
        referenced_ids = {
            clip.asset_id
            for track in sequence.tracks
            for clip in track.clips
        }
        assets = []
        for asset_id in sorted(referenced_ids):
            asset = next(
                (item for item in project.assets if item.asset_id == asset_id),
                None,
            )
            if not isinstance(asset, MediaAsset):
                raise RenderSubmissionError(
                    "render sequence references a missing project asset"
                )
            if asset.storage_provider is None or asset.storage_key is None:
                raise RenderSubmissionError(
                    "render source asset has no stored binary object"
                )
            provider = self._storage_providers.get(asset.storage_provider)
            if provider is None:
                raise RenderSubmissionError(
                    "source asset storage provider is not registered"
                )
            try:
                if not provider.exists(asset.storage_key):
                    raise RenderSubmissionError(
                        "render source asset binary object is missing"
                    )
            except RenderSubmissionError:
                raise
            except Exception as exc:
                raise RenderSubmissionError(
                    "unable to verify render source asset"
                ) from exc
            assets.append(RenderAssetReference(
                asset_id=asset.asset_id,
                storage_provider=asset.storage_provider,
                storage_key=asset.storage_key,
                category=asset.category,
                checksum_sha256=asset.checksum_sha256,
                byte_size=asset.byte_size,
                mime_type=asset.mime_type,
            ))

        audio_track_ids = tuple(
            track.track_id
            for track in sequence.tracks
            if track.track_type.value == "audio" and track.clips
        )
        warnings = tuple(
            "Audio track {} is preserved in the timeline but omitted from this video-only render.".format(track_id)
            for track_id in audio_track_ids
        ) if profile.audio_codec is None or not getattr(backend, "supports_audio", False) else ()
        request = RenderRequest(
            project_id=project.project_id,
            sequence=sequence,
            profile=profile,
            assets=tuple(assets),
            warnings=warnings,
        )
        reader = StorageAssetReader(self._storage_providers, request.assets)
        try:
            backend_handle = backend.submit(request, reader)
        except Exception as exc:
            raise RenderSubmissionError("render backend rejected the request") from exc
        if not isinstance(backend_handle, str) or not backend_handle.strip():
            raise RenderSubmissionError("render backend returned an invalid handle")
        try:
            initial_status = backend.get_status(backend_handle)
            if not isinstance(initial_status, RenderJobStatus):
                raise TypeError("backend returned an invalid initial render status")
        except Exception as exc:
            try:
                backend.cancel(backend_handle)
            except Exception:
                pass
            raise RenderSubmissionError(
                "unable to initialize render job status"
            ) from exc

        job = RenderJob(
            request_id=request.request_id,
            backend_id=backend_id,
            backend_handle=backend_handle,
            status=initial_status,
        )
        with self._lock:
            self._jobs[job.job_id] = job
            self._requests[job.job_id] = request
            self._backends_by_job[job.job_id] = backend
            self._readers[job.job_id] = reader
        return job

    def refresh(self, job_id):
        job = self._get_job_record(job_id)
        with self._lock:
            backend = self._backends_by_job[job_id]
        try:
            status = backend.get_status(job.backend_handle)
        except Exception as exc:
            raise RenderLifecycleError("unable to retrieve render job status") from exc
        if not isinstance(status, RenderJobStatus):
            raise RenderLifecycleError("render backend returned an invalid job status")
        status = RenderJobStatus(
            state=status.state,
            progress=status.progress,
            diagnostic=_safe_render_diagnostic(status.diagnostic),
        )

        allowed = {
            RenderJobState.QUEUED: {
                RenderJobState.QUEUED,
                RenderJobState.RUNNING,
                RenderJobState.SUCCEEDED,
                RenderJobState.FAILED,
                RenderJobState.CANCELLED,
            },
            RenderJobState.RUNNING: {
                RenderJobState.RUNNING,
                RenderJobState.SUCCEEDED,
                RenderJobState.FAILED,
                RenderJobState.CANCELLED,
            },
            RenderJobState.SUCCEEDED: {RenderJobState.SUCCEEDED},
            RenderJobState.FAILED: {RenderJobState.FAILED},
            RenderJobState.CANCELLED: {RenderJobState.CANCELLED},
        }
        with self._lock:
            current = self._jobs[job_id]
            current_state = current.status.state
            next_state = status.state
            if next_state not in allowed[current_state]:
                raise RenderLifecycleError(
                    "render backend reported an invalid state transition"
                )
            previous_progress = current.status.progress
            next_progress = status.progress
            if (
                previous_progress is not None
                and next_progress is not None
                and next_progress < previous_progress
            ):
                raise RenderLifecycleError("render progress must be monotonic")
            if next_progress is None and previous_progress is not None:
                status = RenderJobStatus(
                    state=status.state,
                    progress=previous_progress,
                    diagnostic=status.diagnostic,
                )
            updated = RenderJob(
                job_id=current.job_id,
                request_id=current.request_id,
                backend_id=current.backend_id,
                backend_handle=current.backend_handle,
                status=status,
            )
            self._jobs[job_id] = updated
        return updated

    def cancel(self, job_id):
        job = self._get_job_record(job_id)
        if job.status.state in self._TERMINAL_STATES:
            return False
        with self._lock:
            backend = self._backends_by_job[job_id]
        try:
            return bool(backend.cancel(job.backend_handle))
        except Exception as exc:
            raise RenderLifecycleError("render cancellation request failed") from exc

    def open_output(self, job_id):
        job = self._get_job_record(job_id)
        if job.status.state is not RenderJobState.SUCCEEDED:
            raise RenderLifecycleError(
                "render output is available only after successful completion"
            )
        with self._lock:
            backend = self._backends_by_job[job_id]
        try:
            return backend.open_output(job.backend_handle)
        except Exception as exc:
            raise RenderLifecycleError("unable to open completed render output") from exc

    def register_output(
        self,
        project: CreativeProject,
        job_id: str,
        output_storage,
        display_name: str,
        mime_type: str,
    ) -> RenderResult:
        if not isinstance(project, CreativeProject):
            raise TypeError("project must be a CreativeProject instance")
        job = self._get_job_record(job_id)
        if job.status.state is not RenderJobState.SUCCEEDED:
            raise RenderLifecycleError(
                "render output can be registered only after successful completion"
            )
        request = self.get_request(job_id)
        if project.project_id != request.project_id:
            raise RenderLifecycleError(
                "render output must be registered in the originating project"
            )
        with self._lock:
            existing = self._results.get(job_id)
            if existing is not None:
                return existing
            try:
                output_stream = self.open_output(job_id)
                with output_stream:
                    asset = self._creative_service.import_asset(
                        project,
                        output_storage,
                        output_stream,
                        display_name,
                        "video",
                        mime_type=mime_type,
                        tags=("render-output",),
                    )
            except Exception as exc:
                raise RenderLifecycleError("unable to register render output asset") from exc
            result = RenderResult(
                job_id=job_id,
                output_asset_id=asset.asset_id,
                warnings=request.warnings,
            )
            self._results[job_id] = result
            return result
