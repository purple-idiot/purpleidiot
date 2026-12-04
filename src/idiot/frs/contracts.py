"""Provider-neutral contracts for FRS execution backends."""

from dataclasses import dataclass, field
from typing import Any, Mapping, Protocol, Tuple


@dataclass(frozen=True)
class FaceDetection:
    camera_id: str
    timestamp: float
    bounding_box: Tuple[int, int, int, int]
    confidence: float
    track_id: str = ""

    def __post_init__(self):
        if not self.camera_id:
            raise ValueError("camera_id must not be empty")
        if len(self.bounding_box) != 4 or any(
            not isinstance(value, int) for value in self.bounding_box
        ):
            raise ValueError("bounding_box must contain four integers")
        if not 0.0 <= self.confidence <= 1.0:
            raise ValueError("confidence must be between 0 and 1")


@dataclass(frozen=True)
class FaceMatch:
    subject_id: str
    confidence: float
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        if not self.subject_id:
            raise ValueError("subject_id must not be empty")
        if not 0.0 <= self.confidence <= 1.0:
            raise ValueError("confidence must be between 0 and 1")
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
