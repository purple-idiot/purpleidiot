import unittest

import idiot
from idiot.frs import CameraConfig, FaceDetection, FaceMatch, FRSConfig, FRSModule
from idiot.exceptions import FRSBackendNotConfiguredError, FRSStateError


class FakeBackend:
    name = "fake"

    def __init__(self):
        self.started = None
        self.stopped = False

    def start(self, config, event_handler):
        self.started = (config, event_handler)

    def stop(self):
        self.stopped = True


class FRSTests(unittest.TestCase):
    def camera(self, camera_id="front"):
        return CameraConfig(camera_id, "rtsp://camera.local/live")

    def test_create_registers_frs_builtin_module(self):
        runtime = idiot.create()
        self.assertIn("frs", runtime.modules.names())
        self.assertIsInstance(runtime.modules.get("frs"), FRSModule)

    def test_config_validates_cameras_and_pipeline_settings(self):
        config = FRSConfig((self.camera(),))
        self.assertEqual(config.streaming_backend, "ffmpeg")
        self.assertEqual(config.detection_model, "yunet")
        self.assertEqual(config.recognition_model, "arcface")
        with self.assertRaises(ValueError):
            FRSConfig((self.camera(), self.camera()))
        with self.assertRaises(ValueError):
            CameraConfig("bad", "http://camera.local/live")
        with self.assertRaises(ValueError):
            CameraConfig("bad", "rtsp://user:secret@camera.local/live")

    def test_face_contracts_validate_confidence_and_shape(self):
        FaceDetection("front", 1.0, (1, 2, 30, 40), 0.9)
        FaceMatch("person-1", 0.95, {"source": "local"})
        with self.assertRaises(ValueError):
            FaceMatch("person-1", 1.5)

    def test_config_rejects_boolean_and_non_finite_numeric_values(self):
        invalid_configs = (
            {"frame_width": True},
            {"frame_width": 1280.5},
            {"frame_height": False},
            {"target_fps": True},
            {"target_fps": 15.0},
            {"detection_interval": True},
            {"detection_interval": "0.5"},
            {"detection_interval": float("nan")},
            {"detection_interval": float("inf")},
            {"detection_interval": float("-inf")},
            {"detection_interval": 0},
        )
        for kwargs in invalid_configs:
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(ValueError):
                    FRSConfig((self.camera(),), **kwargs)

    def test_detection_validates_timestamp_box_and_confidence(self):
        detection = FaceDetection("front", 1, (1, 2, 30, 40), 1)
        self.assertEqual(detection.timestamp, 1.0)
        self.assertEqual(detection.confidence, 1.0)
        self.assertEqual(detection.bounding_box, (1, 2, 30, 40))
        for timestamp in (True, "1.0", float("nan"), float("inf"), float("-inf"), -1):
            with self.subTest(timestamp=timestamp):
                with self.assertRaises(ValueError):
                    FaceDetection("front", timestamp, (1, 2, 30, 40), 0.9)
        for confidence in (True, "0.9", float("nan"), float("inf"), float("-inf"), -0.1, 1.1):
            with self.subTest(confidence=confidence):
                with self.assertRaises(ValueError):
                    FaceDetection("front", 1.0, (1, 2, 30, 40), confidence)
        with self.assertRaises(ValueError):
            FaceDetection("front", 1.0, (True, 2, 30, 40), 0.9)

    def test_match_rejects_boolean_and_non_finite_confidence(self):
        for confidence in (True, float("nan"), float("inf"), float("-inf"), -0.1, 1.1):
            with self.subTest(confidence=confidence):
                with self.assertRaises(ValueError):
                    FaceMatch("person-1", confidence)

    def test_service_requires_config_and_backend(self):
        module = FRSModule()
        with self.assertRaises(FRSStateError):
            module.service.start()
        module.service.configure(FRSConfig((self.camera(),)))
        with self.assertRaises(FRSBackendNotConfiguredError):
            module.service.start()

    def test_backend_lifecycle_and_runtime_shutdown(self):
        backend = FakeBackend()
        module = FRSModule(FRSConfig((self.camera(),)), backend)
        runtime = idiot.create(include_builtins=False)
        runtime.register_module(module)
        runtime.start()
        handler = lambda event: None
        module.service.start(event_handler=handler)
        self.assertTrue(module.service.running)
        self.assertIs(backend.started[1], handler)
        runtime.stop()
        self.assertTrue(backend.stopped)
        self.assertFalse(module.service.running)


if __name__ == "__main__":
    unittest.main()
