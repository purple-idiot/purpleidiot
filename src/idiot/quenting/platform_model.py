"""Provider-neutral contracts for platform-specific physical-model plugins.

This module defines interfaces and validation only. It contains no platform
solver and makes no claim that a model predicts measured device behavior.
"""
from dataclasses import dataclass
import json
import math
from typing import Protocol, runtime_checkable

from .device_model import DeviceDigitalTwin, _finite_number, _non_empty
from .models import SUPPORTED_PLATFORMS
from .reference_data import UNCERTAINTY_SEMANTICS


def _finite_output_value(name, value):
    if (isinstance(value, bool) or not isinstance(value, (int, float))
            or not math.isfinite(value)):
        raise ValueError("{} must be a finite number".format(name))
    return float(value)


@dataclass(frozen=True)
class ParameterRequirement:
    """A named, unit-specific model input at device or per-qubit scope."""

    name: str
    unit: str
    scope: str = "device"

    def __post_init__(self):
        object.__setattr__(self, "name", _non_empty("name", self.name))
        object.__setattr__(self, "unit", _non_empty("unit", self.unit))
        if self.scope not in ("device", "qubit"):
            raise ValueError("parameter scope must be 'device' or 'qubit'")


@dataclass(frozen=True)
class ModelOutputSpec:
    """A declared model output and its unit."""

    name: str
    unit: str
    required: bool = True
    scope: str = "device"

    def __post_init__(self):
        object.__setattr__(self, "name", _non_empty("name", self.name))
        object.__setattr__(self, "unit", _non_empty("unit", self.unit))
        if not isinstance(self.required, bool):
            raise TypeError("required must be a boolean")
        if self.scope not in ("device", "qubit"):
            raise ValueError("output scope must be 'device' or 'qubit'")


@dataclass(frozen=True)
class PlatformModelCapabilities:
    """Versioned declaration of one plugin's input and output contract."""

    model_id: str
    version: str
    platform: str
    required_parameters: tuple
    outputs: tuple
    optional_parameters: tuple = ()

    def __post_init__(self):
        object.__setattr__(self, "model_id", _non_empty("model_id", self.model_id))
        object.__setattr__(self, "version", _non_empty("version", self.version))
        if self.platform not in SUPPORTED_PLATFORMS:
            raise ValueError("unsupported platform: {}".format(self.platform))
        required = tuple(self.required_parameters)
        optional = tuple(self.optional_parameters)
        outputs = tuple(self.outputs)
        if any(not isinstance(item, ParameterRequirement) for item in required + optional):
            raise TypeError("parameter declarations must be ParameterRequirement values")
        if any(not isinstance(item, ModelOutputSpec) for item in outputs):
            raise TypeError("outputs must contain ModelOutputSpec values")
        if not outputs:
            raise ValueError("a platform model must declare at least one output")
        input_keys = [(item.name, item.scope) for item in required + optional]
        if len(input_keys) != len(set(input_keys)):
            raise ValueError("parameter requirements must be unique by name and scope")
        if set((item.name, item.scope) for item in required) & set(
            (item.name, item.scope) for item in optional
        ):
            raise ValueError("a parameter cannot be both required and optional")
        if len({item.name for item in outputs}) != len(outputs):
            raise ValueError("model output names must be unique")
        object.__setattr__(self, "required_parameters", required)
        object.__setattr__(self, "optional_parameters", optional)
        object.__setattr__(self, "outputs", outputs)


@dataclass(frozen=True)
class PlatformModelValidationReport:
    """Structured result from checking a device or model result against a contract."""

    model_id: str
    device_id: str
    issues: tuple = ()

    @property
    def valid(self):
        return not self.issues


@dataclass(frozen=True)
class PlatformModelOutput:
    """One finite model output, retaining its declared unit and uncertainty."""

    name: str
    value: float
    unit: str
    uncertainty: float = None
    qubit: int = None

    def __post_init__(self):
        object.__setattr__(self, "name", _non_empty("name", self.name))
        object.__setattr__(self, "unit", _non_empty("unit", self.unit))
        object.__setattr__(self, "value", _finite_output_value("value", self.value))
        if self.uncertainty is not None:
            object.__setattr__(
                self, "uncertainty", _finite_number("uncertainty", self.uncertainty)
            )
        if self.qubit is not None and (
            isinstance(self.qubit, bool) or not isinstance(self.qubit, int) or self.qubit < 0
        ):
            raise ValueError("qubit must be a non-negative integer")

    def as_dict(self):
        return {
            "name": self.name,
            "value": self.value,
            "unit": self.unit,
            "uncertainty": self.uncertainty,
            "qubit": self.qubit,
        }


@dataclass(frozen=True)
class PlatformModelResult:
    """Versioned, provenance-bearing output envelope from a platform model plugin."""

    model_id: str
    model_version: str
    device_id: str
    platform: str
    outputs: tuple
    uncertainty_semantics: str = "unspecified"
    coverage_factor: float = None
    diagnostics: tuple = ()

    def __post_init__(self):
        object.__setattr__(self, "model_id", _non_empty("model_id", self.model_id))
        object.__setattr__(self, "model_version", _non_empty("model_version", self.model_version))
        object.__setattr__(self, "device_id", _non_empty("device_id", self.device_id))
        if self.platform not in SUPPORTED_PLATFORMS:
            raise ValueError("unsupported platform: {}".format(self.platform))
        outputs = tuple(self.outputs)
        if not outputs or any(not isinstance(item, PlatformModelOutput) for item in outputs):
            raise ValueError("outputs must contain at least one PlatformModelOutput")
        keys = [(item.name, item.qubit) for item in outputs]
        if len(keys) != len(set(keys)):
            raise ValueError("model output names must be unique within each qubit scope")
        object.__setattr__(self, "outputs", outputs)
        if self.uncertainty_semantics not in UNCERTAINTY_SEMANTICS:
            raise ValueError("unsupported uncertainty semantics")
        if self.uncertainty_semantics == "expanded_uncertainty":
            if self.coverage_factor is None:
                raise ValueError("expanded uncertainty requires a coverage_factor")
            object.__setattr__(
                self, "coverage_factor",
                _finite_number("coverage_factor", self.coverage_factor, allow_zero=False),
            )
        elif self.coverage_factor is not None:
            raise ValueError("coverage_factor is only valid for expanded uncertainty")
        normalized = []
        for item in tuple(self.diagnostics):
            if not isinstance(item, (tuple, list)) or len(item) != 2:
                raise ValueError("diagnostics must be key/value pairs")
            key, value = item
            normalized.append((_non_empty("diagnostic key", key), value))
        if len({item[0] for item in normalized}) != len(normalized):
            raise ValueError("diagnostic keys must be unique")
        try:
            json.dumps(dict(normalized), allow_nan=False)
        except (TypeError, ValueError) as exc:
            raise ValueError("diagnostics must be finite JSON-compatible values") from exc
        object.__setattr__(self, "diagnostics", tuple(sorted(normalized)))

    def as_dict(self):
        return {
            "model_id": self.model_id,
            "model_version": self.model_version,
            "device_id": self.device_id,
            "platform": self.platform,
            "uncertainty_semantics": self.uncertainty_semantics,
            "coverage_factor": self.coverage_factor,
            "outputs": [item.as_dict() for item in self.outputs],
            "diagnostics": {key: value for key, value in self.diagnostics},
        }


@runtime_checkable
class PlatformModelPlugin(Protocol):
    """Structural interface implemented by a future platform-specific model."""

    @property
    def capabilities(self):
        ...

    def validate(self, device):
        """Return a PlatformModelValidationReport for the supplied device."""
        ...

    def evaluate(self, device):
        """Return a PlatformModelResult; must not imply experimental validation."""
        ...


def validate_platform_model_inputs(capabilities, device):
    """Check platform, required/optional inputs and exact declared units."""
    if not isinstance(capabilities, PlatformModelCapabilities):
        raise TypeError("capabilities must be PlatformModelCapabilities")
    if not isinstance(device, DeviceDigitalTwin):
        raise TypeError("device must be DeviceDigitalTwin")
    issues = []
    if device.platform != capabilities.platform:
        issues.append("platform_mismatch")

    for requirement in capabilities.required_parameters + capabilities.optional_parameters:
        matching = [
            item for item in device.parameters
            if item.name == requirement.name
            and ((requirement.scope == "device" and item.qubit is None)
                 or (requirement.scope == "qubit" and item.qubit is not None))
        ]
        if requirement.scope == "device":
            if not matching and requirement in capabilities.required_parameters:
                issues.append("missing_parameter:{}@device".format(requirement.name))
            for parameter in matching:
                if parameter.unit != requirement.unit:
                    issues.append("unit_mismatch:{}@device".format(requirement.name))
        else:
            by_qubit = {item.qubit: item for item in matching}
            for qubit in range(device.qubits):
                parameter = by_qubit.get(qubit)
                if parameter is None:
                    if requirement in capabilities.required_parameters:
                        issues.append("missing_parameter:{}@qubit[{}]".format(
                            requirement.name, qubit
                        ))
                elif parameter.unit != requirement.unit:
                    issues.append("unit_mismatch:{}@qubit[{}]".format(
                        requirement.name, qubit
                    ))

    return PlatformModelValidationReport(
        model_id=capabilities.model_id,
        device_id=device.device_id,
        issues=tuple(issues),
    )


def validate_platform_model_result(capabilities, device, result):
    """Check a plugin result against its declared model, device and output contract."""
    if not isinstance(capabilities, PlatformModelCapabilities):
        raise TypeError("capabilities must be PlatformModelCapabilities")
    if not isinstance(device, DeviceDigitalTwin):
        raise TypeError("device must be DeviceDigitalTwin")
    if not isinstance(result, PlatformModelResult):
        raise TypeError("result must be PlatformModelResult")
    issues = []
    if result.model_id != capabilities.model_id:
        issues.append("model_id_mismatch")
    if result.model_version != capabilities.version:
        issues.append("model_version_mismatch")
    if result.device_id != device.device_id:
        issues.append("device_id_mismatch")
    if result.platform != capabilities.platform or device.platform != capabilities.platform:
        issues.append("platform_mismatch")

    specs = {item.name: item for item in capabilities.outputs}
    values = {(item.name, item.qubit): item for item in result.outputs}
    for name, spec in specs.items():
        if spec.scope == "device":
            output = values.get((name, None))
            if output is None and spec.required:
                issues.append("missing_output:{}".format(name))
            elif output is not None and output.unit != spec.unit:
                issues.append("output_unit_mismatch:{}".format(name))
        else:
            for qubit in range(device.qubits):
                output = values.get((name, qubit))
                if output is None and spec.required:
                    issues.append("missing_output:{}@qubit[{}]".format(name, qubit))
                elif output is not None and output.unit != spec.unit:
                    issues.append("output_unit_mismatch:{}@qubit[{}]".format(name, qubit))
    for output in result.outputs:
        spec = specs.get(output.name)
        if spec is None:
            issues.append("undeclared_output:{}".format(output.name))
        elif spec.scope == "device" and output.qubit is not None:
            issues.append("output_scope_mismatch:{}".format(output.name))
        elif spec.scope == "qubit" and output.qubit is None:
            issues.append("output_scope_mismatch:{}".format(output.name))
        if output.qubit is not None and output.qubit >= device.qubits:
            issues.append("output_qubit_out_of_range:{}@qubit[{}]".format(
                output.name, output.qubit
            ))

    return PlatformModelValidationReport(
        model_id=capabilities.model_id,
        device_id=device.device_id,
        issues=tuple(issues),
    )
