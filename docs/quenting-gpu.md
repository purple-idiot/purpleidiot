# Quenting Optional GPU Simulator — Q2.4 Design Contract

Status: optional acceleration design contract; Quenting core and all CPU simulators are hardware-independent  
Core compatibility: Python 3.9+; Quenting core remains dependency-free  
Candidate provider: CuPy on NVIDIA CUDA; final CUDA runtime and wheel matrix must be pinned before implementation

## Goal and boundary

Add an explicitly selected GPU-accelerated dense state-vector simulator behind a separately installable extra. The GPU backend must not change existing CPU, sparse, MPS or stabilizer behavior. It must not silently fall back to CPU when a GPU is absent or unsupported.

A concrete GPU provider may target NVIDIA CUDA through CuPy as one optional adapter. AMD/ROCm, Apple Metal, multi-GPU distribution and GPU MPS are separate optional providers. None is required for the framework.

## Proposed public API

```python
from idiot import quenting

simulator = quenting.GPUStateVectorSimulator(
    device_id=0,
    max_qubits=28,
    dtype="complex128",
)
result = simulator.run(circuit, shots=1024, seed=7)
```

The public API is provisional pending implementation review and actual GPU acceptance. Device discovery must be explicit (for example, `available_devices()`) and report device name, memory capacity and supported compute/runtime information. Construction on a CPU-only host must raise a clear `GPUUnavailableError`; no CPU fallback.

## Optional installation

CuPy binary wheels are tied to CUDA major/runtime families. Do not add CuPy to core dependencies and do not publish one ambiguous `gpu` extra until the supported CUDA family is selected. Candidate install extras should be version-specific (for example, CUDA 12.x and CUDA 13.x) and must declare compatible CuPy versions. Validate the selected wheel against the actual driver/runtime combination before release.

Importing `idiot.quenting` must not import CuPy. Requesting the GPU backend without the matching optional extra must raise an actionable install error.

## Execution contract

- Start with the dense state-vector backend only; supported gates should match the existing CPU state-vector simulator.
- Keep the state on device through gate application and measurement probability calculation. Host transfers must be explicit and measurable.
- Preserve Quenting's q0-is-LSB basis convention and existing result/count bitstring format.
- Enforce `max_qubits` and an analytical complex128 payload guard before device allocation. Device free-memory checks are advisory and must not be presented as guaranteed allocation success.
- Use explicit device selection. Never change the user's selected device implicitly.
- Use deterministic seeded sampling with a documented RNG policy; document whether seed reproducibility is guaranteed only within a given CuPy/CUDA version.
- Return the same semantic result fields as the CPU simulator where possible; include backend/device/runtime metadata separately.
- No implicit precision reduction, approximate kernels or CPU fallback.

## CI and validation tiers

**CPU-only CI (Python 3.9–3.13):**
- Quenting import remains successful without CuPy.
- GPU backend request without CuPy gives the documented install error.
- CuPy installed but no usable CUDA device gives a clear unavailable-device error.
- Capability reporting and memory-guard validation work without allocating a GPU state.
- CPU simulator tests remain unchanged.

**Real GPU CI (required before calling Q2.4 implemented/verified):**
- Run on a declared NVIDIA GPU, driver and CUDA runtime.
- Compare X/Y/Z/H/S/T/RX/RY/RZ/CX/CZ/SWAP outputs against CPU statevector results on small circuits.
- Verify normalization, probability conservation, bit ordering, seeded sampling semantics and host/device transfer behavior.
- Test allocation-limit errors and device cleanup.
- Benchmark representative circuit families with environment metadata and report both transfer-inclusive and device-resident timings.
- Do not claim speedup unless measured on the named hardware and compared with the same CPU circuit/settings.

## Decisions still required

1. Select the NVIDIA GPU model and target CUDA major/runtime available for CI and deployment.
2. Pin the matching CuPy package and supported version range.
3. Decide whether GPU execution is required in the user's target environment or is an optional developer workstation capability.

A provider-specific GPU adapter may be implemented when its runtime/package target is selected. Real GPU execution remains unverified until tested on that provider's supported environment. This does not block Quenting's core roadmap, CPU-only installation, or later software phases.
