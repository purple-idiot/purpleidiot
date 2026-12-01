from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, Dict, List
from uuid import uuid4


@dataclass(frozen=True)
class Scene:
    heading: str
    content: str
    scene_id: str = field(default_factory=lambda: str(uuid4()))
    metadata: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        if not self.heading or not self.heading.strip():
            raise ValueError("scene heading must not be empty")
        if not self.content or not self.content.strip():
            raise ValueError("scene content must not be empty")
        object.__setattr__(self, "metadata", MappingProxyType(dict(self.metadata)))


@dataclass
class CreativeProject:
    title: str
    format: str = "screenplay"
    scenes: List[Scene] = field(default_factory=list)
    project_id: str = field(default_factory=lambda: str(uuid4()))

    def __post_init__(self):
        if not self.title or not self.title.strip():
            raise ValueError("project title must not be empty")
        if not self.format or not self.format.strip():
            raise ValueError("project format must not be empty")

    def add_scene(self, scene: Scene):
        if not isinstance(scene, Scene):
            raise TypeError("scene must be a Scene instance")
        self.scenes.append(scene)
        return scene
