from contextlib import nullcontext
from importlib import metadata as package_metadata
from typing import Dict, Generic, Optional, Tuple, TypeVar

from ..exceptions import (
    CircularModuleDependencyError,
    DuplicateModuleError,
    DuplicateProviderError,
    MissingModuleDependencyError,
    ModuleNotFoundError,
    ProviderNotFoundError,
)

T = TypeVar("T")
_MISSING = object()


class ProviderRegistry(Generic[T]):
    def __init__(self):
        self._providers: Dict[str, T] = {}

    def register(self, provider: T, name: Optional[str] = None):
        provider_name = name if name is not None else getattr(provider, "name", None)
        if not isinstance(provider_name, str):
            raise TypeError("provider name must be a string")
        if not provider_name.strip():
            raise ValueError("provider name must not be empty")
        if provider_name in self._providers:
            raise DuplicateProviderError(f"provider '{provider_name}' is already registered")
        self._providers[provider_name] = provider
        return provider

    def get(self, name: str) -> T:
        try:
            return self._providers[name]
        except KeyError as exc:
            raise ProviderNotFoundError(name) from exc

    def list(self) -> Tuple[T, ...]:
        return tuple(self._providers.values())

    def names(self) -> Tuple[str, ...]:
        return tuple(self._providers)


class ModuleRegistry:
    def __init__(self, mutation_guard=None):
        self._modules = {}
        self._mutation_guard = mutation_guard

    def _mutation_context(self):
        return self._mutation_guard() if self._mutation_guard is not None else nullcontext()

    def register(self, module):
        with self._mutation_context():
            metadata = getattr(module, "metadata", None)
            if metadata is None or not getattr(metadata, "name", None):
                raise TypeError("module must expose valid ModuleMetadata")
            if not callable(getattr(module, "initialize", None)):
                raise TypeError("module must implement initialize(runtime)")
            if not callable(getattr(module, "shutdown", None)):
                raise TypeError("module must implement shutdown()")
            if metadata.name in self._modules:
                raise DuplicateModuleError(f"module '{metadata.name}' is already registered")
            self._modules[metadata.name] = module
            return module

    def discover(self, group="purple_idiot.modules"):
        with self._mutation_context():
            if not group or not group.strip():
                raise ValueError("entry-point group must not be empty")
            available = package_metadata.entry_points()
            selected = (
                available.select(group=group)
                if hasattr(available, "select")
                else available.get(group, ())
            )
            # Stage all registrations in an isolated registry. If loading or
            # validation fails, the live registry remains unchanged.
            staged = ModuleRegistry()
            staged._modules = dict(self._modules)
            discovered = []
            for entry_point in selected:
                loaded = entry_point.load()
                module = loaded() if callable(loaded) else loaded
                discovered.append(staged.register(module))
            self._modules = staged._modules
            return tuple(discovered)

    def get(self, name: str, default=_MISSING):
        if name in self._modules:
            return self._modules[name]
        if default is not _MISSING:
            return default
        raise ModuleNotFoundError(name)

    def list(self) -> Tuple[object, ...]:
        return tuple(self._modules.values())

    def names(self) -> Tuple[str, ...]:
        return tuple(self._modules)

    def ordered(self) -> Tuple[object, ...]:
        pending = dict(self._modules)
        ordered = []
        resolved = set()
        while pending:
            ready = [
                name for name, module in pending.items()
                if all(dependency in resolved for dependency in module.metadata.dependencies)
            ]
            if not ready:
                missing = sorted({
                    dependency
                    for module in pending.values()
                    for dependency in module.metadata.dependencies
                    if dependency not in self._modules
                })
                if missing:
                    raise MissingModuleDependencyError(
                        "unregistered module dependencies: " + ", ".join(missing)
                    )
                raise CircularModuleDependencyError("module dependency cycle detected")
            for name in ready:
                ordered.append(pending.pop(name))
                resolved.add(name)
        return tuple(ordered)
