"""Provider-neutral contracts for FRS execution backends."""

import math
from dataclasses import dataclass, field
from typing import Any, Mapping, Protocol, Tuple


@dataclass(frozen=True)
class FaceDetection:
    """Normalized face observation with a UTC Unix-epoch timestamp in seconds."""

    camera_id: str
    timestamp: float
    bounding_box: Tuple[int, int, int, int]
    confidence: float
    track_id: str = ""

    def __post_init__(self):
        if not isinstance(self.camera_id, str) or not self.camera_id.strip():
            raise ValueError("camera_id must not be empty")
        timestamp = self.timestamp
        if isinstance(timestamp, bool) or not isinstance(timestamp, (int, float)):
            raise ValueError("timestamp must be a finite non-negative Unix timestamp in seconds")
        try:
            timestamp = float(timestamp)
        except (OverflowError, ValueError):
            raise ValueError("timestamp must be a finite non-negative Unix timestamp in seconds")
        if not math.isfinite(timestamp) or timestamp < 0:
            raise ValueError("timestamp must be a finite non-negative Unix timestamp in seconds")
        try:
            bounding_box = tuple(self.bounding_box)
        except TypeError:
            raise ValueError("bounding_box must contain four integers")
        if len(bounding_box) != 4 or any(
            isinstance(value, bool) or not isinstance(value, int)
            for value in bounding_box
        ):
            raise ValueError("bounding_box must contain four integers")
        confidence = self.confidence
        if isinstance(confidence, bool) or not isinstance(confidence, (int, float)):
            raise ValueError("confidence must be a finite number between 0 and 1")
        try:
            confidence = float(confidence)
        except (OverflowError, ValueError):
            raise ValueError("confidence must be a finite number between 0 and 1")
        if not math.isfinite(confidence) or not 0.0 <= confidence <= 1.0:
            raise ValueError("confidence must be a finite number between 0 and 1")
        object.__setattr__(self, "timestamp", timestamp)
        object.__setattr__(self, "bounding_box", bounding_box)
        object.__setattr__(self, "confidence", confidence)


@dataclass(frozen=True)
class FaceMatch:
    subject_id: str
    confidence: float
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        if not isinstance(self.subject_id, str) or not self.subject_id.strip():
            raise ValueError("subject_id must not be empty")
        confidence = self.confidence
        if isinstance(confidence, bool) or not isinstance(confidence, (int, float)):
            raise ValueError("confidence must be a finite number between 0 and 1")
        try:
            confidence = float(confidence)
        except (OverflowError, ValueError):
            raise ValueError("confidence must be a finite number between 0 and 1")
        if not math.isfinite(confidence) or not 0.0 <= confidence <= 1.0:
            raise ValueError("confidence must be a finite number between 0 and 1")
        if not isinstance(self.metadata, Mapping):
            raise TypeError("metadata must be a mapping")
        object.__setattr__(self, "confidence", confidence)
        object.__setattr__(self, "metadata", dict(self.metadata))


class FRSBackend(Protocol):
    """Execution adapter responsible for capture, inference, tracking and events."""

    name: str

    def start(self, config, event_handler) -> None:
        """Start the configured pipeline and deliver normalized events."""
        ...

    def stop(self) -> None:
        """Stop capture and release all backend resources."""
        ...
