"""Dependency-free stabilizer-tableau simulator for Clifford circuits.

Rows represent commuting stabilizer generators as i**phase * X**x * Z**z,
with qubit zero at the least-significant bit of each integer mask.
"""
import random
from dataclasses import dataclass

from .circuit import Circuit


_CLIFFORD_GATES = frozenset({"x", "y", "z", "h", "s", "cx", "cz", "swap"})


def _parity(value):
    parity = 0
    while value:
        value &= value - 1
        parity ^= 1
    return parity


def _multiply_paulis(left, right):
    """Multiply canonical i**p X**x Z**z Pauli rows."""
    lx, lz, lp = left
    rx, rz, rp = right
    phase = (lp + rp + 2 * _parity(lz & rx)) % 4
    return lx ^ rx, lz ^ rz, phase


def _nullspace_dependencies(bitmasks):
    """Return a basis of coefficient masks whose XOR of rows is zero."""
    pivots = {}
    dependencies = []
    for index, mask in enumerate(bitmasks):
        value = mask
        coefficients = 1 << index
        while value:
            pivot = value.bit_length() - 1
            if pivot in pivots:
                basis_value, basis_coefficients = pivots[pivot]
                value ^= basis_value
                coefficients ^= basis_coefficients
            else:
                pivots[pivot] = (value, coefficients)
                break
        if value == 0:
            dependencies.append(coefficients)
    return dependencies


def _solve_affine_gf2(equations, right_hand_sides, variables):
    """Solve A*x=b over GF(2); return one solution and a nullspace basis."""
    pivots = {}
    for mask, rhs in zip(equations, right_hand_sides):
        value = mask
        result = rhs & 1
        while value:
            pivot = value.bit_length() - 1
            if pivot in pivots:
                basis_mask, basis_rhs = pivots[pivot]
                value ^= basis_mask
                result ^= basis_rhs
            else:
                pivots[pivot] = (value, result)
                break
        if value == 0 and result:
            raise ArithmeticError("inconsistent stabilizer measurement constraints")

    particular = 0
    ordered_pivots = sorted(pivots)
    for pivot in ordered_pivots:
        mask, rhs = pivots[pivot]
        bit = rhs ^ _parity((mask ^ (1 << pivot)) & particular)
        if bit:
            particular |= 1 << pivot

    nullspace = []
    for free in range(variables):
        if free in pivots:
            continue
        vector = 1 << free
        for pivot in ordered_pivots:
            mask, _ = pivots[pivot]
            bit = _parity((mask ^ (1 << pivot)) & vector)
            if bit:
                vector |= 1 << pivot
        nullspace.append(vector)
    return particular, tuple(nullspace)


@dataclass(frozen=True)
class StabilizerRunResult:
    """Terminal-shot observations from a stabilizer tableau."""
    qubit_count: int
    shots: int
    counts: dict
    probabilities: dict
    support_size: int
    seed: object = None

    @property
    def most_likely(self):
        return max(self.counts, key=self.counts.get) if self.counts else None

    def report(self):
        return {
            "qubits": self.qubit_count,
            "shots": self.shots,
            "counts": dict(self.counts),
            "probabilities": dict(self.probabilities),
            "support_size": self.support_size,
            "most_likely": self.most_likely,
            "simulation": "stabilizer_tableau",
        }


class StabilizerState:
    """Pure stabilizer state represented by n independent Pauli generators."""

    def __init__(self, qubits, generators):
        self.qubits = qubits
        self.generators = tuple((int(x), int(z), int(phase) % 4)
                                for x, z, phase in generators)
        if len(self.generators) != qubits:
            raise ValueError("a pure stabilizer state requires n generators")
        limit = (1 << qubits) - 1
        for x, z, phase in self.generators:
            if x & ~limit or z & ~limit:
                raise ValueError("stabilizer generator addresses an invalid qubit")
            if (phase & 1) != _parity(x & z):
                raise ValueError("stabilizer generator is not Hermitian")
        for first in range(qubits):
            for second in range(first + 1, qubits):
                x1, z1, _ = self.generators[first]
                x2, z2, _ = self.generators[second]
                if _parity((x1 & z2) ^ (z1 & x2)):
                    raise ValueError("stabilizer generators must commute")

    def _measurement_affine_space(self):
        """Find all Z-basis outcomes as an affine GF(2) solution space."""
        x_masks = [row[0] for row in self.generators]
        dependencies = _nullspace_dependencies(x_masks)
        equations = []
        right_hand_sides = []
        for coefficients in dependencies:
            product = (0, 0, 0)
            for index, generator in enumerate(self.generators):
                if coefficients & (1 << index):
                    product = _multiply_paulis(product, generator)
            x_mask, z_mask, phase = product
            if x_mask:
                raise ArithmeticError("internal stabilizer nullspace error")
            if not z_mask:
                if phase:
                    raise ArithmeticError("stabilizer group contains negative identity")
                continue
            if phase & 1:
                raise ArithmeticError("Z-only stabilizer has a non-real phase")
            equations.append(z_mask)
            right_hand_sides.append((phase // 2) & 1)
        return _solve_affine_gf2(equations, right_hand_sides, self.qubits)

    def measurement_distribution(self, max_qubits=16):
        """Explicitly enumerate the exact Z-basis distribution for small systems."""
        if (isinstance(max_qubits, bool) or not isinstance(max_qubits, int)
                or max_qubits < 1):
            raise ValueError("max_qubits must be a positive integer")
        if self.qubits > max_qubits:
            raise ValueError(
                "distribution expansion refused: {} qubits exceeds max_qubits={}"
                .format(self.qubits, max_qubits)
            )
        particular, nullspace = self._measurement_affine_space()
        support_size = 1 << len(nullspace)
        probability = 1.0 / support_size
        distribution = {}
        for choice in range(support_size):
            basis_index = particular
            for bit, vector in enumerate(nullspace):
                if choice & (1 << bit):
                    basis_index ^= vector
            bitstring = format(basis_index, "0{}b".format(self.qubits))
            distribution[bitstring] = probability
        return distribution

    @property
    def measurement_support_size(self):
        _, nullspace = self._measurement_affine_space()
        return 1 << len(nullspace)

    def _sample_index(self, rng, particular, nullspace):
        basis_index = particular
        choice = rng.getrandbits(len(nullspace))
        for bit, vector in enumerate(nullspace):
            if choice & (1 << bit):
                basis_index ^= vector
        return basis_index


class StabilizerSimulator:
    """Pure-state stabilizer simulator for Clifford-only circuits.

    Uses a dependency-free binary tableau and exact affine-space terminal
    measurement. Non-Clifford gates, noise and mid-circuit measurement are
    rejected rather than approximated.
    """

    supported_gates = _CLIFFORD_GATES

    def __init__(self, max_qubits=256):
        if isinstance(max_qubits, bool) or not isinstance(max_qubits, int) or max_qubits < 1:
            raise ValueError("max_qubits must be a positive integer")
        self.max_qubits = max_qubits

    @staticmethod
    def _apply_single(generators, qubit, name):
        mask = 1 << qubit
        updated = []
        for x, z, phase in generators:
            x_bit = 1 if x & mask else 0
            z_bit = 1 if z & mask else 0
            if name == "h":
                phase = (phase + 2 * x_bit * z_bit) % 4
                if x_bit != z_bit:
                    x ^= mask
                    z ^= mask
            elif name == "s":
                phase = (phase + x_bit) % 4
                if x_bit:
                    z ^= mask
            elif name == "x":
                phase = (phase + 2 * z_bit) % 4
            elif name == "z":
                phase = (phase + 2 * x_bit) % 4
            elif name == "y":
                phase = (phase + 2 * (x_bit ^ z_bit)) % 4
            else:
                raise ValueError("unsupported Clifford gate: {}".format(name))
            updated.append((x, z, phase))
        generators[:] = updated

    @staticmethod
    def _apply_cx(generators, control, target):
        control_mask = 1 << control
        target_mask = 1 << target
        updated = []
        for x, z, phase in generators:
            if x & control_mask:
                x ^= target_mask
            if z & target_mask:
                z ^= control_mask
            updated.append((x, z, phase))
        generators[:] = updated

    @classmethod
    def _apply_operation(cls, generators, operation):
        name = operation.name
        if name in {"x", "y", "z", "h", "s"}:
            cls._apply_single(generators, operation.targets[0], name)
        elif name == "cx":
            cls._apply_cx(generators, *operation.targets)
        elif name == "cz":
            control, target = operation.targets
            cls._apply_single(generators, target, "h")
            cls._apply_cx(generators, control, target)
            cls._apply_single(generators, target, "h")
        elif name == "swap":
            first, second = operation.targets
            first_mask, second_mask = 1 << first, 1 << second
            updated = []
            for x, z, phase in generators:
                if bool(x & first_mask) != bool(x & second_mask):
                    x ^= first_mask | second_mask
                if bool(z & first_mask) != bool(z & second_mask):
                    z ^= first_mask | second_mask
                updated.append((x, z, phase))
            generators[:] = updated
        else:
            raise ValueError(
                "unsupported non-Clifford or unknown gate {!r}; supported gates: {}"
                .format(name, ", ".join(sorted(_CLIFFORD_GATES)))
            )

    def state(self, circuit):
        if not isinstance(circuit, Circuit):
            raise TypeError("circuit must be a Circuit")
        if circuit.qubits > self.max_qubits:
            raise ValueError(
                "circuit exceeds stabilizer simulator max_qubits={}".format(
                    self.max_qubits
                )
            )
        generators = [(0, 1 << qubit, 0) for qubit in range(circuit.qubits)]
        for operation in circuit.operations:
            if operation.name not in _CLIFFORD_GATES:
                raise ValueError(
                    "unsupported non-Clifford or unknown gate {!r}; supported gates: {}"
                    .format(operation.name, ", ".join(sorted(_CLIFFORD_GATES)))
                )
            self._apply_operation(generators, operation)
        return StabilizerState(circuit.qubits, generators)

    def run(self, circuit, shots=1024, seed=None):
        if isinstance(shots, bool) or not isinstance(shots, int) or shots < 1:
            raise ValueError("shots must be a positive integer")
        if seed is not None and (
                isinstance(seed, bool) or not isinstance(seed, int) or seed < 0):
            raise ValueError("seed must be a non-negative integer or None")
        state = self.state(circuit)
        particular, nullspace = state._measurement_affine_space()
        rng = random.Random(seed)
        counts = {}
        for _ in range(shots):
            basis_index = state._sample_index(rng, particular, nullspace)
            bitstring = format(basis_index, "0{}b".format(state.qubits))
            counts[bitstring] = counts.get(bitstring, 0) + 1
        probabilities = {
            bitstring: count / shots for bitstring, count in counts.items()
        }
        return StabilizerRunResult(
            state.qubits, shots, counts, probabilities,
            1 << len(nullspace), seed
        )
