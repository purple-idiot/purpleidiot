"""Charge-basis spectrum solver for a single transmon.

The Hamiltonian is H/h = 4 (EC/h) (n-ng)^2 - (EJ/h)/2
sum_n (|n><n+1| + |n+1><n|), represented in the truncated integer
charge basis. Input and output energy units are GHz (energy divided by Planck's
constant), and ``offset_charge_e`` is in units of the elementary charge.

This is a numerical model, not device characterization or physical validation.
"""
from dataclasses import dataclass
import math

TRANSMON_SPECTRUM_SCHEMA_VERSION = "1.0"


def _positive_finite(name, value, allow_zero=False):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError("{} must be a finite number".format(name))
    if value < 0 or (not allow_zero and value == 0):
        raise ValueError("{} must be {}".format(name, "non-negative" if allow_zero else "positive"))
    return float(value)


def _finite(name, value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError("{} must be a finite number".format(name))
    return float(value)


@dataclass(frozen=True)
class TransmonParameters:
    """Declared transmon parameters; provenance is caller-supplied and retained."""
    EJ_GHz: float
    EC_GHz: float
    offset_charge_e: float = 0.0
    provenance: str = ""
    charge_cutoff: int = 8

    def __post_init__(self):
        object.__setattr__(self, "EJ_GHz", _positive_finite("EJ_GHz", self.EJ_GHz, allow_zero=True))
        object.__setattr__(self, "EC_GHz", _positive_finite("EC_GHz", self.EC_GHz))
        offset = _finite("offset_charge_e", self.offset_charge_e)
        object.__setattr__(self, "offset_charge_e", offset)
        if not isinstance(self.provenance, str) or not self.provenance.strip():
            raise ValueError("provenance must identify the parameter source")
        object.__setattr__(self, "provenance", self.provenance.strip())
        if isinstance(self.charge_cutoff, bool) or not isinstance(self.charge_cutoff, int) or self.charge_cutoff < 1:
            raise ValueError("charge_cutoff must be a positive integer")


@dataclass(frozen=True)
class CutoffConvergence:
    """Numerical evidence comparing consecutive charge-basis truncations."""
    charge_cutoff: int
    eigenenergies_GHz: tuple
    max_level_change_GHz: float = None
    max_off_diagonal_GHz: float = 0.0

    def as_dict(self):
        return {
            "charge_cutoff": self.charge_cutoff,
            "eigenenergies_GHz": list(self.eigenenergies_GHz),
            "max_level_change_GHz": self.max_level_change_GHz,
            "max_off_diagonal_GHz": self.max_off_diagonal_GHz,
        }


@dataclass(frozen=True)
class TransmonSpectrum:
    """Computed eigenenergies and explicit truncation/convergence evidence."""
    parameters: TransmonParameters
    eigenenergies_GHz: tuple
    transition_frequencies_GHz: tuple
    anharmonicity_GHz: float
    convergence_tolerance_GHz: float
    converged: bool
    convergence: tuple
    eigensolver_tolerance_GHz: float

    @property
    def schema_version(self):
        return TRANSMON_SPECTRUM_SCHEMA_VERSION

    @property
    def transition_frequencies_ghz(self):
        """Adjacent 0→1, 1→2, … transition frequencies in GHz."""
        return self.transition_frequencies_GHz

    @property
    def frequency_unit(self):
        return "GHz"

    def as_dict(self):
        return {
            "schema_version": self.schema_version,
            "model": "single_transmon_charge_basis",
            "energy_unit": "GHz (E/h)",
            "frequency_unit": self.frequency_unit,
            "charge_unit": "elementary_charge",
            "parameters": {
                "EJ_GHz": self.parameters.EJ_GHz,
                "EC_GHz": self.parameters.EC_GHz,
                "offset_charge_e": self.parameters.offset_charge_e,
                "charge_cutoff": self.parameters.charge_cutoff,
                "provenance": self.parameters.provenance,
            },
            "eigenenergies_GHz": list(self.eigenenergies_GHz),
            "transition_frequencies_ghz": list(self.transition_frequencies_ghz),
            "anharmonicity_GHz": self.anharmonicity_GHz,
            "convergence_tolerance_GHz": self.convergence_tolerance_GHz,
            "converged": self.converged,
            "eigensolver_tolerance_GHz": self.eigensolver_tolerance_GHz,
            "convergence": [item.as_dict() for item in self.convergence],
        }


def _jacobi_eigenvalues(matrix, tolerance):
    """Diagonalize a real symmetric matrix by cyclic Jacobi rotations."""
    a = [row[:] for row in matrix]
    size = len(a)
    max_sweeps = max(30, size * 2)
    for _ in range(max_sweeps):
        largest = 0.0
        for p in range(size - 1):
            for q in range(p + 1, size):
                apq = a[p][q]
                largest = max(largest, abs(apq))
                if abs(apq) <= tolerance:
                    continue
                tau = (a[q][q] - a[p][p]) / (2.0 * apq)
                t = (1.0 if tau >= 0 else -1.0) / (abs(tau) + math.sqrt(1.0 + tau * tau))
                c = 1.0 / math.sqrt(1.0 + t * t)
                s = t * c
                app, aqq = a[p][p], a[q][q]
                a[p][p] = app - t * apq
                a[q][q] = aqq + t * apq
                a[p][q] = a[q][p] = 0.0
                for k in range(size):
                    if k == p or k == q:
                        continue
                    akp, akq = a[k][p], a[k][q]
                    a[k][p] = a[p][k] = c * akp - s * akq
                    a[k][q] = a[q][k] = s * akp + c * akq
        # A fresh scan avoids relying on the pre-rotation ``largest`` value.
        residual = max((abs(a[p][q]) for p in range(size - 1) for q in range(p + 1, size)), default=0.0)
        if residual <= tolerance:
            return tuple(sorted(a[index][index] for index in range(size))), residual
    raise ArithmeticError("Jacobi eigensolver did not converge within {} sweeps".format(max_sweeps))


def _hamiltonian(parameters, cutoff):
    charges = range(-cutoff, cutoff + 1)
    matrix = [[0.0 for _ in charges] for _ in charges]
    for index, charge in enumerate(charges):
        matrix[index][index] = 4.0 * parameters.EC_GHz * (charge - parameters.offset_charge_e) ** 2
        if index + 1 < len(matrix):
            matrix[index][index + 1] = matrix[index + 1][index] = -parameters.EJ_GHz / 2.0
    return matrix


def solve_transmon_spectrum(parameters, levels=4, convergence_tolerance_GHz=1e-9,
                            max_charge_cutoff=None, eigensolver_tolerance_GHz=1e-12):
    """Compute low-lying eigenlevels, increasing charge cutoff to check convergence.

    ``max_charge_cutoff`` defaults to the input cutoff plus 8. The returned
    ``converged`` flag is true only when every requested level changes by no
    more than the requested tolerance between consecutive truncations.
    Energies are absolute eigenvalues of H/h, not leading-order estimates.
    """
    if not isinstance(parameters, TransmonParameters):
        raise TypeError("parameters must be TransmonParameters")
    if isinstance(levels, bool) or not isinstance(levels, int) or levels < 2:
        raise ValueError("levels must be an integer of at least 2")
    conv_tol = _positive_finite("convergence_tolerance_GHz", convergence_tolerance_GHz)
    solver_tol = _positive_finite("eigensolver_tolerance_GHz", eigensolver_tolerance_GHz)
    max_cutoff = parameters.charge_cutoff + 8 if max_charge_cutoff is None else max_charge_cutoff
    if isinstance(max_cutoff, bool) or not isinstance(max_cutoff, int) or max_cutoff < parameters.charge_cutoff:
        raise ValueError("max_charge_cutoff must be an integer >= charge_cutoff")
    if 2 * parameters.charge_cutoff + 1 < levels:
        raise ValueError("charge basis dimension is smaller than requested levels")

    history = []
    previous = None
    converged = False
    cutoff = parameters.charge_cutoff
    energies = None
    while cutoff <= max_cutoff:
        all_energies, residual = _jacobi_eigenvalues(_hamiltonian(parameters, cutoff), solver_tol)
        energies = all_energies[:levels]
        change = None if previous is None else max(abs(a - b) for a, b in zip(energies, previous))
        history.append(CutoffConvergence(cutoff, energies, change, residual))
        if change is not None and change <= conv_tol:
            converged = True
            break
        previous = energies
        cutoff += 1

    transitions = tuple(energies[index + 1] - energies[index] for index in range(levels - 1))
    anharmonicity = transitions[1] - transitions[0]
    return TransmonSpectrum(
        parameters, energies, transitions, anharmonicity, conv_tol,
        converged, tuple(history), solver_tol,
    )
