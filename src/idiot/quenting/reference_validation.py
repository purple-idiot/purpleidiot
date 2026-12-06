"""Compare platform-model outputs with versioned reference datasets.

This module reports exact-unit numeric differences and preserves uncertainty
metadata. It does not convert units, combine uncertainties, infer confidence,
or claim physical validation from a passing software comparison.
"""
from dataclasses import asdict, dataclass

from .device_model import _finite_number, _non_empty
from .platform_model import (
    PlatformModelCapabilities,
    PlatformModelResult,
    validate_platform_model_result,
)
from .reference_data import ReferenceDataset


@dataclass(frozen=True)
class ReferenceOutputMapping:
    """Map one reference parameter scope to one model output scope."""

    reference_name: str
    output_name: str
    unit: str
    qubit: int = None
    absolute_tolerance: float = None

    def __post_init__(self):
        object.__setattr__(self, "reference_name", _non_empty("reference_name", self.reference_name))
        object.__setattr__(self, "output_name", _non_empty("output_name", self.output_name))
        object.__setattr__(self, "unit", _non_empty("unit", self.unit))
        if self.qubit is not None and (
            isinstance(self.qubit, bool) or not isinstance(self.qubit, int) or self.qubit < 0
        ):
            raise ValueError("qubit must be a non-negative integer")
        if self.absolute_tolerance is not None:
            object.__setattr__(
                self, "absolute_tolerance",
                _finite_number("absolute_tolerance", self.absolute_tolerance),
            )

    def as_dict(self):
        return asdict(self)


@dataclass(frozen=True)
class ReferenceValueComparison:
    """One mapped model/reference pair; tolerance is only applied if declared."""

    reference_name: str
    output_name: str
    qubit: int
    unit: str
    reference_value: float
    model_value: float
    difference: float
    absolute_difference: float
    absolute_tolerance: float = None
    within_tolerance: bool = None
    reference_uncertainty: float = None
    model_uncertainty: float = None

    def as_dict(self):
        return asdict(self)


@dataclass(frozen=True)
class ReferenceValidationReport:
    """Auditable comparison envelope retaining dataset/model uncertainty context."""

    dataset_id: str
    dataset_version: str
    dataset_source: str
    model_id: str
    model_version: str
    device_id: str
    platform: str
    reference_uncertainty_semantics: str
    reference_coverage_factor: float
    model_uncertainty_semantics: str
    model_coverage_factor: float
    comparisons: tuple
    issues: tuple = ()

    @property
    def valid(self):
        return not self.issues

    @property
    def tolerance_passed(self):
        """Return None unless every comparison has an explicit tolerance."""
        if not self.comparisons or any(
            item.within_tolerance is None for item in self.comparisons
        ):
            return None
        return all(item.within_tolerance for item in self.comparisons)

    def as_dict(self):
        payload = asdict(self)
        payload["valid"] = self.valid
        payload["tolerance_passed"] = self.tolerance_passed
        return payload


def validate_platform_model_against_reference(
    capabilities, device, result, dataset, mappings
):
    """Compare a plugin result with a reference dataset using explicit mappings.

    Every dataset parameter and every model output must be mapped exactly once.
    Names, qubit scopes and unit strings must match the explicit mapping. No
    conversion, uncertainty propagation or tolerance inference is performed.
    """
    if not isinstance(capabilities, PlatformModelCapabilities):
        raise TypeError("capabilities must be PlatformModelCapabilities")
    if not isinstance(result, PlatformModelResult):
        raise TypeError("result must be PlatformModelResult")
    if not isinstance(dataset, ReferenceDataset):
        raise TypeError("dataset must be ReferenceDataset")
    if not isinstance(mappings, (tuple, list)):
        raise TypeError("mappings must be a tuple or list of ReferenceOutputMapping values")
    mappings = tuple(mappings)
    if any(not isinstance(item, ReferenceOutputMapping) for item in mappings):
        raise TypeError("mappings must contain ReferenceOutputMapping values")

    issues = []
    if dataset.platform != capabilities.platform:
        issues.append("reference_platform_mismatch")
    if result.platform != dataset.platform:
        issues.append("result_reference_platform_mismatch")

    contract_report = validate_platform_model_result(capabilities, device, result)
    issues.extend(contract_report.issues)

    reference_by_key = {(item.name, item.qubit): item for item in dataset.parameters}
    output_by_key = {(item.name, item.qubit): item for item in result.outputs}
    mapped_references = set()
    mapped_outputs = set()
    comparisons = []

    for mapping in mappings:
        reference_key = (mapping.reference_name, mapping.qubit)
        output_key = (mapping.output_name, mapping.qubit)
        if reference_key in mapped_references:
            issues.append("duplicate_reference_mapping:{}@{}".format(
                mapping.reference_name, mapping.qubit
            ))
            continue
        if output_key in mapped_outputs:
            issues.append("duplicate_output_mapping:{}@{}".format(
                mapping.output_name, mapping.qubit
            ))
            continue
        mapped_references.add(reference_key)
        mapped_outputs.add(output_key)

        reference = reference_by_key.get(reference_key)
        output = output_by_key.get(output_key)
        if reference is None:
            issues.append("missing_reference:{}@{}".format(
                mapping.reference_name, mapping.qubit
            ))
            continue
        if output is None:
            issues.append("missing_model_output:{}@{}".format(
                mapping.output_name, mapping.qubit
            ))
            continue
        if reference.unit != mapping.unit:
            issues.append("reference_mapping_unit_mismatch:{}@{}".format(
                mapping.reference_name, mapping.qubit
            ))
            continue
        if output.unit != mapping.unit:
            issues.append("model_mapping_unit_mismatch:{}@{}".format(
                mapping.output_name, mapping.qubit
            ))
            continue

        difference = output.value - reference.value
        absolute_difference = abs(difference)
        tolerance = mapping.absolute_tolerance
        within = None if tolerance is None else absolute_difference <= tolerance
        comparisons.append(ReferenceValueComparison(
            reference_name=reference.name,
            output_name=output.name,
            qubit=reference.qubit,
            unit=reference.unit,
            reference_value=reference.value,
            model_value=output.value,
            difference=difference,
            absolute_difference=absolute_difference,
            absolute_tolerance=tolerance,
            within_tolerance=within,
            reference_uncertainty=reference.uncertainty,
            model_uncertainty=output.uncertainty,
        ))

    missing_references = set(reference_by_key) - mapped_references
    missing_outputs = set(output_by_key) - mapped_outputs
    for name, qubit in sorted(missing_references, key=lambda item: (item[0], -1 if item[1] is None else item[1])):
        issues.append("unmapped_reference:{}@{}".format(name, qubit))
    for name, qubit in sorted(missing_outputs, key=lambda item: (item[0], -1 if item[1] is None else item[1])):
        issues.append("unmapped_model_output:{}@{}".format(name, qubit))

    return ReferenceValidationReport(
        dataset_id=dataset.dataset_id,
        dataset_version=dataset.version,
        dataset_source=dataset.source,
        model_id=result.model_id,
        model_version=result.model_version,
        device_id=result.device_id,
        platform=result.platform,
        reference_uncertainty_semantics=dataset.uncertainty_semantics,
        reference_coverage_factor=dataset.coverage_factor,
        model_uncertainty_semantics=result.uncertainty_semantics,
        model_coverage_factor=result.coverage_factor,
        comparisons=tuple(comparisons),
        issues=tuple(issues),
    )
