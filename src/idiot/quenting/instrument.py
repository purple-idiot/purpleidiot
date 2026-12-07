"""Provider-neutral instrument adapter SDK for Quenting laboratory workflows.

This module defines software contracts and an explicit deterministic simulator.
It does not bundle vendor SDKs, discover devices, or contact physical equipment.
"""
import asyncio
import json
import math
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Protocol


INSTRUMENT_ADAPTER_SCHEMA_VERSION = "1.0"
_SUPPORTED_RESULT_STATUSES = ("completed", "failed", "cancelled")


def _text(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("{} must be a non-empty string".format(name))
    return value


def _json_mapping(value, name):
    if not isinstance(value, Mapping):
        raise TypeError("{} must be a mapping".format(name))
    try:
        normalized = json.loads(json.dumps(dict(value), allow_nan=False))
    except (TypeError, ValueError) as exc:
        raise ValueError("{} must contain finite JSON-compatible values".format(name)) from exc
    return normalized


def _timestamp(value, name):
    _text(value, name)
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("{} must be ISO 8601".format(name)) from exc
    if parsed.tzinfo is None:
        raise ValueError("{} must include a timezone".format(name))


@dataclass(frozen=True)
class InstrumentCapabilities:
    """Capabilities declared by one explicitly selected instrument adapter."""

    instrument_id: str
    provider: str
    model: str
    operations: tuple
    required_safety_checks: tuple = ()
    max_timeout_seconds: float = 60.0
    supports_cancellation: bool = True
    schema_version: str = INSTRUMENT_ADAPTER_SCHEMA_VERSION

    def __post_init__(self):
        if self.schema_version != INSTRUMENT_ADAPTER_SCHEMA_VERSION:
            raise ValueError("unsupported instrument adapter schema version")
        for name in ("instrument_id", "provider", "model"):
            _text(getattr(self, name), name)
        for name in ("operations", "required_safety_checks"):
            values = getattr(self, name)
            if not isinstance(values, tuple):
                raise TypeError("{} must be a tuple".format(name))
            if any(not isinstance(item, str) or not item.strip() for item in values):
                raise ValueError("{} must contain non-empty strings".format(name))
            if len(set(values)) != len(values):
                raise ValueError("{} must not contain duplicates".format(name))
        if not self.operations:
            raise ValueError("operations must declare at least one supported operation")
        if (isinstance(self.max_timeout_seconds, bool)
                or not isinstance(self.max_timeout_seconds, (int, float))
                or not math.isfinite(self.max_timeout_seconds)
                or self.max_timeout_seconds <= 0):
            raise ValueError("max_timeout_seconds must be a finite positive number")
        if not isinstance(self.supports_cancellation, bool):
            raise TypeError("supports_cancellation must be a boolean")

    def as_dict(self):
        return {
            "schema_version": self.schema_version,
            "instrument_id": self.instrument_id,
            "provider": self.provider,
            "model": self.model,
            "operations": list(self.operations),
            "required_safety_checks": list(self.required_safety_checks),
            "max_timeout_seconds": self.max_timeout_seconds,
            "supports_cancellation": self.supports_cancellation,
        }


@dataclass(frozen=True)
class InstrumentIdentity:
    instrument_id: str
    manufacturer: str
    model: str
    serial_number: str = ""
    firmware_version: str = ""

    def __post_init__(self):
        for name in ("instrument_id", "manufacturer", "model"):
            _text(getattr(self, name), name)
        for name in ("serial_number", "firmware_version"):
            value = getattr(self, name)
            if not isinstance(value, str):
                raise TypeError("{} must be a string".format(name))


@dataclass(frozen=True)
class InstrumentRequest:
    request_id: str
    operation: str
    parameters: dict = field(default_factory=dict)
    timeout_seconds: float = 30.0
    operator: str = ""
    authorization_id: str = ""
    safety_checks: tuple = ()
    provenance: dict = field(default_factory=dict)

    def __post_init__(self):
        _text(self.request_id, "request_id")
        _text(self.operation, "operation")
        for name in ("operator", "authorization_id"):
            _text(getattr(self, name), name)
        if (isinstance(self.timeout_seconds, bool)
                or not isinstance(self.timeout_seconds, (int, float))
                or not math.isfinite(self.timeout_seconds)
                or self.timeout_seconds <= 0):
            raise ValueError("timeout_seconds must be a finite positive number")
        if not isinstance(self.safety_checks, tuple):
            raise TypeError("safety_checks must be a tuple")
        if any(not isinstance(item, str) or not item.strip() for item in self.safety_checks):
            raise ValueError("safety_checks must contain non-empty strings")
        if len(set(self.safety_checks)) != len(self.safety_checks):
            raise ValueError("safety_checks must not contain duplicates")
        object.__setattr__(self, "parameters", _json_mapping(self.parameters, "parameters"))
        provenance = _json_mapping(self.provenance, "provenance")
        if not provenance:
            raise ValueError("provenance must not be empty")
        object.__setattr__(self, "provenance", provenance)


@dataclass(frozen=True)
class InstrumentMeasurement:
    name: str
    value: float
    unit: str
    uncertainty: float = 0.0
    metadata: dict = field(default_factory=dict)

    def __post_init__(self):
        _text(self.name, "measurement name")
        _text(self.unit, "measurement unit")
        for name in ("value", "uncertainty"):
            value = getattr(self, name)
            if (isinstance(value, bool) or not isinstance(value, (int, float))
                    or not math.isfinite(value)):
                raise ValueError("{} must be finite".format(name))
        if self.uncertainty < 0:
            raise ValueError("uncertainty must be non-negative")
        object.__setattr__(self, "metadata", _json_mapping(self.metadata, "metadata"))


@dataclass(frozen=True)
class InstrumentExecutionResult:
    request_id: str
    instrument_id: str
    status: str
    measurements: tuple
    started_at_utc: str
    completed_at_utc: str
    provenance: dict = field(default_factory=dict)
    provider_job_id: str = ""

    def __post_init__(self):
        for name in ("request_id", "instrument_id"):
            _text(getattr(self, name), name)
        if self.status not in _SUPPORTED_RESULT_STATUSES:
            raise ValueError("status must be completed, failed or cancelled")
        if not isinstance(self.measurements, tuple):
            raise TypeError("measurements must be a tuple")
        if any(not isinstance(item, InstrumentMeasurement) for item in self.measurements):
            raise TypeError("measurements must contain InstrumentMeasurement values")
        _timestamp(self.started_at_utc, "started_at_utc")
        _timestamp(self.completed_at_utc, "completed_at_utc")
        if not isinstance(self.provider_job_id, str):
            raise TypeError("provider_job_id must be a string")
        provenance = _json_mapping(self.provenance, "provenance")
        if not provenance:
            raise ValueError("result provenance must not be empty")
        object.__setattr__(self, "provenance", provenance)


class InstrumentAdapter(Protocol):
    """Async lifecycle implemented by an optional, host-supplied adapter."""

    def get_capabilities(self) -> InstrumentCapabilities:
        ...

    async def connect(self):
        ...

    async def identify(self) -> InstrumentIdentity:
        ...

    async def configure(self, configuration: dict):
        ...

    async def execute(self, request: InstrumentRequest) -> InstrumentExecutionResult:
        ...

    async def cancel(self, request_id: str):
        ...

    async def disconnect(self):
        ...


class InstrumentAdapterError(RuntimeError):
    """Base error for adapter lifecycle or contract failures."""


class InstrumentTimeoutError(InstrumentAdapterError):
    """Raised when an instrument operation exceeds its caller-supplied timeout."""


class InstrumentAdapterRunner:
    """Validate and run one explicitly supplied instrument adapter."""

    def __init__(self, adapter=None):
        self.adapter = adapter
        self.capabilities = None
        self.identity = None
        self.connected = False

    def _capabilities(self):
        if self.adapter is None:
            raise InstrumentAdapterError("no instrument adapter is configured; no device was contacted")
        getter = getattr(self.adapter, "get_capabilities", None)
        if not callable(getter):
            raise InstrumentAdapterError("instrument adapter must declare get_capabilities()")
        capabilities = getter()
        if not isinstance(capabilities, InstrumentCapabilities):
            raise TypeError("adapter capabilities must be InstrumentCapabilities")
        return capabilities

    async def connect(self):
        if self.connected:
            raise InstrumentAdapterError("instrument adapter is already connected")
        capabilities = self._capabilities()
        await self.adapter.connect()
        try:
            identity = await self.adapter.identify()
            if not isinstance(identity, InstrumentIdentity):
                raise TypeError("adapter identify() must return InstrumentIdentity")
            if identity.instrument_id != capabilities.instrument_id:
                raise InstrumentAdapterError("identified instrument does not match declared instrument_id")
            if identity.model != capabilities.model:
                raise InstrumentAdapterError("identified model does not match declared instrument model")
        except BaseException:
            try:
                await self.adapter.disconnect()
            finally:
                raise
        self.capabilities = capabilities
        self.identity = identity
        self.connected = True
        return identity

    async def configure(self, configuration):
        if not self.connected:
            raise InstrumentAdapterError("instrument must be connected before configuration")
        normalized = _json_mapping(configuration, "configuration")
        await self.adapter.configure(normalized)

    async def execute(self, request):
        if not self.connected:
            raise InstrumentAdapterError("instrument must be connected before execution")
        if not isinstance(request, InstrumentRequest):
            raise TypeError("request must be an InstrumentRequest")
        if request.operation not in self.capabilities.operations:
            raise InstrumentAdapterError("operation is not declared by the selected instrument")
        if request.timeout_seconds > self.capabilities.max_timeout_seconds:
            raise InstrumentAdapterError("requested timeout exceeds the adapter's declared maximum")
        missing_checks = set(self.capabilities.required_safety_checks) - set(request.safety_checks)
        if missing_checks:
            raise InstrumentAdapterError(
                "required safety checks are missing: {}".format(", ".join(sorted(missing_checks)))
            )
        try:
            result = await asyncio.wait_for(
                self.adapter.execute(request), timeout=request.timeout_seconds
            )
        except asyncio.TimeoutError as exc:
            if self.capabilities.supports_cancellation:
                await self.adapter.cancel(request.request_id)
            raise InstrumentTimeoutError(
                "instrument operation exceeded {:.3f}s; cancellation was {}requested".format(
                    request.timeout_seconds,
                    "" if self.capabilities.supports_cancellation else "not "
                )
            ) from exc
        except asyncio.CancelledError:
            if self.capabilities.supports_cancellation:
                await self.adapter.cancel(request.request_id)
            raise
        if not isinstance(result, InstrumentExecutionResult):
            raise TypeError("adapter execute() must return InstrumentExecutionResult")
        if result.request_id != request.request_id:
            raise InstrumentAdapterError("result request_id does not match the submitted request")
        if result.instrument_id != self.capabilities.instrument_id:
            raise InstrumentAdapterError("result instrument_id does not match the selected adapter")
        if result.status != "completed":
            raise InstrumentAdapterError("instrument execution did not complete: {}".format(result.status))
        if not result.measurements:
            raise InstrumentAdapterError("completed instrument execution must include measurements")
        return result

    async def disconnect(self):
        if not self.connected:
            return
        try:
            await self.adapter.disconnect()
        finally:
            self.connected = False
            self.identity = None
            self.capabilities = None


class DeterministicInstrumentSimulator:
    """Explicit software-only adapter for contract tests and local SDK examples."""

    def __init__(self, instrument_id="simulator.instrument", model="deterministic-simulator"):
        self._capabilities = InstrumentCapabilities(
            instrument_id=instrument_id,
            provider="quenting.simulator",
            model=model,
            operations=("measure",),
            required_safety_checks=("simulator_selected",),
            max_timeout_seconds=60.0,
        )
        self._connected = False
        self._configuration = {}

    def get_capabilities(self):
        return self._capabilities

    async def connect(self):
        self._connected = True

    async def identify(self):
        if not self._connected:
            raise InstrumentAdapterError("simulator is not connected")
        return InstrumentIdentity(
            instrument_id=self._capabilities.instrument_id,
            manufacturer="Quenting",
            model=self._capabilities.model,
        )

    async def configure(self, configuration):
        if not self._connected:
            raise InstrumentAdapterError("simulator is not connected")
        self._configuration = dict(configuration)

    async def execute(self, request):
        if not self._connected:
            raise InstrumentAdapterError("simulator is not connected")
        now = datetime.now(timezone.utc).isoformat()
        value = request.parameters.get("value", 0.0)
        unit = request.parameters.get("unit", "arb")
        return InstrumentExecutionResult(
            request_id=request.request_id,
            instrument_id=self._capabilities.instrument_id,
            status="completed",
            measurements=(InstrumentMeasurement("simulated_value", value, unit),),
            started_at_utc=now,
            completed_at_utc=now,
            provenance={
                "execution": "software_simulation",
                "simulator": "DeterministicInstrumentSimulator",
            },
        )

    async def cancel(self, request_id):
        return None

    async def disconnect(self):
        self._connected = False
