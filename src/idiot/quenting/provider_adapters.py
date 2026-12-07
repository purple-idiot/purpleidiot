"""Multi-provider QPU adapter registry for Quenting.

Provider packages implement the protocol in this module and are registered
explicitly by the host. Registry operations never discover, connect to, or
submit work to a physical device implicitly.
"""
import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Protocol

from .instrument import InstrumentAdapterRunner, InstrumentCapabilities


QPU_PROVIDER_ADAPTER_SCHEMA_VERSION = "1.0"
_PROVIDER_STATUSES = (
    "available",
    "preview",
    "not_configured",
    "sandbox_verified",
    "unavailable",
)
_DEVICE_STATUSES = ("available", "offline", "unknown")


def _identifier(value, name):
    if not isinstance(value, str) or not re.fullmatch(r"[a-z0-9][a-z0-9._-]*", value):
        raise ValueError("{} must be a lowercase provider/device identifier".format(name))
    return value


def _text(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("{} must be a non-empty string".format(name))
    return value


def _device_identifier(value):
    if not isinstance(value, str) or not value or value != value.strip():
        raise ValueError("device_id must be a non-empty exact provider identifier")
    return value


def _configuration(value):
    if value is None:
        return {}
    if not isinstance(value, Mapping):
        raise TypeError("configuration must be a mapping")
    try:
        return json.loads(json.dumps(dict(value), allow_nan=False))
    except (TypeError, ValueError) as exc:
        raise ValueError("configuration must contain finite JSON-compatible values") from exc


@dataclass(frozen=True)
class QPUProviderInfo:
    """Stable identity and declared readiness of one optional provider package."""

    provider_id: str
    display_name: str
    adapter_version: str
    status: str = "not_configured"
    package_name: str = ""
    documentation_url: str = ""
    schema_version: str = QPU_PROVIDER_ADAPTER_SCHEMA_VERSION

    def __post_init__(self):
        _identifier(self.provider_id, "provider_id")
        _text(self.display_name, "display_name")
        _text(self.adapter_version, "adapter_version")
        if self.schema_version != QPU_PROVIDER_ADAPTER_SCHEMA_VERSION:
            raise ValueError("unsupported QPU provider adapter schema version")
        if self.status not in _PROVIDER_STATUSES:
            raise ValueError("unsupported provider status")
        if not isinstance(self.package_name, str) or not isinstance(self.documentation_url, str):
            raise TypeError("package_name and documentation_url must be strings")
        if self.documentation_url and not self.documentation_url.startswith("https://"):
            raise ValueError("documentation_url must use HTTPS")


@dataclass(frozen=True)
class QPUDevice:
    """A provider-reported device and its declared Quenting capabilities."""

    provider_id: str
    device_id: str
    display_name: str
    status: str
    capabilities: InstrumentCapabilities

    def __post_init__(self):
        _identifier(self.provider_id, "provider_id")
        _device_identifier(self.device_id)
        _text(self.display_name, "display_name")
        if self.status not in _DEVICE_STATUSES:
            raise ValueError("unsupported device status")
        if not isinstance(self.capabilities, InstrumentCapabilities):
            raise TypeError("capabilities must be InstrumentCapabilities")
        if self.capabilities.provider != self.provider_id:
            raise ValueError("device capabilities provider does not match provider_id")
        if self.capabilities.instrument_id != self.device_id:
            raise ValueError("device capabilities instrument_id does not match device_id")


class QPUProviderAdapter(Protocol):
    """Protocol implemented by an optional provider-specific package.

    Configuration should contain non-secret settings and host-managed
    credential references, never raw credentials. Credential resolution and
    secret lifecycle are reserved for the Q8.5 host security boundary.
    """

    def get_provider_info(self) -> QPUProviderInfo:
        ...

    async def list_devices(self, configuration: dict):
        ...

    def create_instrument_adapter(self, device_id: str, configuration: dict):
        ...


class QPUProviderRegistry:
    """Explicit registry; no entry-point loading or provider fallback occurs."""

    def __init__(self):
        self._providers = {}

    def register(self, provider, replace=False):
        if not isinstance(replace, bool):
            raise TypeError("replace must be a boolean")
        for method in ("get_provider_info", "list_devices", "create_instrument_adapter"):
            if not callable(getattr(provider, method, None)):
                raise TypeError("provider must implement {}".format(method))
        info = provider.get_provider_info()
        if not isinstance(info, QPUProviderInfo):
            raise TypeError("get_provider_info() must return QPUProviderInfo")
        existing = self._providers.get(info.provider_id)
        if existing is not None and not replace:
            raise ValueError("provider '{}' is already registered".format(info.provider_id))
        self._providers[info.provider_id] = provider
        return info

    def unregister(self, provider_id):
        _identifier(provider_id, "provider_id")
        if provider_id not in self._providers:
            raise KeyError("provider '{}' is not registered".format(provider_id))
        return self._providers.pop(provider_id).get_provider_info()

    def list_providers(self):
        return tuple(
            self._providers[key].get_provider_info()
            for key in sorted(self._providers)
        )

    def get_provider(self, provider_id):
        _identifier(provider_id, "provider_id")
        try:
            return self._providers[provider_id]
        except KeyError as exc:
            raise KeyError("provider '{}' is not registered".format(provider_id)) from exc

    async def list_devices(self, provider_id, configuration=None):
        provider = self.get_provider(provider_id)
        devices = await provider.list_devices(_configuration(configuration))
        if not isinstance(devices, (tuple, list)):
            raise TypeError("provider list_devices() must return a list or tuple")
        seen = set()
        normalized = []
        for device in devices:
            if not isinstance(device, QPUDevice):
                raise TypeError("provider devices must be QPUDevice values")
            if device.provider_id != provider_id:
                raise ValueError("provider returned a device owned by another provider")
            if device.device_id in seen:
                raise ValueError("provider returned duplicate device identifiers")
            seen.add(device.device_id)
            normalized.append(device)
        return tuple(normalized)

    def create_runner(self, provider_id, device_id, configuration=None):
        """Create a runner for an explicitly selected provider/device; never connect."""
        _identifier(provider_id, "provider_id")
        _device_identifier(device_id)
        provider = self.get_provider(provider_id)
        adapter = provider.create_instrument_adapter(
            device_id, _configuration(configuration)
        )
        required = ("get_capabilities", "connect", "identify", "configure",
                    "execute", "cancel", "disconnect")
        if any(not callable(getattr(adapter, name, None)) for name in required):
            raise TypeError("provider factory must return a complete instrument adapter")
        capabilities = adapter.get_capabilities()
        if not isinstance(capabilities, InstrumentCapabilities):
            raise TypeError("provider adapter capabilities must be InstrumentCapabilities")
        if capabilities.provider != provider_id:
            raise ValueError("selected adapter declared a different provider")
        if capabilities.instrument_id != device_id:
            raise ValueError("selected adapter declared a different device")
        return InstrumentAdapterRunner(adapter)
