import io
import unittest

from idiot.creative import (
    EditSequence,
    MediaAssetCategory,
    RenderAssetReader,
    RenderAssetReference,
    RenderBackend,
    RenderJob,
    RenderJobState,
    RenderJobStatus,
    RenderProfile,
    RenderRequest,
    RenderResult,
    TimelineClip,
    TimelineTime,
    TimelineTrack,
)


class FakeAssetReader:
    def open(self, asset_id, storage_provider, storage_key):
        return io.BytesIO(b"input")


class FakeRenderBackend:
    backend_id = "test-renderer"

    def submit(self, request, asset_reader):
        return "backend-handle"

    def get_status(self, backend_handle):
        return RenderJobStatus(RenderJobState.RUNNING, progress=25)

    def cancel(self, backend_handle):
        return True

    def open_output(self, backend_handle):
        return io.BytesIO(b"rendered-output")


class RenderingContractTests(unittest.TestCase):
    def setUp(self):
        self.clip = TimelineClip(
            asset_id="asset-1",
            timeline_start=TimelineTime(0),
            source_in=TimelineTime(1, 2),
            source_out=TimelineTime(9, 2),
        )
        self.track = TimelineTrack(
            name="Video 1",
            track_type="video",
            clips=(self.clip,),
        )
        self.sequence = EditSequence(
            name="Main Cut",
            frame_rate_numerator=30000,
            frame_rate_denominator=1001,
            tracks=(self.track,),
        )
        self.asset = RenderAssetReference(
            asset_id="asset-1",
            storage_provider="local-filesystem",
            storage_key="opaque-key-1",
            category=MediaAssetCategory.VIDEO,
            checksum_sha256="A" * 64,
            byte_size=1024,
            mime_type="video/mp4",
        )
        self.profile = RenderProfile(
            container="mp4",
            video_codec="h264",
            width=1920,
            height=1080,
            frame_rate_numerator=60000,
            frame_rate_denominator=2002,
        )

    def test_profile_normalizes_optional_rational_frame_rate(self):
        self.assertEqual(self.profile.frame_rate_numerator, 30000)
        self.assertEqual(self.profile.frame_rate_denominator, 1001)
        default_rate = RenderProfile("mp4", "h264", 1280, 720)
        self.assertIsNone(default_rate.frame_rate_numerator)
        self.assertIsNone(default_rate.frame_rate_denominator)

    def test_profile_rejects_invalid_dimensions_and_partial_frame_rate(self):
        with self.assertRaises(ValueError):
            RenderProfile("mp4", "h264", 0, 1080)
        with self.assertRaises(ValueError):
            RenderProfile("mp4", "h264", 1920, 1080, 30, None)
        with self.assertRaises(ValueError):
            RenderProfile("mp4", "h264", 1920, 1080, 30, 0)

    def test_asset_manifest_normalizes_and_validates_metadata(self):
        self.assertEqual(self.asset.checksum_sha256, "a" * 64)
        self.assertEqual(self.asset.category, MediaAssetCategory.VIDEO)
        with self.assertRaises(ValueError):
            RenderAssetReference(
                asset_id="asset-1",
                storage_provider="local",
                storage_key="key",
                category="video",
                checksum_sha256="bad",
            )

    def test_render_request_requires_exact_unique_asset_manifest(self):
        request = RenderRequest(
            project_id="project-1",
            sequence=self.sequence,
            profile=self.profile,
            assets=(self.asset,),
            warnings=("Audio tracks are not included in this video-only render.",),
        )
        self.assertEqual(request.assets, (self.asset,))
        self.assertEqual(len(request.request_id), 36)
        with self.assertRaises(ValueError):
            RenderRequest(
                project_id="project-1",
                sequence=self.sequence,
                profile=self.profile,
                assets=(),
            )
        with self.assertRaises(ValueError):
            RenderRequest(
                project_id="project-1",
                sequence=self.sequence,
                profile=self.profile,
                assets=(self.asset, self.asset),
            )

    def test_job_status_bounds_progress_and_diagnostic(self):
        status = RenderJobStatus("running", progress=40, diagnostic="Encoding")
        self.assertEqual(status.state, RenderJobState.RUNNING)
        with self.assertRaises(ValueError):
            RenderJobStatus(RenderJobState.RUNNING, progress=101)
        with self.assertRaises(ValueError):
            RenderJobStatus(RenderJobState.FAILED, diagnostic="x" * 2049)

    def test_job_and_result_records_require_stable_references(self):
        job = RenderJob(
            request_id="request-1",
            backend_id="test-renderer",
            backend_handle="handle-1",
            status=RenderJobStatus(RenderJobState.QUEUED),
        )
        result = RenderResult(job_id=job.job_id, output_asset_id="output-asset")
        self.assertEqual(result.job_id, job.job_id)
        self.assertEqual(result.warnings, ())
        with self.assertRaises(ValueError):
            RenderResult(job_id="", output_asset_id="output-asset")

    def test_backend_and_asset_reader_protocols_are_structurally_checkable(self):
        reader = FakeAssetReader()
        backend = FakeRenderBackend()
        self.assertIsInstance(reader, RenderAssetReader)
        self.assertIsInstance(backend, RenderBackend)
        request = RenderRequest(
            project_id="project-1",
            sequence=self.sequence,
            profile=self.profile,
            assets=(self.asset,),
        )
        handle = backend.submit(request, reader)
        self.assertEqual(handle, "backend-handle")
        self.assertEqual(backend.get_status(handle).progress, 25)
        self.assertTrue(backend.cancel(handle))
        with backend.open_output(handle) as stream:
            self.assertEqual(stream.read(), b"rendered-output")


if __name__ == "__main__":
    unittest.main()
