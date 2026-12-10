"""Ideal single-transmon charge-basis spectrum model.

The Hamiltonian is H/h = 4 EC (n-ng)^2 - EJ cos(phi), expressed in GHz.
The cosine term is represented in a truncated integer-charge basis and the
lowest eigenvalues are found from the symmetric tridiagonal Sturm sequence.
This is a circuit-level model, not an EM extraction or fabricated-device model.
"""
import math
from dataclasses import dataclass


@dataclass(frozen=True)
class TransmonSpectrum:
    EJ_GHz: float
    EC_GHz: float
    charge_offset: float
    charge_cutoff: int
    energies_GHz: tuple
    transition_frequencies_GHz: tuple
    anharmonicity_GHz: float
    convergence_error_GHz: float
    converged: bool
    model: str = "ideal_cosine_charge_basis"

    def as_dict(self):
        return {
            "model": self.model,
            "EJ_GHz": self.EJ_GHz,
            "EC_GHz": self.EC_GHz,
            "charge_offset": self.charge_offset,
            "charge_cutoff": self.charge_cutoff,
            "energies_GHz": list(self.energies_GHz),
            "transition_frequencies_GHz": list(self.transition_frequencies_GHz),
            "anharmonicity_GHz": self.anharmonicity_GHz,
            "anharmonicity_MHz": self.anharmonicity_GHz * 1000.0,
            "convergence_error_GHz": self.convergence_error_GHz,
            "converged": self.converged,
            "scope": "ideal_single_transmon_circuit_model_not_em_or_fabrication_validation",
        }


def _finite_positive(name, value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
        raise ValueError("{} must be finite and positive".format(name))
    return float(value)


def _finite(name, value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError("{} must be finite".format(name))
    return float(value)


def _sturm_count(diagonal, off_diagonal, energy):
    tiny = 1e-300
    pivot = diagonal[0] - energy
    if abs(pivot) < tiny:
        pivot = -tiny
    count = int(pivot < 0)
    for index in range(1, len(diagonal)):
        pivot = diagonal[index] - energy - (off_diagonal[index - 1] ** 2) / pivot
        if abs(pivot) < tiny:
            pivot = -tiny
        if pivot < 0:
            count += 1
    return count


def _lowest_charge_basis_eigenvalues(EJ_GHz, EC_GHz, charge_offset,
                                     charge_cutoff, levels, tolerance=1e-13):
    charges = range(-charge_cutoff, charge_cutoff + 1)
    diagonal = [4.0 * EC_GHz * (charge - charge_offset) ** 2 for charge in charges]
    off_diagonal = [-EJ_GHz / 2.0] * (len(diagonal) - 1)
    lower = min(
        diagonal[index]
        - (abs(off_diagonal[index - 1]) if index else 0.0)
        - (abs(off_diagonal[index]) if index < len(off_diagonal) else 0.0)
        for index in range(len(diagonal))
    )
    upper = max(
        diagonal[index]
        + (abs(off_diagonal[index - 1]) if index else 0.0)
        + (abs(off_diagonal[index]) if index < len(off_diagonal) else 0.0)
        for index in range(len(diagonal))
    )
    margin = max(1.0, abs(lower), abs(upper)) * 1e-12
    lower -= margin
    upper += margin
    eigenvalues = []
    for level in range(levels):
        low, high = lower, upper
        for _ in range(200):
            midpoint = (low + high) / 2.0
            if _sturm_count(diagonal, off_diagonal, midpoint) <= level:
                low = midpoint
            else:
                high = midpoint
            if high - low <= tolerance * max(1.0, abs(midpoint)):
                break
        eigenvalues.append((low + high) / 2.0)
    return tuple(eigenvalues)


def transmon_spectrum(EJ_GHz, EC_GHz, charge_offset=0.0,
                     charge_cutoff=16, levels=4,
                     convergence_tolerance_GHz=1e-8):
    """Calculate low-lying transmon energies and check charge-basis convergence.

    EJ and EC are frequencies in GHz (energy divided by Planck's constant).
    The Hamiltonian includes only the ideal charging and Josephson terms.
    """
    EJ = _finite_positive("EJ_GHz", EJ_GHz)
    EC = _finite_positive("EC_GHz", EC_GHz)
    ng = _finite("charge_offset", charge_offset)
    tolerance = _finite_positive("convergence_tolerance_GHz", convergence_tolerance_GHz)
    if isinstance(charge_cutoff, bool) or not isinstance(charge_cutoff, int) or charge_cutoff < 4:
        raise ValueError("charge_cutoff must be an integer of at least four")
    if isinstance(levels, bool) or not isinstance(levels, int) or levels < 3:
        raise ValueError("levels must be an integer of at least three")
    if levels > 2 * charge_cutoff + 1:
        raise ValueError("levels exceed the charge-basis dimension")

    base = _lowest_charge_basis_eigenvalues(EJ, EC, ng, charge_cutoff, levels)
    refined = _lowest_charge_basis_eigenvalues(EJ, EC, ng, charge_cutoff + 4, levels)
    base_transitions = tuple(base[index] - base[0] for index in range(1, levels))
    refined_transitions = tuple(refined[index] - refined[0] for index in range(1, levels))
    convergence_error = max(
        abs(first - second) for first, second in zip(base_transitions, refined_transitions)
    )
    anharmonicity = refined[2] - 2.0 * refined[1] + refined[0]
    return TransmonSpectrum(
        EJ, EC, ng, charge_cutoff + 4, refined, refined_transitions,
        anharmonicity, convergence_error,
        convergence_error <= tolerance,
    )


__all__ = ["TransmonSpectrum", "transmon_spectrum"]
