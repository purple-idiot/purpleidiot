# Quenting Simulation Backends

## Purpose

Quenting exposes a provider-neutral simulation backend contract so callers can inspect capabilities, estimate dense-state memory requirements and explicitly choose an execution engine. The default registry wraps the dense state-vector, density-matrix, sparse state-vector and stabilizer simulators. MPS can be registered explicitly because it requires the optional NumPy extra.

This is a software interface. It does not imply GPU acceleration, tensor-network execution, remote execution or physical QPU access.

## Public API

```python
from idiot import quenting

registry = quenting.create_default_backend_registry()
for capability in registry.available():
    print(capability.name, capability.simulator_kind, capability.max_qubits)

backend = registry.select(
    qubits=2,
    required_operations=("h", "cx"),
    noise_model="kraus_local",
)
circuit = quenting.Circuit(2).h(0).cx(0, 1)
estimate = backend.estimate_resources(circuit, memory_limit_bytes=1_000_000)
if estimate.within_memory_limit:
    result = backend.run(circuit, shots=2048, seed=7)
```

## Contract

A backend provides:

- `capabilities`: immutable `BackendCapabilities` with a stable name, simulator kind, qubit limit, supported operations, noise-model identifiers and result/measurement feature flags.
- `estimate_resources(circuit, memory_limit_bytes=0)`: a `ResourceEstimate` with qubit count, operation count, circuit depth, state element count, payload size and `estimate_kind`.
- `run(circuit, shots=1024, noise=None, seed=None, readout_error=0.0)`: execution through the selected engine.

`BackendRegistry` rejects duplicate names and objects that do not implement the contract. Its `select` method filters by qubit count, required operations, noise-model identifier, optional memory budget and optional exact backend name. Selection returns a backend; it does not execute a circuit or silently fall back after an execution error.

## Built-in adapters

| Backend | Noise identifier | Representation | Default qubit cap |
|---|---|---|---:|
| `statevector` | `pauli_trajectory` | Dense complex amplitudes | 30 |
| `density_matrix` | `kraus_local` | Dense complex matrix | 10 |
| `sparse_statevector` | `pauli_trajectory` | Sparse basis-index/amplitude map | 30 |
| `stabilizer` | None | Binary Clifford tableau | 256 |
| `mps` (explicit opt-in) | None | Matrix-product state tensors | 64 |

Use `create_default_backend_registry(include_mps=True)` to register MPS. This explicit request imports the optional NumPy dependency; the default registry does not.

The adapters preserve distinct noise contracts: `NoiseModel` for stochastic Pauli trajectories and `DensityNoiseModel` for local Kraus channels. Sparse supports Pauli-trajectory noise; MPS and stabilizer reject noise and readout error. Stabilizer rejects non-Clifford operations.

## Resource estimate semantics

Dense payload estimates assume 16 bytes per complex128 value:

- State vector: (16 \times 2^n) bytes.
- Dense density matrix: (16 \times 4^n) bytes.

These are analytical array-payload estimates only. The current pure-Python implementations use Python containers and Python complex objects, so actual process memory can be substantially higher. The estimate excludes interpreter/object overhead, temporary workspaces, allocator fragmentation, noise trajectories, result counts and other process memory. Sparse, MPS and stabilizer estimates are marked `unknown_state_dependent` because memory depends on sparse support, MPS bond dimensions or tableau/Python representation. A registry memory-capped selection rejects unknown estimates instead of interpreting zero reported payload as zero memory. A passing dense memory-budget check is therefore not a guarantee that a process will fit in RAM.

## Extension rules

Future CPU, GPU, sparse, stabilizer, tensor-network and remote simulator adapters should:

1. Declare exact operation, noise, measurement and result capabilities.
2. Reject unsupported circuits clearly rather than silently approximating them.
3. State whether output is exact, stochastic or approximate and expose approximation controls.
4. Provide resource estimates appropriate to their representation and label assumptions.
5. Preserve deterministic-seed behavior where supported and declare when it is not.
6. Add cross-backend equivalence tests for shared supported subsets.
7. Keep optional vendor/runtime dependencies outside the core import path.

## Current limitations

The registry does not imply GPU, remote or physical-QPU support. Mid-circuit measurement and noise on MPS/stabilizer remain unsupported. GPU acceleration is separately specified in `quenting-gpu.md` and requires a real GPU runner before implementation can be verified.
