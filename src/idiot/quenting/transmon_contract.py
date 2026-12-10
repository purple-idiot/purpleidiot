"""Structural and runtime contract for transmon spectrum producers and consumers.

Frequencies are E/h in GHz. Conversion to angular frequency is a consumer
responsibility and must be explicit.
"""
import json
import math
from typing import Protocol, runtime_checkable

SUPPORTED_TRANSMON_SPECTRUM_SCHEMA_VERSIONS = frozenset(("1.0",))


@runtime_checkable
class TransmonSpectrum(Protocol):
    """Minimum immutable result surface required by downstream consumers."""

    eigenenergies_GHz: tuple
    transition_frequencies_ghz: tuple
    frequency_unit: str
    converged: bool
    convergence: tuple
    parameters: object
    schema_version: str

    def as_dict(self):
        """Return finite JSON-compatible result and input provenance."""


def validate_transmon_spectrum(value):
    """Validate an object or serialized mapping against the authoritative contract.

    Adjacent transition i must equal E[i+1] - E[i]. This validates internal
    consistency and the declared result envelope; it does not independently
    verify the eigensolver or physical model.
    """
    if isinstance(value, dict):
        document = value
    else:
        required = (
            "eigenenergies_GHz", "transition_frequencies_ghz", "frequency_unit",
            "converged", "convergence", "parameters", "schema_version", "as_dict",
        )
        missing = [name for name in required if not hasattr(value, name)]
        if missing:
            raise TypeError("transmon spectrum is missing contract fields: {}".format(
                ", ".join(missing)))
        serializer = getattr(value, "as_dict", None)
        if not callable(serializer):
            raise TypeError("as_dict must be callable")
        document = serializer()
        if not isinstance(document, dict):
            raise ValueError("as_dict must return a mapping")
        if document.get("schema_version") != value.schema_version:
            raise ValueError("serialized schema_version does not match the result")
        # Check that the serialized values are the same values exposed by the
        # Python-facing object; downstream consumers use this serialized form.
        if tuple(document.get("eigenenergies_GHz", ())) != tuple(value.eigenenergies_GHz):
            raise ValueError("serialized eigenenergies do not match the result")
        if tuple(document.get("transition_frequencies_ghz", ())) != tuple(
                value.transition_frequencies_ghz):
            raise ValueError("serialized transitions do not match the result")

    schema_version = document.get("schema_version")
    if schema_version not in SUPPORTED_TRANSMON_SPECTRUM_SCHEMA_VERSIONS:
        raise ValueError("unsupported transmon spectrum schema_version: {!r}".format(
            schema_version))
    if document.get("frequency_unit") != "GHz":
        raise ValueError("transmon spectrum frequency_unit must be 'GHz' (E/h)")
    if document.get("converged") is not True:
        raise ValueError("transmon spectrum must be numerically converged")

    energies = _finite_sequence(document.get("eigenenergies_GHz"), "eigenenergies_GHz")
    transitions = _finite_sequence(
        document.get("transition_frequencies_ghz"), "transition_frequencies_ghz")
    if len(energies) < 2 or len(transitions) != len(energies) - 1:
        raise ValueError("spectrum requires N levels and N-1 adjacent transitions")
    if any(second <= first for first, second in zip(energies, energies[1:])):
        raise ValueError("eigenenergies_GHz must be strictly increasing")
    if any(item <= 0 for item in transitions):
        raise ValueError("transition frequencies must be positive")
    for index, (first, second, declared) in enumerate(
            zip(energies, energies[1:], transitions)):
        expected = second - first
        if not math.isclose(declared, expected, rel_tol=1e-10, abs_tol=1e-10):
            raise ValueError(
                "transition frequency at index {} does not match adjacent eigenenergy difference".format(
                    index))

    convergence = document.get("convergence")
    if not isinstance(convergence, (tuple, list)) or not convergence:
        raise ValueError("convergence must contain at least one cutoff record")
    parameters = document.get("parameters")
    provenance = (parameters.get("provenance") if isinstance(parameters, dict)
                  else getattr(parameters, "provenance", None))
    if provenance is None:
        provenance = document.get("provenance")
    if not isinstance(provenance, str) or not provenance.strip():
        raise ValueError("transmon parameter provenance must be declared")
    try:
        json.dumps(document, allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise ValueError("spectrum result must be finite JSON-compatible data") from exc
    return value


def _finite_sequence(value, name):
    if not isinstance(value, (tuple, list)) or not value:
        raise ValueError("{} must be a non-empty sequence".format(name))
    normalized = []
    for item in value:
        if isinstance(item, bool) or not isinstance(item, (int, float)) or not math.isfinite(item):
            raise ValueError("{} values must be finite real numbers".format(name))
        normalized.append(float(item))
    return tuple(normalized)
