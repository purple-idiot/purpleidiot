import io
import unittest

from idiot.creative import (
    CreativeService,
    LocalFileSystemAssetStore,
    MediaAssetCategory,
    RenderCoordinator,
    RenderJobState,
    RenderJobStatus,
    RenderProfile,
    TimelineTime,
    TimelineTrackType,
)


class Reader:
    def open(self, asset_id, storage_provider, storage_key):
        return io.BytesIO(b"source")


class Backend:
    backend_id = "fake"

    def __init__(self):
        self.states = [
            RenderJobStatus(RenderJobState.RUNNING, progress=20),
            RenderJobStatus(RenderJobState.RUNNING, progress=60),
            RenderJobStatus(RenderJobState.SUCCEEDED, progress=100),
        ]
        self.cancelled = False

    def submit(self, request, asset_reader):
        self.request = request
        return "handle"

    def get_status(self, backend_handle):
        return self.states.pop(0)

    def cancel(self, backend_handle):
        self.cancelled = True
        return True

    def open_output(self, backend_handle):
        return io.BytesIO(b"rendered-video")


class RenderCoordinatorTests(unittest.TestCase):
    def setUp(self):
        self.service = CreativeService()
        self.project = self.service.create_project("Test Film")
        self.asset = self.service.add_asset(
            self.project,
            "source.mp4",
            MediaAssetCategory.VIDEO,
            storage_provider="local",
            storage_key="source-key",
        )
        self.sequence = self.service.create_sequence(self.project, "Main Cut", 24)
        self.track = self.service.add_timeline_track(
            self.project, self.sequence.sequence_id, "Video", TimelineTrackType.VIDEO
        )
        self.service.insert_timeline_clip(
            self.project,
            self.sequence.sequence_id,
            self.track.track_id,
            self.asset.asset_id,
            TimelineTime(0),
            TimelineTime(0),
            TimelineTime(5),
        )
        self.backend = Backend()
        self.coordinator = RenderCoordinator(self.backend, Reader())
        self.profile = RenderProfile("mp4", "h264", 1280, 720)

    def test_submit_captures_immutable_request_and_audio_warning(self):
        job = self.coordinator.submit(
            self.project, self.sequence.sequence_id, self.profile
        )
        request = self.coordinator.get_request(job.job_id)
        self.assertEqual(job.status.state, RenderJobState.QUEUED)
        self.assertEqual(request.assets[0].asset_id, self.asset.asset_id)
        self.assertEqual(request.sequence.sequence_id, self.sequence.sequence_id)
        self.assertEqual(request.warnings, ())

    def test_refresh_enforces_monotonic_progress_and_terminal_state(self):
        job = self.coordinator.submit(
            self.project, self.sequence.sequence_id, self.profile
        )
        first = self.coordinator.refresh(job.job_id)
        second = self.coordinator.refresh(job.job_id)
        third = self.coordinator.refresh(job.job_id)
        self.assertEqual(first.status.progress, 20)
        self.assertEqual(second.status.progress, 60)
        self.assertEqual(third.status.state, RenderJobState.SUCCEEDED)
        self.assertIs(self.coordinator.refresh(job.job_id), third)

    def test_finalize_imports_output_as_new_video_asset_once(self):
        job = self.coordinator.submit(
            self.project, self.sequence.sequence_id, self.profile
        )
        self.coordinator.refresh(job.job_id)
        self.coordinator.refresh(job.job_id)
        self.coordinator.refresh(job.job_id)
        with __import__("tempfile").TemporaryDirectory() as root:
            storage = LocalFileSystemAssetStore(root)
            result = self.coordinator.finalize(
                job.job_id, self.project, storage, self.service
            )
            again = self.coordinator.finalize(
                job.job_id, self.project, storage, self.service
            )
            self.assertEqual(result, again)
            self.assertEqual(len(self.project.assets), 2)
            output = next(item for item in self.project.assets if item.asset_id == result.output_asset_id)
            self.assertEqual(output.category, MediaAssetCategory.VIDEO)
            with storage.open(output.storage_key) as stream:
                self.assertEqual(stream.read(), b"rendered-video")

    def test_finalize_rejects_running_job(self):
        job = self.coordinator.submit(
            self.project, self.sequence.sequence_id, self.profile
        )
        with __import__("tempfile").TemporaryDirectory() as root:
            storage = LocalFileSystemAssetStore(root)
            with self.assertRaises(ValueError):
                self.coordinator.finalize(
                    job.job_id, self.project, storage, self.service
                )

    def test_submit_rejects_missing_storage_reference(self):
        project = self.service.create_project("Unstored Source")
        asset = self.service.add_asset(
            project, "source.mp4", MediaAssetCategory.VIDEO
        )
        sequence = self.service.create_sequence(project, "Cut", 24)
        track = self.service.add_timeline_track(
            project, sequence.sequence_id, "Video", TimelineTrackType.VIDEO
        )
        self.service.insert_timeline_clip(
            project, sequence.sequence_id, track.track_id, asset.asset_id,
            TimelineTime(0), TimelineTime(0), TimelineTime(2),
        )
        with self.assertRaises(ValueError):
            self.coordinator.submit(project, sequence.sequence_id, self.profile)


if __name__ == "__main__":
    unittest.main()
