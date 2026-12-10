"""Structural contract for transmon spectrum producers and consumers.

This module deliberately depends only on Python's standard library. It lets a
device solver and a simulation adapter evolve in separate packages/branches
without coupling Quenting's general Hamiltonian or pulse APIs to one solver.
Frequencies are reported as E/h in GHz; conversion to angular frequency is a
consumer responsibility and must be explicit.
"""
import math
from typing import Protocol, runtime_checkable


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
    """Validate the shared result contract and return ``value`` unchanged.

    A converged result is required for simulation integration. This checks the
    result envelope only; it does not independently verify the eigensolver.
    """
    required = (
        "eigenenergies_GHz", "transition_frequencies_ghz", "frequency_unit",
        "converged", "convergence", "parameters", "schema_version", "as_dict",
    )
    missing = [name for name in required if not hasattr(value, name)]
    if missing:
        raise TypeError("transmon spectrum is missing contract fields: {}".format(
            ", ".join(missing)))
    if value.frequency_unit != "GHz":
        raise ValueError("transmon spectrum frequency_unit must be 'GHz' (E/h)")
    if value.converged is not True:
        raise ValueError("transmon spectrum must be numerically converged")
    energies = _finite_sequence(value.eigenenergies_GHz, "eigenenergies_GHz")
    transitions = _finite_sequence(value.transition_frequencies_ghz,
                                   "transition_frequencies_ghz")
    if len(energies) < 2 or len(transitions) != len(energies) - 1:
        raise ValueError("spectrum requires N levels and N-1 adjacent transitions")
    if any(second <= first for first, second in zip(energies, energies[1:])):
        raise ValueError("eigenenergies_GHz must be strictly increasing")
    if any(item <= 0 for item in transitions):
        raise ValueError("transition frequencies must be positive")
    if not isinstance(value.convergence, (tuple, list)) or not value.convergence:
        raise ValueError("convergence must contain at least one cutoff record")
    provenance = getattr(value.parameters, "provenance", None)
    if not isinstance(provenance, str) or not provenance.strip():
        raise ValueError("transmon parameter provenance must be declared")
    if not callable(value.as_dict):
        raise TypeError("as_dict must be callable")
    document = value.as_dict()
    if not isinstance(document, dict) or not document:
        raise ValueError("as_dict must return a non-empty object")
    if document.get("schema_version") != value.schema_version:
        raise ValueError("serialized schema_version does not match the result")
    try:
        import json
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
