"""Rectangular rotating-frame pulse sequences for small quantum systems."""
import math
from dataclasses import dataclass


@dataclass(frozen=True)
class Pulse:
    target: int
    amplitude_rad_per_us: float
    duration_us: float
    phase_rad: float = 0.0
    detuning_rad_per_us: float = 0.0

    def __post_init__(self):
        if isinstance(self.target, bool) or not isinstance(self.target, int) or self.target < 0:
            raise ValueError("pulse target must be a non-negative qubit index")
        for name in ("amplitude_rad_per_us", "duration_us", "phase_rad", "detuning_rad_per_us"):
            value = getattr(self, name)
            if (isinstance(value, bool) or not isinstance(value, (int, float))
                    or not math.isfinite(value)):
                raise ValueError("{} must be finite".format(name))
        if self.duration_us <= 0:
            raise ValueError("pulse duration must be positive")


class PulseSequence:
    def __init__(self, qubits):
        if isinstance(qubits, bool) or not isinstance(qubits, int) or qubits < 1:
            raise ValueError("pulse sequence qubits must be a positive integer")
        self.qubits = qubits
        self.pulses = []

    def add(self, pulse):
        if not isinstance(pulse, Pulse):
            raise TypeError("pulse must be a Pulse")
        if pulse.target >= self.qubits:
            raise ValueError("pulse target is outside the sequence")
        self.pulses.append(pulse)
        return self


@dataclass(frozen=True)
class PulseResult:
    statevector: tuple
    pulse_count: int
    duration_us: float
    norm: float


class PulseSimulator:
    """Exact single-qubit rectangular-pulse evolution in a rotating frame.

    Pulses are applied sequentially. Simultaneous drives, cross-resonance,
    leakage levels, shaped envelopes, crosstalk and hardware calibration are
    outside this initial model.
    """
    def __init__(self, max_qubits=20):
        if isinstance(max_qubits, bool) or not isinstance(max_qubits, int) or max_qubits < 1:
            raise ValueError("max_qubits must be a positive integer")
        self.max_qubits = max_qubits

    @staticmethod
    def _apply(state, qubit, matrix):
        mask = 1 << qubit
        for base in range(len(state)):
            if base & mask:
                continue
            other = base | mask
            a, b = state[base], state[other]
            state[base] = matrix[0][0] * a + matrix[0][1] * b
            state[other] = matrix[1][0] * a + matrix[1][1] * b

    @staticmethod
    def _unitary(pulse):
        omega = pulse.amplitude_rad_per_us
        detuning = pulse.detuning_rad_per_us
        magnitude = math.sqrt(omega * omega + detuning * detuning)
        if magnitude == 0:
            return ((1 + 0j, 0j), (0j, 1 + 0j))
        nx = omega * math.cos(pulse.phase_rad) / magnitude
        ny = omega * math.sin(pulse.phase_rad) / magnitude
        nz = detuning / magnitude
        half_angle = magnitude * pulse.duration_us / 2.0
        cosine = math.cos(half_angle)
        sine = -1j * math.sin(half_angle)
        return (
            (cosine + sine * nz, sine * complex(nx, -ny)),
            (sine * complex(nx, ny), cosine - sine * nz),
        )

    def run(self, sequence, initial_state=None):
        if not isinstance(sequence, PulseSequence):
            raise TypeError("sequence must be a PulseSequence")
        if sequence.qubits > self.max_qubits:
            raise ValueError("pulse sequence exceeds simulator max_qubits={}".format(self.max_qubits))
        dimension = 1 << sequence.qubits
        if initial_state is None:
            state = [0j] * dimension
            state[0] = 1 + 0j
        else:
            state = [complex(value) for value in initial_state]
            if len(state) != dimension:
                raise ValueError("initial statevector length does not match pulse sequence")
            norm = sum(abs(value) ** 2 for value in state)
            if not math.isclose(norm, 1.0, rel_tol=1e-7, abs_tol=1e-7):
                raise ValueError("initial statevector must be normalized")
        for pulse in sequence.pulses:
            self._apply(state, pulse.target, self._unitary(pulse))
        norm = sum(abs(value) ** 2 for value in state)
        if not math.isclose(norm, 1.0, rel_tol=1e-7, abs_tol=1e-7):
            raise ArithmeticError("pulse simulation lost state normalization")
        return PulseResult(tuple(state), len(sequence.pulses),
                           sum(pulse.duration_us for pulse in sequence.pulses), norm)
