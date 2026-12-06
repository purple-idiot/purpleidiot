"""Purple Idiot public package interface."""

__version__ = "0.2.0"

from .core import (
    Event,
    EventBus,
    Module,
    ModuleMetadata,
    ModuleRegistry,
    Provider,
    ProviderRegistry,
    Runtime,
    RuntimeConfig,
)
from .core.runtime import RuntimeState
from .frs import CameraConfig, FaceDetection, FaceMatch, FRSBackend, FRSConfig, FRSModule, FRSService
from .tacto import Tacto
from . import quenting
from .exceptions import (
    AgentError,
    FRSBackendNotConfiguredError,
    FRSStateError,
    AssetStorageAlreadyExistsError,
    AssetStorageError,
    AssetStorageKeyError,
    AssetStorageNotFoundError,
    AgentProtocolError,
    AgentStepLimitError,
    AgentToolError,
    CircularModuleDependencyError,
    DuplicateModuleError,
    DuplicateProviderError,
    MissingModuleDependencyError,
    ModuleNotFoundError,
    ProviderCapabilityError,
    ProviderCircuitOpenError,
    ProviderNotConfiguredError,
    ProviderNotFoundError,
    ProviderRequestError,
    ProviderFailureError,
    ProviderAuthenticationError,
    ProviderInvalidRequestError,
    ProviderRateLimitError,
    ProviderTimeoutError,
    ProviderTransportError,
    ProviderUnavailableError,
    ProviderMalformedResponseError,
    ProviderRouteError,
    StructuredOutputError,
    StructuredOutputValidationError,
    ToolCallingProtocolError,
    PurpleIdiotError,
    RuntimeErrorBase,
    RuntimeShutdownError,
    RuntimeStartError,
    RuntimeStateError,
    RenderError,
    RenderSubmissionError,
    RenderLifecycleError,
    RenderJobNotFoundError,
)


def create(name="purple-idiot", *, config=None, include_builtins=True):
    runtime = Runtime(name=name, config=config)
    if include_builtins:
        from .ai import AIModule
        from .creative import CreativeModule
        from .frs import FRSModule

        runtime.register_module(AIModule())
        runtime.register_module(CreativeModule())
        runtime.register_module(FRSModule())
    return runtime


def hello():
    message = "Hello World!\nWelcome to Purple Idiot."
    print(message)
    return message


__all__ = [
    "AgentError",
    "CameraConfig",
    "FaceDetection",
    "FaceMatch",
    "FRSBackend",
    "FRSBackendNotConfiguredError",
    "FRSConfig",
    "FRSModule",
    "FRSService",
    "FRSStateError",
    "AssetStorageAlreadyExistsError",
    "AssetStorageError",
    "AssetStorageKeyError",
    "AssetStorageNotFoundError",
    "AgentProtocolError",
    "AgentStepLimitError",
    "AgentToolError",
    "CircularModuleDependencyError",
    "DuplicateModuleError",
    "DuplicateProviderError",
    "Event",
    "EventBus",
    "MissingModuleDependencyError",
    "Module",
    "ModuleMetadata",
    "ModuleNotFoundError",
    "ModuleRegistry",
    "Provider",
    "ProviderCapabilityError",
    "ProviderCircuitOpenError",
    "ProviderNotConfiguredError",
    "ProviderNotFoundError",
    "ProviderRegistry",
    "ProviderRequestError",
    "ProviderFailureError",
    "ProviderAuthenticationError",
    "ProviderInvalidRequestError",
    "ProviderRateLimitError",
    "ProviderTimeoutError",
    "ProviderTransportError",
    "ProviderUnavailableError",
    "ProviderMalformedResponseError",
    "ProviderRouteError",
    "StructuredOutputError",
    "StructuredOutputValidationError",
    "ToolCallingProtocolError",
    "Tacto",
    "quenting",
    "PurpleIdiotError",
    "Runtime",
    "RuntimeConfig",
    "RuntimeErrorBase",
    "RuntimeShutdownError",
    "RuntimeStartError",
    "RuntimeState",
    "RuntimeStateError",
    "RenderError",
    "RenderSubmissionError",
    "RenderLifecycleError",
    "RenderJobNotFoundError",
    "__version__",
    "create",
    "hello",
]
