from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, Mapping


@dataclass(frozen=True)
class RuntimeConfig:
    environment: str = "development"
    settings: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        if not self.environment:
            raise ValueError("environment must not be empty")
        object.__setattr__(self, "settings", MappingProxyType(dict(self.settings)))
