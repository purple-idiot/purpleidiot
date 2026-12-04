"""Validated configuration for face-recognition workloads."""

import math
from dataclasses import dataclass
from typing import Tuple
from urllib.parse import urlsplit


@dataclass(frozen=True)
class CameraConfig:
    """One RTSP camera input. Credentials should be injected securely by the host."""

    camera_id: str
    source: str
    transport: str = "tcp"
    enabled: bool = True

    def __post_init__(self):
        if not self.camera_id or not self.camera_id.strip():
            raise ValueError("camera_id must not be empty")
        parsed = urlsplit(self.source)
        if parsed.scheme not in ("rtsp", "rtsps") or not parsed.hostname:
            raise ValueError("camera source must be a valid rtsp:// or rtsps:// URL")
        if parsed.username is not None or parsed.password is not None:
            raise ValueError(
                "do not embed camera credentials in the source URL; inject them through a secure backend"
            )
        if self.transport not in ("tcp", "udp"):
            raise ValueError("transport must be 'tcp' or 'udp'")


@dataclass(frozen=True)
class FRSConfig:
    """Provider-neutral FRS pipeline configuration."""

    cameras: Tuple[CameraConfig, ...]
    streaming_backend: str = "ffmpeg"
    detection_model: str = "yunet"
    recognition_model: str = "arcface"
    frame_width: int = 1280
    frame_height: int = 720
    target_fps: int = 15
    detection_interval: float = 0.5
    reconnect: bool = True

    def __post_init__(self):
        cameras = tuple(self.cameras)
        if not cameras:
            raise ValueError("at least one camera must be configured")
        if any(not isinstance(camera, CameraConfig) for camera in cameras):
            raise TypeError("cameras must contain CameraConfig instances")
        ids = [camera.camera_id for camera in cameras]
        if len(ids) != len(set(ids)):
            raise ValueError("camera_id values must be unique")
        if self.streaming_backend not in ("ffmpeg", "gstreamer", "opencv"):
            raise ValueError("streaming_backend must be ffmpeg, gstreamer, or opencv")
        if not self.detection_model or not self.detection_model.strip():
            raise ValueError("detection_model must not be empty")
        if not self.recognition_model or not self.recognition_model.strip():
            raise ValueError("recognition_model must not be empty")
        for name, value in (
            ("frame_width", self.frame_width),
            ("frame_height", self.frame_height),
            ("target_fps", self.target_fps),
        ):
            if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
                raise ValueError("{} must be a positive integer".format(name))
        interval = self.detection_interval
        if isinstance(interval, bool) or not isinstance(interval, (int, float)):
            raise ValueError("detection_interval must be a positive finite number")
        try:
            interval = float(interval)
        except (OverflowError, ValueError):
            raise ValueError("detection_interval must be a positive finite number")
        if not math.isfinite(interval) or interval <= 0:
            raise ValueError("detection_interval must be a positive finite number")
        object.__setattr__(self, "detection_interval", interval)
        object.__setattr__(self, "cameras", cameras)
