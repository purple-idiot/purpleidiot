from collections.abc import Mapping as MappingABC
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, Mapping


def _freeze(value):
    if isinstance(value, MappingABC):
        frozen = {}
        for key, item in value.items():
            if not isinstance(key, str) or not key.strip():
                raise TypeError("runtime setting keys must be non-empty strings")
            frozen[key] = _freeze(item)
        return MappingProxyType(frozen)
    if isinstance(value, (list, tuple)):
        return tuple(_freeze(item) for item in value)
    if isinstance(value, (set, frozenset)):
        return frozenset(_freeze(item) for item in value)
    if isinstance(value, (str, bytes, int, float, bool, type(None))):
        return value
    raise TypeError(
        "runtime settings must contain mappings, sequences, sets, or immutable scalar values"
    )


@dataclass(frozen=True)
class RuntimeConfig:
    environment: str = "development"
    settings: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        if not isinstance(self.environment, str):
            raise TypeError("environment must be a string")
        if not self.environment.strip():
            raise ValueError("environment must not be empty")
        if not isinstance(self.settings, MappingABC):
            raise TypeError("settings must be a mapping")
        object.__setattr__(self, "settings", _freeze(dict(self.settings)))
