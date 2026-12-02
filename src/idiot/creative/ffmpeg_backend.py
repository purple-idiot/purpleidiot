import os
import shutil
import subprocess
import tempfile
import threading
from decimal import Decimal, ROUND_HALF_UP
from fractions import Fraction
from uuid import uuid4

from .models import MediaAssetCategory, TimelineTrackType
from .rendering import RenderJobState, RenderJobStatus, RenderRequest


class _FFmpegJob:
    def __init__(self, request, temp_directory, output_path, log_path, command, duration):
        self.request = request
        self.temp_directory = temp_directory
        self.output_path = output_path
        self.log_path = log_path
        self.command = command
        self.duration = duration
        self.status = RenderJobStatus(RenderJobState.QUEUED)
        self.process = None
        self.cancel_event = threading.Event()
        self.finished_event = threading.Event()
        self.thread = None


class FFmpegRenderBackend:
    """Optional local FFmpeg adapter. FFmpeg is detected/configured at runtime."""

    backend_id = "ffmpeg-local"

    def __init__(self, executable=None, *, work_directory=None):
        resolved = executable or shutil.which("ffmpeg")
        if not resolved or not os.path.isfile(resolved):
            raise FileNotFoundError("FFmpeg executable was not found")
        if os.name != "nt" and not os.access(resolved, os.X_OK):
            raise PermissionError("FFmpeg executable is not executable")
        if work_directory is not None:
            os.makedirs(work_directory, exist_ok=True)
            if not os.path.isdir(work_directory):
                raise ValueError("work_directory must be a directory")
        self.executable = os.path.abspath(resolved)
        self.work_directory = (
            os.path.abspath(work_directory) if work_directory is not None else None
        )
        self._jobs = {}
        self._lock = threading.RLock()
        self._closed = False

    @classmethod
    def is_available(cls, executable=None):
        resolved = executable or shutil.which("ffmpeg")
        return bool(
            resolved
            and os.path.isfile(resolved)
            and (os.name == "nt" or os.access(resolved, os.X_OK))
        )

    @staticmethod
    def _seconds(value):
        decimal_value = (
            Decimal(value.numerator) / Decimal(value.denominator)
        ).quantize(Decimal("0.000000001"), rounding=ROUND_HALF_UP)
        return format(decimal_value, "f")

    @staticmethod
    def _frame_rate(request):
        numerator = request.profile.frame_rate_numerator
        denominator = request.profile.frame_rate_denominator
        if numerator is None:
            numerator = request.sequence.frame_rate_numerator
            denominator = request.sequence.frame_rate_denominator
        return "{}/{}".format(numerator, denominator)

    def _build_command(self, request, asset_reader, temp_directory):
        frame_rate = self._frame_rate(request)
        manifest = {asset.asset_id: asset for asset in request.assets}
        video_clips = [
            clip
            for track in request.sequence.tracks
            if track.track_type is TimelineTrackType.VIDEO
            for clip in track.clips
        ]
        if not video_clips:
            raise ValueError("FFmpeg video rendering requires at least one video clip")

        video_asset_ids = sorted({clip.asset_id for clip in video_clips})
        input_paths = {}
        for index, asset_id in enumerate(video_asset_ids):
            reference = manifest.get(asset_id)
            if reference is None or reference.category not in (
                MediaAssetCategory.IMAGE,
                MediaAssetCategory.VIDEO,
            ):
                raise ValueError("video clip has no compatible asset manifest entry")
            input_path = os.path.join(
                temp_directory.name, "source_{:04d}.bin".format(index)
            )
            with asset_reader.open(
                reference.asset_id,
                reference.storage_provider,
                reference.storage_key,
            ) as source, open(input_path, "wb") as destination:
                shutil.copyfileobj(source, destination)
            input_paths[asset_id] = input_path

        end_times = [
            Fraction(clip.timeline_start.numerator, clip.timeline_start.denominator)
            + Fraction(clip.source_out.numerator, clip.source_out.denominator)
            - Fraction(clip.source_in.numerator, clip.source_in.denominator)
            for clip in video_clips
        ]
        duration = max(end_times)
        if duration <= 0:
            raise ValueError("render sequence duration must be positive")

        profile = request.profile
        filters = [
            "color=c=black:s={}x{}:r={}:d={}[base]".format(
                profile.width,
                profile.height,
                frame_rate,
                self._seconds(duration),
            )
        ]
        input_indices = {}
        command = [
            self.executable,
            "-hide_banner",
            "-loglevel",
            "error",
            "-nostats",
            "-progress",
            "pipe:1",
        ]
        for index, asset_id in enumerate(video_asset_ids):
            reference = manifest[asset_id]
            input_indices[asset_id] = index
            if reference.category is MediaAssetCategory.IMAGE:
                command.extend(["-loop", "1", "-framerate", frame_rate])
            command.extend(["-i", input_paths[asset_id]])

        current_label = "base"
        clip_index = 0
        for track in request.sequence.tracks:
            if track.track_type is not TimelineTrackType.VIDEO:
                continue
            for clip in track.clips:
                input_index = input_indices[clip.asset_id]
                source_start = self._seconds(Fraction(
                    clip.source_in.numerator, clip.source_in.denominator
                ))
                source_end = self._seconds(Fraction(
                    clip.source_out.numerator, clip.source_out.denominator
                ))
                timeline_start = self._seconds(Fraction(
                    clip.timeline_start.numerator, clip.timeline_start.denominator
                ))
                clip_label = "clip{}".format(clip_index)
                output_label = "composite{}".format(clip_index)
                filters.append(
                    "[{}:v]trim=start={}:end={},"
                    "setpts=PTS-STARTPTS+{}/TB,"
                    "scale={}:{}:force_original_aspect_ratio=decrease,"
                    "pad={}:{}:(ow-iw)/2:(oh-ih)/2,"
                    "fps={},format=rgba[{}]".format(
                        input_index,
                        source_start,
                        source_end,
                        timeline_start,
                        profile.width,
                        profile.height,
                        profile.width,
                        profile.height,
                        frame_rate,
                        clip_label,
                    )
                )
                filters.append(
                    "[{}][{}]overlay=0:0:eof_action=pass:shortest=0[{}]".format(
                        current_label, clip_label, output_label
                    )
                )
                current_label = output_label
                clip_index += 1

        output_path = os.path.join(
            temp_directory.name, "rendered-output.{}".format(profile.container)
        )
        command.extend([
            "-filter_complex",
            ";".join(filters),
            "-map",
            "[{}]".format(current_label),
            "-an",
            "-c:v",
            profile.video_codec,
            "-pix_fmt",
            "yuv420p",
            "-r",
            frame_rate,
            "-t",
            self._seconds(duration),
            "-f",
            profile.container,
            "-y",
            output_path,
        ])
        return command, output_path, duration

    def submit(self, request: RenderRequest, asset_reader) -> str:
        if not isinstance(request, RenderRequest):
            raise TypeError("request must be a RenderRequest instance")
        if not callable(getattr(asset_reader, "open", None)):
            raise TypeError("asset_reader must expose open()")
        with self._lock:
            if self._closed:
                raise RuntimeError("FFmpeg backend is closed")

        temp_directory = tempfile.TemporaryDirectory(dir=self.work_directory)
        try:
            command, output_path, duration = self._build_command(
                request, asset_reader, temp_directory
            )
            handle = str(uuid4())
            log_path = os.path.join(temp_directory.name, "ffmpeg.stderr.log")
            job = _FFmpegJob(
                request, temp_directory, output_path, log_path, command, duration
            )
            thread = threading.Thread(
                target=self._run_job,
                args=(handle, job),
                name="purple-idiot-ffmpeg-{}".format(handle[:8]),
                daemon=True,
            )
            job.thread = thread
            with self._lock:
                if self._closed:
                    raise RuntimeError("FFmpeg backend is closed")
                self._jobs[handle] = job
            thread.start()
            return handle
        except Exception:
            temp_directory.cleanup()
            raise

    def _set_progress(self, job, progress):
        with self._lock:
            if job.status.state is not RenderJobState.RUNNING:
                return
            previous = job.status.progress or 0
            progress = max(previous, min(99, max(0, progress)))
            job.status = RenderJobStatus(
                RenderJobState.RUNNING,
                progress=progress,
            )

    def _run_job(self, handle, job):
        process = None
        return_code = None
        try:
            if job.cancel_event.is_set():
                with self._lock:
                    job.status = RenderJobStatus(RenderJobState.CANCELLED)
                return
            with self._lock:
                job.status = RenderJobStatus(RenderJobState.RUNNING, progress=0)
            with open(job.log_path, "w", encoding="utf-8") as error_log:
                process = subprocess.Popen(
                    job.command,
                    stdout=subprocess.PIPE,
                    stderr=error_log,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    bufsize=1,
                    shell=False,
                )
                with self._lock:
                    job.process = process
                if job.cancel_event.is_set():
                    process.terminate()
                if process.stdout is not None:
                    for line in process.stdout:
                        if line.startswith("out_time_ms="):
                            try:
                                elapsed = int(line.split("=", 1)[1].strip()) / 1000000.0
                                progress = int((elapsed / float(job.duration)) * 100)
                                self._set_progress(job, progress)
                            except (ValueError, ZeroDivisionError):
                                continue
                return_code = process.wait()
            with self._lock:
                if job.cancel_event.is_set():
                    job.status = RenderJobStatus(RenderJobState.CANCELLED)
                elif (
                    return_code == 0
                    and os.path.isfile(job.output_path)
                    and os.path.getsize(job.output_path) > 0
                ):
                    job.status = RenderJobStatus(
                        RenderJobState.SUCCEEDED,
                        progress=100,
                    )
                else:
                    job.status = RenderJobStatus(
                        RenderJobState.FAILED,
                        diagnostic="FFmpeg exited with code {}; inspect host-side logs.".format(
                            return_code
                        ),
                    )
        except Exception:
            with self._lock:
                job.status = (
                    RenderJobStatus(RenderJobState.CANCELLED)
                    if job.cancel_event.is_set()
                    else RenderJobStatus(
                        RenderJobState.FAILED,
                        diagnostic="FFmpeg backend execution failed; inspect host-side logs.",
                    )
                )
        finally:
            if process is not None and process.stdout is not None:
                process.stdout.close()
            job.finished_event.set()

    def get_status(self, backend_handle: str) -> RenderJobStatus:
        with self._lock:
            job = self._jobs.get(backend_handle)
            if job is None:
                raise KeyError("FFmpeg render handle was not found")
            return job.status

    def cancel(self, backend_handle: str) -> bool:
        with self._lock:
            job = self._jobs.get(backend_handle)
            if job is None:
                raise KeyError("FFmpeg render handle was not found")
            if job.status.state in (
                RenderJobState.SUCCEEDED,
                RenderJobState.FAILED,
                RenderJobState.CANCELLED,
            ):
                return False
            job.cancel_event.set()
            process = job.process
        if process is not None and process.poll() is None:
            try:
                process.terminate()
            except OSError:
                pass
        return True

    def open_output(self, backend_handle: str):
        with self._lock:
            job = self._jobs.get(backend_handle)
            if job is None:
                raise KeyError("FFmpeg render handle was not found")
            if job.status.state is not RenderJobState.SUCCEEDED:
                raise RuntimeError("render output is not ready")
            output_path = job.output_path
        return open(output_path, "rb")

    def wait(self, backend_handle: str, timeout=None) -> RenderJobStatus:
        with self._lock:
            job = self._jobs.get(backend_handle)
            if job is None:
                raise KeyError("FFmpeg render handle was not found")
        if not job.finished_event.wait(timeout):
            raise TimeoutError("FFmpeg render did not finish before timeout")
        return self.get_status(backend_handle)

    def close(self):
        with self._lock:
            if self._closed:
                return
            self._closed = True
            jobs = tuple(self._jobs.values())
        for job in jobs:
            if job.status.state not in (
                RenderJobState.SUCCEEDED,
                RenderJobState.FAILED,
                RenderJobState.CANCELLED,
            ):
                job.cancel_event.set()
                if job.process is not None and job.process.poll() is None:
                    try:
                        job.process.terminate()
                    except OSError:
                        pass
        for job in jobs:
            if job.thread is not None:
                job.thread.join(timeout=5)
            if job.process is not None and job.process.poll() is None:
                try:
                    job.process.kill()
                except OSError:
                    pass
            job.temp_directory.cleanup()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()
