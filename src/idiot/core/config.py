from collections.abc import Mapping as MappingABC
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, Mapping


def _freeze(value):
    if isinstance(value, MappingABC):
        return MappingProxyType({key: _freeze(item) for key, item in value.items()})
    if isinstance(value, list):
        return tuple(_freeze(item) for item in value)
    if isinstance(value, tuple):
        return tuple(_freeze(item) for item in value)
    if isinstance(value, set):
        return frozenset(_freeze(item) for item in value)
    return value


@dataclass(frozen=True)
class RuntimeConfig:
    environment: str = "development"
    settings: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        if not self.environment:
            raise ValueError("environment must not be empty")
        object.__setattr__(self, "settings", _freeze(dict(self.settings)))
