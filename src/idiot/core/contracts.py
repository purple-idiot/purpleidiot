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
        if not self.name or not self.name.strip():
            raise ValueError("module name must not be empty")
        if not self.version or not self.version.strip():
            raise ValueError("module version must not be empty")
        dependencies = tuple(self.dependencies)
        if self.name in dependencies:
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
