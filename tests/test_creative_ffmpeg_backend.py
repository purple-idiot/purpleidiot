import io
import os
import stat
import sys
import tempfile
import time
import unittest

from idiot.creative import (
    EditSequence,
    FFmpegRenderBackend,
    MediaAssetCategory,
    RenderAssetReference,
    RenderJobState,
    RenderProfile,
    RenderRequest,
    TimelineClip,
    TimelineTime,
    TimelineTrack,
)


class FakeAssetReader:
    def open(self, asset_id, storage_provider, storage_key):
        return io.BytesIO(b"fake source media")


class FFmpegBackendTests(unittest.TestCase):
    def make_request(self, category=MediaAssetCategory.VIDEO):
        clip = TimelineClip(
            asset_id="asset-1",
            timeline_start=TimelineTime(0),
            source_in=TimelineTime(1, 2),
            source_out=TimelineTime(5, 2),
        )
        track = TimelineTrack(
            name="Video 1",
            track_type="video",
            clips=(clip,),
        )
        sequence = EditSequence(
            name="Sequence",
            frame_rate_numerator=30000,
            frame_rate_denominator=1001,
            tracks=(track,),
        )
        asset = RenderAssetReference(
            asset_id="asset-1",
            storage_provider="test-storage",
            storage_key="opaque-key",
            category=category,
        )
        return RenderRequest(
            project_id="project-1",
            sequence=sequence,
            profile=RenderProfile("mp4", "libx264", 1280, 720),
            assets=(asset,),
        )

    def make_executable(self, directory, exit_code=0, sleep_seconds=0):
        path = os.path.join(directory, "fake-ffmpeg")
        script = """#!{python}
import sys
import time
output = sys.argv[-1]
with open(output, "wb") as stream:
    stream.write(b"fake-rendered-video")
with open(output + ".args", "w") as stream:
    stream.write("\\n".join(sys.argv[1:]))
print("out_time_ms=500000", flush=True)
print("progress=continue", flush=True)
print("out_time_ms=1000000", flush=True)
print("progress=end", flush=True)
time.sleep({sleep_seconds})
sys.exit({exit_code})
""".format(python=sys.executable, exit_code=exit_code, sleep_seconds=sleep_seconds)
        with open(path, "w", encoding="utf-8") as stream:
            stream.write(script)
        os.chmod(path, os.stat(path).st_mode | stat.S_IXUSR)
        return path


    def make_audiovisual_request(self, audio_codec="aac"):
        video_clip = TimelineClip(
            asset_id="video-1",
            timeline_start=TimelineTime(0),
            source_in=TimelineTime(1, 2),
            source_out=TimelineTime(5, 2),
        )
        audio_clip = TimelineClip(
            asset_id="audio-1",
            timeline_start=TimelineTime(1, 2),
            source_in=TimelineTime(1, 4),
            source_out=TimelineTime(2),
            gain_db=-6,
            pan=-0.5,
            fade_in=TimelineTime(1, 4),
            fade_out=TimelineTime(1, 2),
        )
        sequence = EditSequence(
            name="Audiovisual sequence",
            frame_rate_numerator=24,
            tracks=(
                TimelineTrack(name="V1", track_type="video", clips=(video_clip,)),
                TimelineTrack(
                    name="A1",
                    track_type="audio",
                    clips=(audio_clip,),
                    gain_db=-3,
                    pan=0.25,
                ),
            ),
        )
        assets = (
            RenderAssetReference(
                asset_id="video-1",
                storage_provider="test-storage",
                storage_key="video-key",
                category=MediaAssetCategory.VIDEO,
            ),
            RenderAssetReference(
                asset_id="audio-1",
                storage_provider="test-storage",
                storage_key="audio-key",
                category=MediaAssetCategory.AUDIO,
            ),
        )
        profile = RenderProfile(
            "mp4", "libx264", 1280, 720, audio_codec=audio_codec
        )
        return RenderRequest(
            project_id="project-1",
            sequence=sequence,
            profile=profile,
            assets=assets,
        )

    def test_audio_tracks_are_mixed_and_mapped_to_audiovisual_output(self):
        with tempfile.TemporaryDirectory() as directory:
            executable = self.make_executable(directory)
            backend = FFmpegRenderBackend(executable)
            try:
                handle = backend.submit(
                    self.make_audiovisual_request(), FakeAssetReader()
                )
                self.assertEqual(
                    backend.wait(handle, timeout=5).state,
                    RenderJobState.SUCCEEDED,
                )
                record = backend._jobs[handle]
                with open(record.output_path + ".args", encoding="utf-8") as stream:
                    args = stream.read()
                self.assertIn("audio_source_0000.bin", args)
                self.assertIn("amix=inputs=2:duration=longest", args)
                self.assertIn("volume=-9dB", args)
                self.assertIn("pan=stereo|c0=1*c0|c1=0.75*c1", args)
                self.assertIn("afade=t=in:st=0:d=0.250000000000", args)
                self.assertIn("afade=t=out:st=1.250000000000:d=0.500000000000", args)
                self.assertIn("-map\n[audio_mix]", args)
                self.assertIn("-c:a\naac", args)
                self.assertIn("-ar\n48000\n-ac\n2", args)
                self.assertNotIn("-an", args)
                self.assertIn("atrim=duration=2", args)
            finally:
                backend.close()

    def test_render_profile_validates_audio_output_settings(self):
        with self.assertRaises(ValueError):
            RenderProfile("mp4", "libx264", 1280, 720, audio_sample_rate=32000)
        with self.assertRaises(ValueError):
            RenderProfile("mp4", "libx264", 1280, 720, audio_channels=1)
        with self.assertRaises(ValueError):
            RenderProfile("mp4", "libx264", 1280, 720, audio_codec=" ")

    def test_video_only_profile_explicitly_omits_audio_tracks(self):
        with tempfile.TemporaryDirectory() as directory:
            executable = self.make_executable(directory)
            backend = FFmpegRenderBackend(executable)
            try:
                handle = backend.submit(
                    self.make_audiovisual_request(audio_codec=None),
                    FakeAssetReader(),
                )
                self.assertEqual(
                    backend.wait(handle, timeout=5).state,
                    RenderJobState.SUCCEEDED,
                )
                record = backend._jobs[handle]
                with open(record.output_path + ".args", encoding="utf-8") as stream:
                    args = stream.read()
                self.assertIn("-an", args)
                self.assertNotIn("audio_source_0000.bin", args)
            finally:
                backend.close()

    def make_audiovisual_request(self, audio_codec="aac"):
        video_clip = TimelineClip(
            asset_id="video-1",
            timeline_start=TimelineTime(0),
            source_in=TimelineTime(1, 2),
            source_out=TimelineTime(5, 2),
        )
        audio_clip = TimelineClip(
            asset_id="audio-1",
            timeline_start=TimelineTime(1, 2),
            source_in=TimelineTime(1, 4),
            source_out=TimelineTime(2),
            gain_db=-6,
            pan=-0.5,
            fade_in=TimelineTime(1, 4),
            fade_out=TimelineTime(1, 2),
        )
        sequence = EditSequence(
            name="Audiovisual sequence",
            frame_rate_numerator=24,
            tracks=(
                TimelineTrack(name="V1", track_type="video", clips=(video_clip,)),
                TimelineTrack(
                    name="A1",
                    track_type="audio",
                    clips=(audio_clip,),
                    gain_db=-3,
                    pan=0.25,
                ),
            ),
        )
        assets = (
            RenderAssetReference(
                asset_id="video-1",
                storage_provider="test-storage",
                storage_key="video-key",
                category=MediaAssetCategory.VIDEO,
            ),
            RenderAssetReference(
                asset_id="audio-1",
                storage_provider="test-storage",
                storage_key="audio-key",
                category=MediaAssetCategory.AUDIO,
            ),
        )
        profile = RenderProfile(
            "mp4", "libx264", 1280, 720, audio_codec=audio_codec
        )
        return RenderRequest(
            project_id="project-1",
            sequence=sequence,
            profile=profile,
            assets=assets,
        )

    def test_audio_tracks_are_mixed_and_mapped_to_audiovisual_output(self):
        with tempfile.TemporaryDirectory() as directory:
            executable = self.make_executable(directory)
            backend = FFmpegRenderBackend(executable)
            try:
                handle = backend.submit(
                    self.make_audiovisual_request(), FakeAssetReader()
                )
                self.assertEqual(
                    backend.wait(handle, timeout=5).state,
                    RenderJobState.SUCCEEDED,
                )
                record = backend._jobs[handle]
                with open(record.output_path + ".args", encoding="utf-8") as stream:
                    args = stream.read()
                self.assertIn("audio_source_0000.bin", args)
                self.assertIn("amix=inputs=2:duration=longest", args)
                self.assertIn("volume=-9dB", args)
                self.assertIn("pan=stereo|c0=1*c0|c1=0.75*c1", args)
                self.assertIn("afade=t=in:st=0:d=0.250000000000", args)
                self.assertIn("afade=t=out:st=1.250000000000:d=0.500000000000", args)
                self.assertIn("-map", args.splitlines())
                self.assertIn("[audio_mix]", args.splitlines())
                self.assertIn("-c:a", args.splitlines())
                self.assertIn("aac", args.splitlines())
                self.assertIn("48000", args.splitlines())
                self.assertIn("-ac", args.splitlines())
                self.assertIn("2", args.splitlines())
                self.assertNotIn("-an", args)
                self.assertIn("atrim=duration=2", args)
            finally:
                backend.close()

    def test_render_profile_validates_audio_output_settings(self):
        with self.assertRaises(ValueError):
            RenderProfile("mp4", "libx264", 1280, 720, audio_sample_rate=32000)
        with self.assertRaises(ValueError):
            RenderProfile("mp4", "libx264", 1280, 720, audio_channels=1)
        with self.assertRaises(ValueError):
            RenderProfile("mp4", "libx264", 1280, 720, audio_codec=" ")

    def test_optional_backend_detects_executable_and_renders_video_only(self):
        with tempfile.TemporaryDirectory() as directory:
            executable = self.make_executable(directory)
            self.assertTrue(FFmpegRenderBackend.is_available(executable))
            backend = FFmpegRenderBackend(
                executable, work_directory=os.path.join(directory, "work")
            )
            try:
                handle = backend.submit(self.make_request(), FakeAssetReader())
                status = backend.wait(handle, timeout=5)
                self.assertEqual(status.state, RenderJobState.SUCCEEDED)
                self.assertEqual(status.progress, 100)
                with backend.open_output(handle) as stream:
                    self.assertEqual(stream.read(), b"fake-rendered-video")
                record = backend._jobs[handle]
                with open(record.output_path + ".args", encoding="utf-8") as stream:
                    args = stream.read()
                self.assertIn("-an", args)
                self.assertIn("-filter_complex", args)
                self.assertIn("overlay=", args)
                self.assertIn("30000/1001", args)
            finally:
                backend.close()

    def test_image_inputs_use_looped_image_demuxer(self):
        with tempfile.TemporaryDirectory() as directory:
            executable = self.make_executable(directory)
            backend = FFmpegRenderBackend(executable)
            try:
                handle = backend.submit(
                    self.make_request(MediaAssetCategory.IMAGE),
                    FakeAssetReader(),
                )
                self.assertEqual(
                    backend.wait(handle, timeout=5).state,
                    RenderJobState.SUCCEEDED,
                )
                record = backend._jobs[handle]
                with open(record.output_path + ".args", encoding="utf-8") as stream:
                    args = stream.read()
                self.assertIn("-loop\n1\n-framerate", args)
            finally:
                backend.close()

    def test_nonzero_ffmpeg_exit_is_reported_without_local_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            executable = self.make_executable(directory, exit_code=7)
            backend = FFmpegRenderBackend(executable)
            try:
                handle = backend.submit(self.make_request(), FakeAssetReader())
                status = backend.wait(handle, timeout=5)
                self.assertEqual(status.state, RenderJobState.FAILED)
                self.assertIn("code 7", status.diagnostic)
                self.assertNotIn(directory, status.diagnostic)
            finally:
                backend.close()


    def test_cancel_terminates_active_ffmpeg_process(self):
        with tempfile.TemporaryDirectory() as directory:
            executable = self.make_executable(directory, sleep_seconds=10)
            backend = FFmpegRenderBackend(executable)
            try:
                handle = backend.submit(self.make_request(), FakeAssetReader())
                record = backend._jobs[handle]
                deadline = time.monotonic() + 5
                while record.process is None and time.monotonic() < deadline:
                    time.sleep(0.01)
                self.assertIsNotNone(record.process)
                self.assertTrue(backend.cancel(handle))
                self.assertEqual(
                    backend.wait(handle, timeout=5).state,
                    RenderJobState.CANCELLED,
                )
            finally:
                backend.close()

    def test_missing_executable_fails_closed_without_import_time_dependency(self):
        self.assertFalse(
            FFmpegRenderBackend.is_available(
                os.path.join(tempfile.gettempdir(), "missing-ffmpeg-binary")
            )
        )
        with self.assertRaises(FileNotFoundError):
            FFmpegRenderBackend(
                os.path.join(tempfile.gettempdir(), "missing-ffmpeg-binary")
            )


if __name__ == "__main__":
    unittest.main()
