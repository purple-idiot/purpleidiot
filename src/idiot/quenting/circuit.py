"""Quantum circuit construction with explicit validation."""
import math
from dataclasses import dataclass


@dataclass(frozen=True)
class GateOperation:
    name: str
    targets: tuple
    params: tuple = ()


class Circuit:
    """A small, backend-neutral quantum circuit description."""
    _SINGLE = {"x", "y", "z", "h", "s", "t", "rx", "ry", "rz"}
    _CONTROLLED = {"cx", "cz"}

    def __init__(self, qubits):
        if isinstance(qubits, bool) or not isinstance(qubits, int) or qubits < 1:
            raise ValueError("circuit qubits must be a positive integer")
        self.qubits = qubits
        self.operations = []

    def _target(self, target):
        if isinstance(target, bool) or not isinstance(target, int):
            raise TypeError("qubit index must be an integer")
        if target < 0 or target >= self.qubits:
            raise ValueError("qubit index is outside this circuit")

    def _add(self, name, targets, params=()):
        for target in targets:
            self._target(target)
        if len(set(targets)) != len(targets):
            raise ValueError("a gate cannot target the same qubit twice")
        self.operations.append(GateOperation(name, tuple(targets), tuple(params)))
        return self

    def x(self, q): return self._add("x", (q,))
    def y(self, q): return self._add("y", (q,))
    def z(self, q): return self._add("z", (q,))
    def h(self, q): return self._add("h", (q,))
    def s(self, q): return self._add("s", (q,))
    def t(self, q): return self._add("t", (q,))
    def rx(self, q, theta): return self._rotation("rx", q, theta)
    def ry(self, q, theta): return self._rotation("ry", q, theta)
    def rz(self, q, theta): return self._rotation("rz", q, theta)

    def _rotation(self, name, q, theta):
        if isinstance(theta, bool) or not isinstance(theta, (int, float)) or not math.isfinite(theta):
            raise ValueError("rotation angle must be a finite number")
        return self._add(name, (q,), (float(theta),))

    def cnot(self, control, target): return self._add("cx", (control, target))
    def cx(self, control, target): return self.cnot(control, target)
    def cz(self, control, target): return self._add("cz", (control, target))

    @property
    def depth(self):
        """Greedy circuit depth with gates serialized on shared qubits."""
        last_layer = [0] * self.qubits
        for operation in self.operations:
            layer = 1 + max(last_layer[q] for q in operation.targets)
            for q in operation.targets:
                last_layer[q] = layer
        return max(last_layer) if last_layer else 0

    def count_ops(self):
        counts = {}
        for operation in self.operations:
            counts[operation.name] = counts.get(operation.name, 0) + 1
        return counts

    def draw(self):
        """Return a compact text diagram suitable for terminals and logs."""
        rows = [["q{}: |0>".format(q)] for q in range(self.qubits)]
        for operation in self.operations:
            cells = ["-----"] * self.qubits
            if operation.name in self._SINGLE:
                cells[operation.targets[0]] = "-{}-".format(operation.name.upper())
            else:
                control, target = operation.targets
                cells[control] = "-●---"
                cells[target] = "-{}---".format("X" if operation.name == "cx" else "Z")
            for q in range(self.qubits):
                rows[q].append(cells[q])
        return "\\n".join(" ".join(row) for row in rows)

    def measure_all(self):
        # Measurement is performed by the simulator after all unitary operations.
        return self

    def copy(self):
        duplicate = Circuit(self.qubits)
        duplicate.operations = list(self.operations)
        return duplicate
