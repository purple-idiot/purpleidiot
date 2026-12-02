"""Face Recognition System module for Purple Idiot."""

from .config import CameraConfig, FRSConfig
from .contracts import FaceDetection, FaceMatch, FRSBackend
from .module import FRSModule
from .service import FRSService

__all__ = [
    "CameraConfig",
    "FaceDetection",
    "FaceMatch",
    "FRSBackend",
    "FRSConfig",
    "FRSModule",
    "FRSService",
]
