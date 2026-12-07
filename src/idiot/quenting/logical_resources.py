"""Explicit model-based logical-qubit and physical-resource estimation."""
import math
from dataclasses import dataclass


LOGICAL_RESOURCE_SCHEMA_VERSION = "1.0"
SUPPORTED_LOGICAL_CODE_FAMILIES = frozenset({"rotated_surface_code"})


@dataclass(frozen=True)
class LogicalResourceEstimate:
    """Resource estimate under one fully declared logical-code model."""

    schema_version: str
    code_family: str
    logical_qubits: int
    physical_error_rate: float
    threshold_error_rate: float
    target_block_error_rate: float
    code_distance: int
    estimated_logical_error_per_qubit: float
    estimated_block_error_rate: float
    physical_qubits_per_logical_qubit: int
    total_physical_qubits: int
    physical_to_logical_ratio: float
    target_met: bool
    max_distance_evaluated: int
    model_provenance: str
    assumptions: tuple

    def as_dict(self):
        return {
            "schema_version": self.schema_version,
            "code_family": self.code_family,
            "logical_qubits": self.logical_qubits,
            "physical_error_rate": self.physical_error_rate,
            "threshold_error_rate": self.threshold_error_rate,
            "target_block_error_rate": self.target_block_error_rate,
            "code_distance": self.code_distance,
            "estimated_logical_error_per_qubit": self.estimated_logical_error_per_qubit,
            "estimated_block_error_rate": self.estimated_block_error_rate,
            "physical_qubits_per_logical_qubit": self.physical_qubits_per_logical_qubit,
            "total_physical_qubits": self.total_physical_qubits,
            "physical_to_logical_ratio": self.physical_to_logical_ratio,
            "target_met": self.target_met,
            "max_distance_evaluated": self.max_distance_evaluated,
            "model_provenance": self.model_provenance,
            "assumptions": list(self.assumptions),
        }


def _finite_probability(name, value, *, allow_zero=False):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError("{} must be a finite probability".format(name))
    lower_ok = value >= 0 if allow_zero else value > 0
    if not lower_ok or value >= 1:
        bound = "[0, 1)" if allow_zero else "(0, 1)"
        raise ValueError("{} must be in {}".format(name, bound))
    return float(value)


def _positive_integer(name, value, minimum=1):
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise ValueError("{} must be an integer >= {}".format(name, minimum))
    return value


def estimate_logical_resources(
    logical_qubits,
    physical_error_rate,
    target_block_error_rate,
    *,
    code_family,
    threshold_error_rate,
    logical_error_prefactor,
    area_coefficient,
    linear_coefficient=0.0,
    constant_overhead=0.0,
    min_distance=3,
    max_distance=101,
    model_provenance,
):
    """Estimate rotated-surface-code resources using explicit caller inputs.

    Logical error model per patch:
        p_L(d) = A * (p_phys / p_threshold) ** ((d + 1) / 2)

    Independent logical-patch block estimate:
        p_block = 1 - (1 - p_L) ** logical_qubits

    Per-patch physical-qubit overhead:
        ceil(area_coefficient*d**2 + linear_coefficient*d + constant_overhead)

    This is a transparent scaling model, not a decoder simulation or a
    universal surface-code law. Every calibration/overhead coefficient is
    caller-supplied; no vendor, hardware or code-threshold defaults are used.
    """
    logical_qubits = _positive_integer("logical_qubits", logical_qubits)
    physical_error_rate = _finite_probability(
        "physical_error_rate", physical_error_rate, allow_zero=True
    )
    target_block_error_rate = _finite_probability(
        "target_block_error_rate", target_block_error_rate
    )
    threshold_error_rate = _finite_probability(
        "threshold_error_rate", threshold_error_rate
    )
    if physical_error_rate >= threshold_error_rate:
        raise ValueError("physical_error_rate must be below threshold_error_rate")
    if not isinstance(code_family, str) or code_family not in SUPPORTED_LOGICAL_CODE_FAMILIES:
        raise ValueError(
            "unsupported code_family; supported: {}".format(
                ", ".join(sorted(SUPPORTED_LOGICAL_CODE_FAMILIES))
            )
        )
    if not isinstance(model_provenance, str) or not model_provenance.strip():
        raise ValueError("model_provenance must be a non-empty description")
    if (isinstance(logical_error_prefactor, bool)
            or not isinstance(logical_error_prefactor, (int, float))
            or not math.isfinite(logical_error_prefactor)
            or logical_error_prefactor <= 0):
        raise ValueError("logical_error_prefactor must be finite and positive")
    if (isinstance(area_coefficient, bool)
            or not isinstance(area_coefficient, (int, float))
            or not math.isfinite(area_coefficient)
            or area_coefficient <= 0):
        raise ValueError("area_coefficient must be finite and positive")
    overheads = (linear_coefficient, constant_overhead)
    if any(isinstance(value, bool) or not isinstance(value, (int, float))
           or not math.isfinite(value) or value < 0 for value in overheads):
        raise ValueError("linear_coefficient and constant_overhead must be finite and non-negative")
    min_distance = _positive_integer("min_distance", min_distance, minimum=3)
    max_distance = _positive_integer("max_distance", max_distance, minimum=3)
    if min_distance % 2 == 0 or max_distance % 2 == 0:
        raise ValueError("min_distance and max_distance must be odd")
    if min_distance > max_distance:
        raise ValueError("min_distance must not exceed max_distance")

    ratio = physical_error_rate / threshold_error_rate
    selected = None
    for distance in range(min_distance, max_distance + 1, 2):
        logical_error = (0.0 if physical_error_rate == 0 else
                         float(logical_error_prefactor) *
                         ratio ** ((distance + 1) / 2.0))
        logical_error = min(max(logical_error, 0.0), 1.0)
        block_error = 1.0 - (1.0 - logical_error) ** logical_qubits
        per_patch = int(math.ceil(
            float(area_coefficient) * distance * distance
            + float(linear_coefficient) * distance
            + float(constant_overhead)
        ))
        selected = (distance, logical_error, block_error, per_patch)
        if block_error <= target_block_error_rate:
            break

    distance, logical_error, block_error, per_patch = selected
    total_physical = logical_qubits * per_patch
    return LogicalResourceEstimate(
        LOGICAL_RESOURCE_SCHEMA_VERSION,
        code_family,
        logical_qubits,
        physical_error_rate,
        threshold_error_rate,
        target_block_error_rate,
        distance,
        logical_error,
        block_error,
        per_patch,
        total_physical,
        total_physical / float(logical_qubits),
        block_error <= target_block_error_rate,
        max_distance,
        model_provenance,
        (
            "rotated surface-code scaling model supplied by caller",
            "logical error per patch = A * (p_phys / p_threshold) ** ((d + 1) / 2)",
            "independent logical-patch failure probabilities",
            "per-patch physical-qubit overhead = ceil(area*d^2 + linear*d + constant)",
            "odd code distances are searched in ascending order",
            "not a decoder simulation, threshold validation or hardware resource guarantee",
        ),
    )
