from dataclasses import dataclass
from typing import Protocol, Tuple, TYPE_CHECKING

if TYPE_CHECKING:
    from .runtime import Runtime


@dataclass(frozen=True)
class ModuleMetadata:
    name: str
    version: str = "0.1.0"
    description: str = ""
    dependencies: Tuple[str, ...] = ()

    def __post_init__(self):
        if not isinstance(self.name, str):
            raise TypeError("module name must be a string")
        if not self.name.strip():
            raise ValueError("module name must not be empty")
        if not isinstance(self.version, str):
            raise TypeError("module version must be a string")
        if not self.version.strip():
            raise ValueError("module version must not be empty")
        if isinstance(self.dependencies, (str, bytes)):
            raise TypeError("module dependencies must be an iterable of names, not a string")
        try:
            dependencies = tuple(self.dependencies)
        except TypeError as exc:
            raise TypeError("module dependencies must be iterable") from exc
        seen = set()
        for dependency in dependencies:
            if not isinstance(dependency, str):
                raise TypeError("module dependency names must be strings")
            if not dependency.strip():
                raise ValueError("module dependency names must not be empty")
            if dependency in seen:
                raise ValueError("module dependencies must not contain duplicates")
            seen.add(dependency)
        if self.name in seen:
            raise ValueError("a module cannot depend on itself")
        object.__setattr__(self, "dependencies", dependencies)


class Module(Protocol):
    metadata: ModuleMetadata

    def initialize(self, runtime: "Runtime") -> None:
        ...

    def shutdown(self) -> None:
        ...


class Provider(Protocol):
    name: str
