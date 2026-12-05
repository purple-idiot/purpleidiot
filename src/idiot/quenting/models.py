"""Validated value objects used by Quenting."""
from dataclasses import dataclass, field
import math
from typing import Dict, Optional, Tuple


SUPPORTED_PLATFORMS = (
    "superconducting", "trapped_ion", "neutral_atom", "silicon_spin", "photonic"
)


@dataclass(frozen=True)
class NoiseModel:
    """Simple stochastic Pauli-channel approximation for circuit experiments."""
    bit_flip: float = 0.0
    phase_flip: float = 0.0

    def __post_init__(self):
        for name in ("bit_flip", "phase_flip"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise TypeError("{} must be numeric".format(name))
            if not 0.0 <= float(value) <= 1.0:
                raise ValueError("{} must be between 0 and 1".format(name))


@dataclass(frozen=True)
class DeviceModel:
    """Platform metadata and declared device parameters; not a physics solver."""
    platform: str
    qubits: int
    connectivity: Tuple[Tuple[int, int], ...] = ()
    t1_us: Optional[float] = None
    t2_us: Optional[float] = None
    gate_error: Optional[float] = None
    readout_error: Optional[float] = None
    metadata: Dict[str, object] = field(default_factory=dict)

    def __post_init__(self):
        if self.platform not in SUPPORTED_PLATFORMS:
            raise ValueError("unsupported platform: {}".format(self.platform))
        if isinstance(self.qubits, bool) or not isinstance(self.qubits, int) or self.qubits < 1:
            raise ValueError("qubits must be a positive integer")
        for name in ("t1_us", "t2_us", "gate_error", "readout_error"):
            value = getattr(self, name)
            if value is not None:
                if isinstance(value, bool) or not isinstance(value, (int, float)):
                    raise TypeError("{} must be numeric".format(name))
                if not math.isfinite(value):
                    raise ValueError("{} must be finite".format(name))
                if value < 0 or (name in ("t1_us", "t2_us") and value == 0):
                    raise ValueError("{} has an invalid value".format(name))
                if name.endswith("error") and value > 1:
                    raise ValueError("{} must not exceed 1".format(name))
        if self.t1_us is not None and self.t2_us is not None and self.t2_us > 2.0 * self.t1_us:
            raise ValueError("t2_us must not exceed 2 * t1_us")
        normalized = []
        for edge in self.connectivity:
            if len(edge) != 2:
                raise ValueError("connectivity entries must be pairs")
            a, b = edge
            if (isinstance(a, bool) or isinstance(b, bool) or
                    not isinstance(a, int) or not isinstance(b, int)):
                raise TypeError("connectivity indices must be integers")
            if a == b or min(a, b) < 0 or max(a, b) >= self.qubits:
                raise ValueError("connectivity references invalid qubits")
            normalized.append((min(a, b), max(a, b)))
        object.__setattr__(self, "connectivity", tuple(sorted(set(normalized))))


@dataclass(frozen=True)
class SimulationResult:
    """Immutable result from a circuit execution."""
    qubit_count: int
    shots: int
    counts: Dict[str, int]
    probabilities: Dict[str, float]
    statevector: Tuple[complex, ...]
    seed: Optional[int] = None

    @property
    def most_likely(self):
        return max(self.counts, key=self.counts.get) if self.counts else None

    def histogram(self, width=32):
        if isinstance(width, bool) or not isinstance(width, int) or width < 1:
            raise ValueError("histogram width must be a positive integer")
        lines = []
        for bitstring, frequency in sorted(self.probabilities.items()):
            bar = "#" * int(round(frequency * width))
            lines.append("{} | {} {:.3f}".format(bitstring, bar, frequency))
        return "\n".join(lines)

    def report(self):
        return {
            "qubits": self.qubit_count,
            "shots": self.shots,
            "counts": dict(self.counts),
            "probabilities": dict(self.probabilities),
            "most_likely": self.most_likely,
            "simulation": "ideal_state_vector_with_optional_pauli_trajectories",
        }


@dataclass(frozen=True)
class DensityNoiseModel:
    """Trace-preserving local channels for density-matrix simulation."""
    amplitude_damping: float = 0.0
    phase_damping: float = 0.0
    depolarizing: float = 0.0

    def __post_init__(self):
        for name in ("amplitude_damping", "phase_damping", "depolarizing"):
            value = getattr(self, name)
            if (isinstance(value, bool) or not isinstance(value, (int, float))
                    or not math.isfinite(value) or not 0.0 <= value <= 1.0):
                raise ValueError("{} must be finite and between 0 and 1".format(name))


@dataclass(frozen=True)
class DensityMatrixResult:
    """Shot-sampled observations and final density operator."""
    qubit_count: int
    shots: int
    counts: Dict[str, int]
    probabilities: Dict[str, float]
    density_matrix: Tuple[Tuple[complex, ...], ...]
    seed: Optional[int] = None

    @property
    def purity(self):
        size = len(self.density_matrix)
        value = sum(
            self.density_matrix[row][col] * self.density_matrix[col][row]
            for row in range(size) for col in range(size)
        )
        return float(value.real)

    def report(self):
        return {
            "qubits": self.qubit_count,
            "shots": self.shots,
            "counts": dict(self.counts),
            "probabilities": dict(self.probabilities),
            "purity": self.purity,
            "simulation": "density_matrix_with_local_kraus_channels",
        }
