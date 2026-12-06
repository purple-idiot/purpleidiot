"""Provider-neutral simulation backend contracts and capability discovery.

Dense adapters report analytical complex128 payload estimates. Sparse, MPS and
stabilizer adapters mark state-dependent memory estimates as unknown; memory-capped
selection rejects unknown estimates rather than treating them as zero bytes.
"""
from dataclasses import dataclass
from typing import Protocol, Tuple

from .circuit import Circuit
from .density import DensityMatrixSimulator
from .simulator import StateVectorSimulator
from .sparse import SparseStateVectorSimulator
from .stabilizer import StabilizerSimulator


_COMPLEX128_BYTES = 16
_SUPPORTED_OPERATIONS = tuple(sorted(
    Circuit._SINGLE | Circuit._CONTROLLED | {"swap"}
))


@dataclass(frozen=True)
class BackendCapabilities:
    """Declarative features and limits advertised by one simulation backend."""

    name: str
    simulator_kind: str
    max_qubits: int
    supported_operations: Tuple[str, ...]
    noise_models: Tuple[str, ...] = ()
    returns_statevector: bool = False
    returns_density_matrix: bool = False
    deterministic_seed: bool = True
    mid_circuit_measurement: bool = False

    def __post_init__(self):
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("backend name must be a non-empty string")
        if self.simulator_kind not in (
            "statevector", "density_matrix", "sparse_statevector",
            "matrix_product_state", "stabilizer",
        ):
            raise ValueError("unsupported simulator_kind")
        if isinstance(self.max_qubits, bool) or not isinstance(self.max_qubits, int) or self.max_qubits < 1:
            raise ValueError("max_qubits must be a positive integer")
        if not self.supported_operations or any(
            operation not in _SUPPORTED_OPERATIONS for operation in self.supported_operations
        ):
            raise ValueError("supported_operations contains an unknown or empty operation set")
        if len(set(self.supported_operations)) != len(self.supported_operations):
            raise ValueError("supported_operations must not contain duplicates")
        if any(not isinstance(item, str) or not item.strip() for item in self.noise_models):
            raise ValueError("noise_models must contain non-empty strings")


@dataclass(frozen=True)
class ResourceEstimate:
    """Analytical payload estimate with an explicit estimate-kind label."""

    backend_name: str
    simulator_kind: str
    qubits: int
    operation_count: int
    circuit_depth: int
    state_elements: int
    theoretical_payload_bytes: int
    memory_limit_bytes: int = 0
    estimate_kind: str = "dense_complex128_payload"

    @property
    def within_memory_limit(self):
        if not self.memory_limit_bytes:
            return True
        if self.estimate_kind.startswith("unknown"):
            return False
        return self.theoretical_payload_bytes <= self.memory_limit_bytes


class SimulationBackend(Protocol):
    """Minimal backend interface; implementations may wrap local or remote engines."""

    @property
    def capabilities(self) -> BackendCapabilities:
        ...

    def estimate_resources(self, circuit: Circuit, memory_limit_bytes: int = 0) -> ResourceEstimate:
        ...

    def run(self, circuit: Circuit, shots: int = 1024, noise=None,
            seed=None, readout_error: float = 0.0):
        ...


class _DenseBackend:
    def __init__(self, name, simulator_kind, max_qubits, simulator, noise_models):
        self._simulator = simulator
        self._capabilities = BackendCapabilities(
            name=name,
            simulator_kind=simulator_kind,
            max_qubits=max_qubits,
            supported_operations=_SUPPORTED_OPERATIONS,
            noise_models=noise_models,
            returns_statevector=simulator_kind == "statevector",
            returns_density_matrix=simulator_kind == "density_matrix",
        )

    @property
    def capabilities(self):
        return self._capabilities

    def _validate_circuit(self, circuit):
        if not isinstance(circuit, Circuit):
            raise TypeError("circuit must be a Circuit")
        if circuit.qubits > self.capabilities.max_qubits:
            raise ValueError(
                "circuit exceeds backend {} max_qubits={}".format(
                    self.capabilities.name, self.capabilities.max_qubits
                )
            )
        unsupported = sorted(set(
            operation.name for operation in circuit.operations
        ) - set(self.capabilities.supported_operations))
        if unsupported:
            raise ValueError("backend does not support operations: {}".format(", ".join(unsupported)))

    def estimate_resources(self, circuit, memory_limit_bytes=0):
        self._validate_circuit(circuit)
        if (isinstance(memory_limit_bytes, bool) or
                not isinstance(memory_limit_bytes, int) or memory_limit_bytes < 0):
            raise ValueError("memory_limit_bytes must be a non-negative integer")
        if self.capabilities.simulator_kind == "statevector":
            elements = 1 << circuit.qubits
        else:
            dimension = 1 << circuit.qubits
            elements = dimension * dimension
        return ResourceEstimate(
            backend_name=self.capabilities.name,
            simulator_kind=self.capabilities.simulator_kind,
            qubits=circuit.qubits,
            operation_count=len(circuit.operations),
            circuit_depth=circuit.depth,
            state_elements=elements,
            theoretical_payload_bytes=elements * _COMPLEX128_BYTES,
            memory_limit_bytes=memory_limit_bytes,
        )


class StateVectorBackend(_DenseBackend):
    """Backend adapter for the built-in pure-state trajectory simulator."""

    def __init__(self, simulator=None, name="statevector"):
        simulator = simulator or StateVectorSimulator()
        if not isinstance(simulator, StateVectorSimulator):
            raise TypeError("simulator must be a StateVectorSimulator")
        super().__init__(
            name, "statevector", simulator.max_qubits, simulator, ("pauli_trajectory",)
        )

    def run(self, circuit, shots=1024, noise=None, seed=None, readout_error=0.0):
        self._validate_circuit(circuit)
        return self._simulator.run(
            circuit, shots=shots, noise=noise, seed=seed, readout_error=readout_error
        )


class DensityMatrixBackend(_DenseBackend):
    """Backend adapter for the built-in dense Kraus-channel simulator."""

    def __init__(self, simulator=None, name="density_matrix"):
        simulator = simulator or DensityMatrixSimulator()
        if not isinstance(simulator, DensityMatrixSimulator):
            raise TypeError("simulator must be a DensityMatrixSimulator")
        super().__init__(
            name, "density_matrix", simulator.max_qubits, simulator, ("kraus_local",)
        )

    def run(self, circuit, shots=1024, noise=None, seed=None, readout_error=0.0):
        self._validate_circuit(circuit)
        return self._simulator.run(
            circuit, shots=shots, noise=noise, seed=seed, readout_error=readout_error
        )



class _SpecializedBackend:
    """Adapter base for simulators whose memory depends on state support/entanglement."""

    def __init__(self, name, simulator_kind, simulator, supported_operations,
                 noise_models=()):
        self._simulator = simulator
        self._capabilities = BackendCapabilities(
            name=name,
            simulator_kind=simulator_kind,
            max_qubits=simulator.max_qubits,
            supported_operations=tuple(sorted(supported_operations)),
            noise_models=noise_models,
        )

    @property
    def capabilities(self):
        return self._capabilities

    def _validate_circuit(self, circuit):
        if not isinstance(circuit, Circuit):
            raise TypeError("circuit must be a Circuit")
        if circuit.qubits > self.capabilities.max_qubits:
            raise ValueError(
                "circuit exceeds backend {} max_qubits={}".format(
                    self.capabilities.name, self.capabilities.max_qubits
                )
            )
        unsupported = sorted(
            {operation.name for operation in circuit.operations}
            - set(self.capabilities.supported_operations)
        )
        if unsupported:
            raise ValueError(
                "backend does not support operations: {}".format(", ".join(unsupported))
            )

    def estimate_resources(self, circuit, memory_limit_bytes=0):
        self._validate_circuit(circuit)
        if (isinstance(memory_limit_bytes, bool) or
                not isinstance(memory_limit_bytes, int) or memory_limit_bytes < 0):
            raise ValueError("memory_limit_bytes must be a non-negative integer")
        return ResourceEstimate(
            backend_name=self.capabilities.name,
            simulator_kind=self.capabilities.simulator_kind,
            qubits=circuit.qubits,
            operation_count=len(circuit.operations),
            circuit_depth=circuit.depth,
            state_elements=0,
            theoretical_payload_bytes=0,
            memory_limit_bytes=memory_limit_bytes,
            estimate_kind="unknown_state_dependent",
        )


class SparseBackend(_SpecializedBackend):
    """Backend adapter for exact sparse state-vector simulation."""

    def __init__(self, simulator=None, name="sparse_statevector"):
        simulator = simulator or SparseStateVectorSimulator()
        if not isinstance(simulator, SparseStateVectorSimulator):
            raise TypeError("simulator must be a SparseStateVectorSimulator")
        super().__init__(
            name, "sparse_statevector", simulator, _SUPPORTED_OPERATIONS,
            ("pauli_trajectory",),
        )

    def run(self, circuit, shots=1024, noise=None, seed=None, readout_error=0.0):
        self._validate_circuit(circuit)
        return self._simulator.run(
            circuit, shots=shots, noise=noise, seed=seed,
            readout_error=readout_error,
        )


class StabilizerBackend(_SpecializedBackend):
    """Backend adapter for dependency-free Clifford stabilizer simulation."""

    def __init__(self, simulator=None, name="stabilizer"):
        simulator = simulator or StabilizerSimulator()
        if not isinstance(simulator, StabilizerSimulator):
            raise TypeError("simulator must be a StabilizerSimulator")
        super().__init__(
            name, "stabilizer", simulator, StabilizerSimulator.supported_gates
        )

    def run(self, circuit, shots=1024, noise=None, seed=None, readout_error=0.0):
        self._validate_circuit(circuit)
        if noise is not None:
            raise ValueError("stabilizer backend does not support noise models")
        if readout_error != 0.0:
            raise ValueError("stabilizer backend does not support readout error")
        return self._simulator.run(circuit, shots=shots, seed=seed)


class MPSBackend(_SpecializedBackend):
    """Backend adapter for optional NumPy-backed MPS simulation."""

    def __init__(self, simulator=None, name="mps"):
        from .mps import MPSSimulator
        simulator = simulator or MPSSimulator()
        if not isinstance(simulator, MPSSimulator):
            raise TypeError("simulator must be an MPSSimulator")
        super().__init__(
            name, "matrix_product_state", simulator, _SUPPORTED_OPERATIONS
        )

    def run(self, circuit, shots=1024, noise=None, seed=None, readout_error=0.0):
        self._validate_circuit(circuit)
        if noise is not None:
            raise ValueError("MPS backend does not support noise models")
        if readout_error != 0.0:
            raise ValueError("MPS backend does not support readout error")
        return self._simulator.run(circuit, shots=shots, seed=seed)


class BackendRegistry:
    """Small explicit registry; selection never silently changes execution."""

    def __init__(self):
        self._backends = {}

    def register(self, backend):
        capabilities = getattr(backend, "capabilities", None)
        if not isinstance(capabilities, BackendCapabilities):
            raise TypeError("backend must expose BackendCapabilities")
        if not callable(getattr(backend, "run", None)):
            raise TypeError("backend must implement run()")
        if not callable(getattr(backend, "estimate_resources", None)):
            raise TypeError("backend must implement estimate_resources()")
        if capabilities.name in self._backends:
            raise ValueError("backend already registered: {}".format(capabilities.name))
        self._backends[capabilities.name] = backend
        return backend

    def get(self, name):
        try:
            return self._backends[name]
        except KeyError:
            raise KeyError("unknown simulation backend: {}".format(name))

    def available(self):
        return tuple(self._backends[name].capabilities for name in sorted(self._backends))

    def select(self, qubits, required_operations=(), noise_model=None,
               memory_limit_bytes=0, backend_name=None):
        if isinstance(qubits, bool) or not isinstance(qubits, int) or qubits < 1:
            raise ValueError("qubits must be a positive integer")
        candidates = (
            (self.get(backend_name),) if backend_name is not None
            else tuple(self._backends[name] for name in sorted(self._backends))
        )
        required = set(required_operations)
        for backend in candidates:
            caps = backend.capabilities
            if qubits > caps.max_qubits or not required.issubset(caps.supported_operations):
                continue
            if noise_model is not None and noise_model not in caps.noise_models:
                continue
            if memory_limit_bytes:
                # The estimate is based on the backend's dense complex128 representation.
                estimate_circuit = Circuit(qubits)
                estimate = backend.estimate_resources(
                    estimate_circuit, memory_limit_bytes=memory_limit_bytes
                )
                if not estimate.within_memory_limit:
                    continue
            return backend
        raise LookupError("no registered backend satisfies the requested capabilities and limits")


def create_default_backend_registry(include_mps=False):
    """Return a fresh registry of dependency-free backends.

    MPS is opt-in because constructing it requires the optional NumPy extra.
    """
    if not isinstance(include_mps, bool):
        raise TypeError("include_mps must be a boolean")
    registry = BackendRegistry()
    registry.register(StateVectorBackend())
    registry.register(DensityMatrixBackend())
    registry.register(SparseBackend())
    registry.register(StabilizerBackend())
    if include_mps:
        registry.register(MPSBackend())
    return registry
