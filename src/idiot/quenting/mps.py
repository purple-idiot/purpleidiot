"""Exact, no-truncation matrix-product-state circuit simulation.

NumPy is an optional dependency and is imported only when an MPS simulator is
constructed. Site order follows public qubit order: site 0 is the LSB.
"""
import math


def _numpy():
    try:
        import numpy
    except ImportError as exc:
        raise ImportError(
            "MPS simulation requires the optional NumPy dependency; "
            "install with 'pip install purple-idiot[mps]'"
        ) from exc
    return numpy


class MPSState:
    """An immutable-by-convention MPS snapshot with explicit dense conversion."""

    def __init__(self, tensors):
        np = _numpy()
        self._tensors = tuple(np.array(tensor, dtype=complex, copy=True)
                              for tensor in tensors)
        self.qubits = len(self._tensors)
        if self.qubits < 1:
            raise ValueError("an MPS must contain at least one site")
        for index, tensor in enumerate(self._tensors):
            if tensor.ndim != 3 or tensor.shape[1] != 2:
                raise ValueError("each MPS site must have shape (left, 2, right)")
            if index == 0 and tensor.shape[0] != 1:
                raise ValueError("the first MPS left boundary dimension must be one")
            if index == self.qubits - 1 and tensor.shape[2] != 1:
                raise ValueError("the last MPS right boundary dimension must be one")
            if index and self._tensors[index - 1].shape[2] != tensor.shape[0]:
                raise ValueError("neighboring MPS bond dimensions do not match")
            if not np.all(np.isfinite(tensor)):
                raise ValueError("MPS tensors must contain finite values")

    @property
    def bond_dimensions(self):
        return tuple(tensor.shape[2] for tensor in self._tensors[:-1])

    def amplitude(self, basis_index):
        """Return one computational-basis amplitude without dense expansion."""
        if isinstance(basis_index, bool) or not isinstance(basis_index, int):
            raise TypeError("basis_index must be an integer")
        if basis_index < 0 or basis_index >= (1 << self.qubits):
            raise ValueError("basis_index is outside this MPS register")
        np = _numpy()
        vector = self._tensors[0][0, (basis_index >> 0) & 1, :]
        for site in range(1, self.qubits):
            bit = (basis_index >> site) & 1
            vector = np.dot(vector, self._tensors[site][:, bit, :])
        return complex(vector[0])

    def norm_squared(self):
        """Contract the MPS transfer matrices without expanding the state."""
        np = _numpy()
        environment = np.ones((1, 1), dtype=complex)
        for tensor in self._tensors:
            environment = np.einsum(
                "ab,api,bpj->ij", environment, tensor.conjugate(), tensor
            )
        return float(environment[0, 0].real)

    def to_statevector(self, max_qubits=16):
        """Explicitly expand to a dense vector, guarded by a qubit limit."""
        if (isinstance(max_qubits, bool) or not isinstance(max_qubits, int)
                or max_qubits < 1):
            raise ValueError("max_qubits must be a positive integer")
        if self.qubits > max_qubits:
            raise ValueError(
                "dense conversion refused: {} qubits exceeds max_qubits={}".format(
                    self.qubits, max_qubits
                )
            )
        np = _numpy()
        result = np.zeros(1 << self.qubits, dtype=complex)
        for index in range(len(result)):
            result[index] = self.amplitude(index)
        return tuple(complex(value) for value in result)


class MPSSimulator:
    """Exact MPS evolution for single-site and adjacent two-site gates.

    This Q2.2b implementation never truncates singular values. If an explicit
    maximum bond dimension is exceeded, it raises instead of approximating.
    Non-adjacent two-qubit gates and terminal sampling are added in later steps.
    """

    def __init__(self, max_qubits=64, max_bond_dimension=None):
        if isinstance(max_qubits, bool) or not isinstance(max_qubits, int) or max_qubits < 1:
            raise ValueError("max_qubits must be a positive integer")
        if (max_bond_dimension is not None and
                (isinstance(max_bond_dimension, bool) or
                 not isinstance(max_bond_dimension, int) or max_bond_dimension < 1)):
            raise ValueError("max_bond_dimension must be a positive integer or None")
        self.max_qubits = max_qubits
        self.max_bond_dimension = max_bond_dimension
        self._np = _numpy()

    @staticmethod
    def _initial_tensors(qubits, np):
        tensors = []
        for _ in range(qubits):
            site = np.zeros((1, 2, 1), dtype=complex)
            site[0, 0, 0] = 1.0 + 0j
            tensors.append(site)
        return tensors

    @staticmethod
    def _two_site_operator(name, control, target, first_site):
        np = _numpy()
        operator = np.zeros((2, 2, 2, 2), dtype=complex)
        for first_in in range(2):
            for second_in in range(2):
                first_out, second_out = first_in, second_in
                if name == "cx":
                    control_bit = first_in if control == first_site else second_in
                    if control_bit:
                        if target == first_site:
                            first_out ^= 1
                        else:
                            second_out ^= 1
                elif name == "cz":
                    if first_in and second_in:
                        operator[first_in, second_in, first_in, second_in] = -1.0
                        continue
                elif name == "swap":
                    first_out, second_out = second_in, first_in
                else:
                    raise ValueError("unsupported two-site operation: {}".format(name))
                operator[first_out, second_out, first_in, second_in] = 1.0
        return operator

    def _apply_single(self, tensors, qubit, operation):
        np = self._np
        matrix = self._single_matrix(operation.name, operation.params)
        site = tensors[qubit]
        tensors[qubit] = np.einsum("oi,lir->lor", np.asarray(matrix, dtype=complex), site)

    @staticmethod
    def _single_matrix(name, params):
        # Reuse the dense simulator's canonical gate definitions.
        from .simulator import StateVectorSimulator
        return StateVectorSimulator._single_matrix(name, params)

    def _apply_adjacent(self, tensors, operation):
        np = self._np
        first, second = sorted(operation.targets)
        if second != first + 1:
            raise ValueError(
                "Q2.2b supports adjacent two-qubit gates only; "
                "non-adjacent routing is scheduled for Q2.2d"
            )
        if operation.name == "cx":
            control, target = operation.targets
        else:
            control = target = None
        operator = self._two_site_operator(operation.name, control, target, first)
        left_site, right_site = tensors[first], tensors[second]
        theta = np.einsum("lpm,mqr->lpqr", left_site, right_site)
        theta = np.einsum("abij,lijr->labr", operator, theta)
        left_bond, _, _, right_bond = theta.shape
        matrix = theta.reshape(left_bond * 2, 2 * right_bond)
        u, singular_values, vh = np.linalg.svd(matrix, full_matrices=False)
        rank = max(1, int(np.count_nonzero(singular_values)))
        u = u[:, :rank]
        singular_values = singular_values[:rank]
        vh = vh[:rank, :]
        if (self.max_bond_dimension is not None and
                rank > self.max_bond_dimension):
            raise ValueError(
                "exact MPS evolution requires bond dimension {}; configured limit is {}. "
                "No truncation was performed.".format(rank, self.max_bond_dimension)
            )
        tensors[first] = u.reshape(left_bond, 2, rank)
        tensors[second] = (singular_values[:, None] * vh).reshape(rank, 2, right_bond)

    def state(self, circuit):
        """Evolve a circuit and return its MPS representation."""
        from .circuit import Circuit
        if not isinstance(circuit, Circuit):
            raise TypeError("circuit must be a Circuit")
        if circuit.qubits > self.max_qubits:
            raise ValueError(
                "circuit exceeds MPS simulator max_qubits={}".format(self.max_qubits)
            )
        tensors = self._initial_tensors(circuit.qubits, self._np)
        for operation in circuit.operations:
            if operation.name in Circuit._SINGLE:
                self._apply_single(tensors, operation.targets[0], operation)
            elif operation.name in {"cx", "cz", "swap"}:
                self._apply_adjacent(tensors, operation)
            else:
                raise ValueError("unsupported operation: {}".format(operation.name))
        state = MPSState(tensors)
        norm = state.norm_squared()
        if not math.isfinite(norm) or not math.isclose(
                norm, 1.0, rel_tol=1e-9, abs_tol=1e-9):
            raise ArithmeticError(
                "MPS evolution lost normalization (norm squared={})".format(norm)
            )
        return state

    def statevector(self, circuit, max_qubits=16):
        """Convenience dense cross-check; explicit and guarded by max_qubits."""
        return self.state(circuit).to_statevector(max_qubits=max_qubits)
