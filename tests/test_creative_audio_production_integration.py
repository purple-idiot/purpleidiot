import io
import os
import stat
import sys
import tempfile
import unittest

from idiot.creative import (
    CreativeService,
    FFmpegRenderBackend,
    LocalFileSystemAssetStore,
    MediaAssetCategory,
    RenderCoordinator,
    RenderJobState,
    RenderProfile,
    TimelineTime,
)


class CreativeAudioProductionIntegrationTests(unittest.TestCase):
    def make_fake_ffmpeg(self, directory):
        path = os.path.join(directory, "fake-ffmpeg")
        script = """#!{python}
import sys
output = sys.argv[-1]
with open(output, "wb") as stream:
    stream.write(b"integrated-audiovisual-output")
with open(output + ".args", "w") as stream:
    stream.write("\\n".join(sys.argv[1:]))
print("out_time_ms=1000000", flush=True)
print("progress=end", flush=True)
""".format(python=sys.executable)
        with open(path, "w", encoding="utf-8") as stream:
            stream.write(script)
        os.chmod(path, os.stat(path).st_mode | stat.S_IXUSR)
        return path

    def test_project_assets_render_mix_and_register_output_end_to_end(self):
        with tempfile.TemporaryDirectory() as directory:
            storage = LocalFileSystemAssetStore(os.path.join(directory, "assets"))
            service = CreativeService()
            project = service.create_project("Audio production integration")
            video = service.import_asset(
                project,
                storage,
                io.BytesIO(b"source-video"),
                "Picture",
                "video",
                mime_type="video/mp4",
            )
            audio = service.import_asset(
                project,
                storage,
                io.BytesIO(b"source-audio"),
                "Dialogue",
                "audio",
                mime_type="audio/wav",
            )
            sequence = service.create_sequence(project, "Main", 24)
            video_track = service.add_timeline_track(
                project, sequence.sequence_id, "V1", "video"
            )
            audio_track = service.add_timeline_track(
                project, sequence.sequence_id, "A1", "audio"
            )
            service.insert_timeline_clip(
                project,
                sequence.sequence_id,
                video_track.track_id,
                video.asset_id,
                TimelineTime(0),
                TimelineTime(0),
                TimelineTime(3),
            )
            service.insert_timeline_clip(
                project,
                sequence.sequence_id,
                audio_track.track_id,
                audio.asset_id,
                TimelineTime(1, 2),
                TimelineTime(0),
                TimelineTime(3),
            )

            executable = self.make_fake_ffmpeg(directory)
            backend = FFmpegRenderBackend(
                executable,
                work_directory=os.path.join(directory, "render-work"),
            )
            coordinator = RenderCoordinator(
                {"ffmpeg-local": backend},
                {storage.provider_id: storage},
                creative_service=service,
            )
            try:
                job = coordinator.submit(
                    project,
                    sequence.sequence_id,
                    RenderProfile("mp4", "libx264", 1280, 720),
                    "ffmpeg-local",
                )
                request = coordinator.get_request(job.job_id)
                self.assertEqual(request.warnings, ())
                self.assertEqual(
                    {item.asset_id for item in request.assets},
                    {video.asset_id, audio.asset_id},
                )

                backend.wait(job.backend_handle, timeout=5)
                completed = coordinator.refresh(job.job_id)
                self.assertEqual(completed.status.state, RenderJobState.SUCCEEDED)

                result = coordinator.register_output(
                    project,
                    job.job_id,
                    storage,
                    "Final audiovisual master",
                    "video/mp4",
                )
                output = next(
                    item for item in project.assets
                    if item.asset_id == result.output_asset_id
                )
                self.assertEqual(output.category, MediaAssetCategory.VIDEO)
                self.assertEqual(output.mime_type, "video/mp4")
                with storage.open(output.storage_key) as stream:
                    self.assertEqual(stream.read(), b"integrated-audiovisual-output")

                record = backend._jobs[job.backend_handle]
                with open(record.output_path + ".args", encoding="utf-8") as stream:
                    arguments = stream.read()
                self.assertIn("amix=inputs=2", arguments)
                self.assertIn("-map", arguments.splitlines())
                self.assertIn("[audio_mix]", arguments.splitlines())
                self.assertIn("-c:a", arguments.splitlines())
                self.assertIn("aac", arguments.splitlines())
                self.assertNotIn("-an", arguments)
                self.assertEqual(len(project.assets), 3)
            finally:
                backend.close()


if __name__ == "__main__":
    unittest.main()
