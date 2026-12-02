import io
import os
import tempfile
import unittest

from idiot import RenderLifecycleError, RenderSubmissionError
from idiot.creative import (
    CreativeService,
    LocalFileSystemAssetStore,
    RenderCoordinator,
    RenderJobState,
    RenderJobStatus,
    RenderProfile,
    TimelineTime,
)


class FakeRenderBackend:
    backend_id = "fake-renderer"
    supports_audio = True

    def __init__(self, statuses=()):
        self.statuses = list(statuses)
        self.current_status = RenderJobStatus(RenderJobState.QUEUED)
        self.request = None
        self.asset_reader = None
        self.cancelled = False
        self.submitted = 0
        self.status_reads = 0

    def submit(self, request, asset_reader):
        self.request = request
        self.asset_reader = asset_reader
        self.submitted += 1
        self.current_status = RenderJobStatus(RenderJobState.QUEUED)
        self.status_reads = 0
        return "fake-handle-{}".format(self.submitted)

    def get_status(self, backend_handle):
        if self.status_reads == 0:
            self.status_reads += 1
            return self.current_status
        if self.statuses:
            self.current_status = self.statuses.pop(0)
        return self.current_status

    def cancel(self, backend_handle):
        self.cancelled = True
        self.current_status = RenderJobStatus(RenderJobState.CANCELLED)
        return True

    def open_output(self, backend_handle):
        return io.BytesIO(b"rendered video output")


class RenderCoordinatorTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.storage = LocalFileSystemAssetStore(
            os.path.join(self.directory.name, "assets")
        )
        self.service = CreativeService()
        self.project = self.service.create_project("Render test")
        self.video_bytes = b"source video bytes"
        self.audio_bytes = b"source audio bytes"
        self.video = self.service.import_asset(
            self.project,
            self.storage,
            io.BytesIO(self.video_bytes),
            "Source video",
            "video",
            mime_type="video/mp4",
        )
        self.audio = self.service.import_asset(
            self.project,
            self.storage,
            io.BytesIO(self.audio_bytes),
            "Source audio",
            "audio",
            mime_type="audio/wav",
        )
        self.sequence = self.service.create_sequence(
            self.project, "Main cut", 30000, 1001
        )
        self.video_track = self.service.add_timeline_track(
            self.project, self.sequence.sequence_id, "Video 1", "video"
        )
        self.audio_track = self.service.add_timeline_track(
            self.project, self.sequence.sequence_id, "Audio 1", "audio"
        )
        self.service.insert_timeline_clip(
            self.project,
            self.sequence.sequence_id,
            self.video_track.track_id,
            self.video.asset_id,
            TimelineTime(0),
            TimelineTime(0),
            TimelineTime(3),
        )
        self.service.insert_timeline_clip(
            self.project,
            self.sequence.sequence_id,
            self.audio_track.track_id,
            self.audio.asset_id,
            TimelineTime(0),
            TimelineTime(0),
            TimelineTime(3),
        )
        self.backend = FakeRenderBackend()
        self.coordinator = RenderCoordinator(
            {"fake-renderer": self.backend},
            {self.storage.provider_id: self.storage},
            creative_service=self.service,
        )
        self.profile = RenderProfile("mp4", "h264", 1920, 1080)

    def tearDown(self):
        self.directory.cleanup()

    def submit(self):
        return self.coordinator.submit(
            self.project,
            self.sequence.sequence_id,
            self.profile,
            "fake-renderer",
        )

    def test_submit_captures_exact_assets_for_audiovisual_render(self):
        job = self.submit()
        request = self.coordinator.get_request(job.job_id)
        self.assertEqual(job.status.state, RenderJobState.QUEUED)
        self.assertEqual(
            {asset.asset_id for asset in request.assets},
            {self.video.asset_id, self.audio.asset_id},
        )
        self.assertEqual(request.warnings, ())
        self.assertEqual(request.profile.audio_codec, "aac")
        with self.backend.asset_reader.open(
            self.audio.asset_id,
            self.audio.storage_provider,
            self.audio.storage_key,
        ) as stream:
            self.assertEqual(stream.read(), self.audio_bytes)

    def test_explicit_video_only_profile_reports_audio_omission(self):
        self.profile = RenderProfile("mp4", "h264", 1920, 1080, audio_codec=None)
        job = self.submit()
        request = self.coordinator.get_request(job.job_id)
        self.assertEqual(len(request.warnings), 1)
        self.assertIn(self.audio_track.track_id, request.warnings[0])


    def test_backend_without_audio_capability_reports_audio_omission(self):
        self.backend.supports_audio = False
        job = self.submit()
        request = self.coordinator.get_request(job.job_id)
        self.assertEqual(len(request.warnings), 1)
        self.assertIn(self.audio_track.track_id, request.warnings[0])

    def test_asset_reader_rejects_references_outside_request_manifest(self):
        self.submit()
        with self.assertRaises(RenderLifecycleError):
            self.backend.asset_reader.open(
                "not-in-manifest",
                self.video.storage_provider,
                self.video.storage_key,
            )
        with self.assertRaises(RenderLifecycleError):
            self.backend.asset_reader.open(
                self.video.asset_id,
                self.video.storage_provider,
                "different-key",
            )

    def test_job_state_progression_and_output_registration_are_idempotent(self):
        self.backend.statuses = [
            RenderJobStatus(RenderJobState.RUNNING, progress=20),
            RenderJobStatus(RenderJobState.RUNNING, progress=75),
            RenderJobStatus(RenderJobState.SUCCEEDED, progress=100),
        ]
        job = self.submit()
        self.assertEqual(
            self.coordinator.refresh(job.job_id).status.progress, 20
        )
        self.assertEqual(
            self.coordinator.refresh(job.job_id).status.progress, 75
        )
        completed = self.coordinator.refresh(job.job_id)
        self.assertEqual(completed.status.state, RenderJobState.SUCCEEDED)
        result = self.coordinator.register_output(
            self.project,
            job.job_id,
            self.storage,
            "Main cut render",
            "video/mp4",
        )
        self.assertEqual(result.warnings, self.coordinator.get_request(job.job_id).warnings)
        output = next(
            asset for asset in self.project.assets
            if asset.asset_id == result.output_asset_id
        )
        self.assertEqual(output.category.value, "video")
        with self.coordinator.open_output(job.job_id) as stream:
            self.assertEqual(stream.read(), b"rendered video output")
        count = len(self.project.assets)
        self.assertEqual(
            self.coordinator.register_output(
                self.project, job.job_id, self.storage, "Ignored duplicate", "video/mp4"
            ),
            result,
        )
        self.assertEqual(len(self.project.assets), count)

    def test_output_is_unavailable_before_success(self):
        job = self.submit()
        with self.assertRaises(RenderLifecycleError):
            self.coordinator.open_output(job.job_id)
        with self.assertRaises(RenderLifecycleError):
            self.coordinator.register_output(
                self.project, job.job_id, self.storage, "Early", "video/mp4"
            )

    def test_cancel_is_cooperative_and_terminal_jobs_cannot_be_cancelled_again(self):
        job = self.submit()
        self.assertTrue(self.coordinator.cancel(job.job_id))
        self.assertTrue(self.backend.cancelled)
        self.assertEqual(
            self.coordinator.refresh(job.job_id).status.state,
            RenderJobState.CANCELLED,
        )
        self.assertFalse(self.coordinator.cancel(job.job_id))

    def test_invalid_state_transition_and_progress_regression_are_rejected(self):
        self.backend.statuses = [
            RenderJobStatus(RenderJobState.RUNNING, progress=60),
            RenderJobStatus(RenderJobState.SUCCEEDED, progress=100),
            RenderJobStatus(RenderJobState.RUNNING, progress=100),
        ]
        job = self.submit()
        self.coordinator.refresh(job.job_id)
        self.assertEqual(
            self.coordinator.refresh(job.job_id).status.state,
            RenderJobState.SUCCEEDED,
        )
        with self.assertRaises(RenderLifecycleError):
            self.coordinator.refresh(job.job_id)

        self.backend.statuses = [
            RenderJobStatus(RenderJobState.RUNNING, progress=60),
            RenderJobStatus(RenderJobState.RUNNING, progress=50),
        ]
        second = self.submit()
        self.coordinator.refresh(second.job_id)
        with self.assertRaises(RenderLifecycleError):
            self.coordinator.refresh(second.job_id)


    def test_asset_snapshot_survives_later_asset_replacement(self):
        job = self.submit()
        captured = next(
            asset for asset in self.coordinator.get_request(job.job_id).assets
            if asset.asset_id == self.video.asset_id
        )
        updated, previous = self.service.replace_asset_content(
            self.project,
            self.storage,
            self.video.asset_id,
            io.BytesIO(b"replacement video bytes"),
        )
        self.assertNotEqual(updated.storage_key, previous.storage_key)
        with self.backend.asset_reader.open(
            captured.asset_id,
            captured.storage_provider,
            captured.storage_key,
        ) as stream:
            self.assertEqual(stream.read(), self.video_bytes)

    def test_audio_only_sequence_is_not_submitted_to_video_renderer(self):
        sequence = self.service.create_sequence(self.project, "Audio only", 24)
        track = self.service.add_timeline_track(
            self.project, sequence.sequence_id, "Audio 1", "audio"
        )
        self.service.insert_timeline_clip(
            self.project,
            sequence.sequence_id,
            track.track_id,
            self.audio.asset_id,
            TimelineTime(0),
            TimelineTime(0),
            TimelineTime(2),
        )
        with self.assertRaises(RenderSubmissionError):
            self.coordinator.submit(
                self.project,
                sequence.sequence_id,
                self.profile,
                "fake-renderer",
            )
        self.assertEqual(self.backend.submitted, 0)

    def test_submit_rejects_missing_source_storage_before_backend_call(self):
        self.storage.delete(self.video.storage_key)
        with self.assertRaises(RenderSubmissionError):
            self.submit()
        self.assertEqual(self.backend.submitted, 0)

    def test_submit_rejects_invalid_selected_timeline_with_diagnostics(self):
        object.__setattr__(self.project.sequences[0], "frame_rate_numerator", 0)
        with self.assertRaises(RenderSubmissionError) as context:
            self.submit()
        self.assertTrue(context.exception.issues)
        self.assertEqual(self.backend.submitted, 0)


    def test_backend_diagnostics_are_redacted_before_exposure(self):
        self.backend.statuses = [
            RenderJobStatus(
                RenderJobState.RUNNING,
                progress=10,
                diagnostic=(
                    "Bearer abc123 password=hunter2 /var/tmp/render.mp4 "
                    "C:\\Users\\private\\render.mp4 https://user:pass@example.test/path"
                ),
            )
        ]
        job = self.submit()
        diagnostic = self.coordinator.refresh(job.job_id).status.diagnostic
        self.assertIn("[redacted]", diagnostic)
        self.assertIn("[path]", diagnostic)
        self.assertIn("[url]", diagnostic)
        for secret in ("abc123", "hunter2", "/var/tmp", "C:\\Users", "user:pass"):
            self.assertNotIn(secret, diagnostic)

    def test_register_output_rejects_non_project_input(self):
        self.backend.statuses = [
            RenderJobStatus(RenderJobState.RUNNING, progress=10),
            RenderJobStatus(RenderJobState.SUCCEEDED, progress=100),
        ]
        job = self.submit()
        self.coordinator.refresh(job.job_id)
        self.coordinator.refresh(job.job_id)
        with self.assertRaises(TypeError):
            self.coordinator.register_output(
                object(), job.job_id, self.storage, "Bad", "video/mp4"
            )

    def test_output_must_be_registered_in_originating_project(self):
        self.backend.statuses = [
            RenderJobStatus(RenderJobState.RUNNING, progress=10),
            RenderJobStatus(RenderJobState.SUCCEEDED, progress=100),
        ]
        job = self.submit()
        self.coordinator.refresh(job.job_id)
        self.coordinator.refresh(job.job_id)
        other_project = self.service.create_project("Different project")
        with self.assertRaises(RenderLifecycleError):
            self.coordinator.register_output(
                other_project, job.job_id, self.storage, "Wrong project", "video/mp4"
            )


if __name__ == "__main__":
    unittest.main()
