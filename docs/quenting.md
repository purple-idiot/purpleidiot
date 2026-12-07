# Quenting — Quantum Engineering Toolkit

Quenting is an independent, opt-in quantum engineering module in Purple Idiot. Its public entry point is `from idiot import quenting`. It has no TACTO imports, runtime dependency, inheritance or workflow coupling.

Quenting currently provides small-system quantum circuit simulation, mathematical state analysis, validated hardware-family parameter schemas, parametric layout planning, fabrication traveler drafts, virtual-lab and host-supplied measurement interfaces, yield/reliability analysis, production-evidence checks, and a local Studio workbench.

## Quick start

```python
from idiot import quenting

project = quenting.Project("QuantumProcessor")
chip = project.chip(
    "QP-01",
    platform="superconducting",
    qubits=2,
    connectivity=((0, 1),),
)

circuit = chip.circuit()
circuit.h(0).cnot(0, 1)

result = chip.simulate(circuit, shots=2048, seed=42)
print(result.report())
print(result.histogram())
print(circuit.draw())
```

Qubit 0 is the least-significant bit in the simulator's internal state index. Displayed bitstrings are zero-padded with the most-significant qubit at the left. `quenting.Quantum()` is an alias for `Project()`; `Chip("name")` is also available for direct single-chip use.

## Circuit model and state-vector simulator

Supported gates:

- Single-qubit: X, Y, Z, H, S, T, RX, RY, RZ.
- Two-qubit: CNOT/CX, CZ and SWAP.
- Circuit inspection: `depth`, `count_ops()`, `draw()`.
- Shot sampling: seeded execution, observed counts/frequencies and final state vector.
- Gate noise: stochastic Pauli bit-flip and phase-flip trajectories.
- Readout noise: optional per-bit classical readout-flip probability from `DeviceModel.readout_error`.

The state-vector simulator defaults to a 20-qubit cap because its memory and execution cost grow exponentially. It is intended for small circuits, education and algorithm prototyping.

## Density-matrix simulator

Use the density-matrix backend for small noisy systems:

```python
from idiot import quenting

circuit = quenting.Circuit(2).h(0).cnot(0, 1)
noise = quenting.DensityNoiseModel(
    amplitude_damping=0.01,
    phase_damping=0.02,
    depolarizing=0.005,
)
result = quenting.DensityMatrixSimulator().run(
    circuit, shots=2048, noise=noise, seed=7
)
print(result.report())
print("Purity:", result.purity)
```

The dense simulator applies local trace-preserving Kraus channels for amplitude damping, phase damping and depolarizing noise. It defaults to a five-qubit cap because dense density matrices require O(4^n) storage. Noise parameters are explicit user inputs, not automatically calibrated hardware properties. The chip facade exposes `chip.density_simulator()` and `chip.simulate_density(...)`.

## Hamiltonian dynamics and state analysis

```python
from idiot import quenting

chip = quenting.Chip("SpinModel", qubits=1)
hamiltonian = chip.hamiltonian().add_term(1.0, ((0, "Z"),))
initial_state = (1 + 0j, 0j)
evolved = chip.simulate_dynamics(
    hamiltonian, initial_state, duration=0.5, steps=200
)
print(evolved.initial_energy, evolved.final_energy)
```

The matrix-free Hamiltonian supports real-coefficient Pauli sums and fourth-order Runge–Kutta integration of the Schrödinger equation. Users should perform integration-step convergence checks.

State-analysis helpers:

- `bloch_vector(statevector)` and `density_bloch_vector(density_matrix)`.
- `state_fidelity(first, second)` for normalized pure states.
- `entanglement_entropy(statevector, qubit=0)` for one selected qubit reduced from a pure multi-qubit state.

The entropy helper is not a general mixed-state entanglement measure.

## Circuit optimization

`circuit.optimize()` returns a new circuit and an `OptimizationReport`; the source circuit is not mutated. The initial rewrite set cancels adjacent self-inverse X/Y/Z/H/CNOT/CZ gates, combines adjacent same-axis rotations, and simplifies adjacent T/T and S/S pairs. This is a conservative local pass, not a globally optimal compiler or topology-aware transpiler.

## Hardware-family parameter schemas

`chip.configure_platform(**parameters)` validates and stores a parameter record for the chip's selected architecture. The supported schemas are:

| Platform | Example declared parameters |
| --- | --- |
| Superconducting | EJ/EC, resonator frequency, coupling, T1/T2 |
| Trapped ion | Ion species, trap frequency, Rabi rate, heating rate |
| Neutral atom | Atom species, wavelength, Rabi frequency, detuning, blockade radius |
| Silicon spin | Material, valley splitting, exchange coupling, magnetic field |
| Photonic | Wavelength, transmission, indistinguishability, detector efficiency, propagation loss |

The superconducting schema exposes the approximate transmon transition-frequency expression `sqrt(8 * EJ * EC) - EC` for GHz-valued EJ/EC inputs. These schemas validate and preserve declared engineering parameters; they are not full platform Hamiltonians, electromagnetic/optical solvers or calibrated device models.

## Parametric chip layout

```python
from idiot import quenting

chip = quenting.Chip("QP-02", qubits=2)
layout = chip.layout(width_um=400, height_um=240, min_spacing_um=10)
layout.place_qubit("q0", 80, 120, diameter_um=24)
layout.place_qubit("q1", 180, 120, diameter_um=24)
layout.connect("c01", "q0", "q1", width_um=3)

print(chip.layout_report().as_dict())
layout.export_json("layout.json")
layout.export_svg("layout.svg")
```

Generic checks cover circular-footprint bounds and minimum spacing. `chip.design()` includes layout geometry and declared qubit-count checks when a layout is attached. This is a technology-neutral planning aid, not a mask editor, GDSII/OASIS generator, foundry PDK or DRC/LVS sign-off.

## Fabrication, laboratory and production workflows

- `chip.fabrication_plan()` creates a process-traveler draft with ordered, validated process-step records. It does not control fabrication equipment.
- `chip.virtual_lab()` runs software circuit simulations.
- `ExperimentRunner` requires an explicitly supplied `LabBackend` for real measurements. Without a backend, it fails rather than inventing physical measurements.
- `YieldAnalyzer` computes observed die yield, failure-code counts and Wilson 95% confidence bounds from supplied `DieOutcome` records.
- `ReliabilityAnalyzer` summarizes supplied exposure hours, failures and observed MTBF. With zero observed failures, MTBF is reported as unavailable rather than infinite.
- `ProductionReadiness` evaluates a human-supplied evidence checklist for process review, physical characterization, reliability, quality-system review, foundry qualification and independent approval.

These are engineering records and evidence checks. They do not fabricate chips, operate instruments, certify reliability, qualify a foundry or authorize mass production.

## Studio workbench

When the optional local Studio host is running:

- Open `/quenting` for circuit entry, platform selection, state-vector/density-matrix simulation, shot counts and state summaries.
- The layout planner accepts qubit placements and couplers and returns generic geometry/design reports plus an SVG preview.
- `GET /api/quenting/platforms` lists supported architecture identifiers.
- `POST /api/quenting/simulate` executes a validated local circuit simulation.
- `POST /api/quenting/layout` validates a parametric layout and returns an SVG planning preview.

The workbench never connects to physical quantum hardware.

## Development and testing

Run focused tests:

```bash
python -m unittest discover -s tests -p 'test_quenting.py' -v
python -m unittest discover -s tests -p 'test_studio_server.py' -v
```

Run the complete repository suite:

```bash
python -m unittest discover -s tests -v
```

The package is dependency-free for core simulation and targets Python 3.9–3.13. Studio requires the optional `studio` extra.

## Explicit limitations and future work

Not yet implemented: calibrated platform Hamiltonians, pulse-level control, full superconducting/ion-trap/neutral-atom/silicon-spin/photonic physical solvers, topology-aware routing, foundry PDK integration, GDSII/OASIS generation, process-specific DRC/LVS, actual fabrication integration, vendor instrument adapters, hardware calibration, measured physical characterization, accelerated-life qualification and production certification.

A passing software simulation or generic design check does not establish that a physical quantum chip will work. Such claims require validated models, process-specific design rules, measured calibration data, real laboratory results and external qualification.


## Connectivity-aware compilation

The circuit model includes SWAP. `chip.compile(circuit)` routes non-adjacent CNOT/CX/CZ and SWAP operations over the declared undirected device connectivity graph, inserting adjacent SWAP gates and returning a new circuit with a `CompilationReport`. It fails when no path exists. When no connectivity is declared, it preserves two-qubit gates and reports that routing could not be checked. This initial router restores logical qubit positions after each routed controlled gate; it is not a globally optimized mapper or hardware-native pulse compiler.


## Characterization and calibration records

`chip.characterize_t1(samples)` and `chip.characterize_t2(samples)` fit a zero-offset single-exponential decay to supplied positive measurement samples using log-linear least squares. The result includes a fitted time constant, amplitude and R-squared value. `CalibrationRecord` and `CalibrationSet` preserve parameter values, uncertainty, method, source and timestamp. This simple fit assumes a single exponential and zero baseline; real data may require offsets, multiple channels, weighting and uncertainty analysis. It analyzes supplied measurements and does not acquire or calibrate hardware.


## Bit-flip error correction example

`BitFlipRepetitionCode` provides a three-qubit repetition-code encoder, syndrome-probability analysis and explicit single-bit-flip correction of a supplied pure state vector. It is an idealized helper for understanding the code. It does not implement noisy ancilla circuits, measurement back-action, repeated correction rounds, phase-flip correction or fault-tolerant thresholds.


The idealized error-correction helpers include both three-qubit bit-flip and phase-flip repetition codes. Both operate on supplied normalized pure state vectors and require an explicit syndrome for correction. They do not implement ancilla-based syndrome circuits, measurement collapse, repeated rounds, correlated errors or fault-tolerance thresholds.


## Rectangular pulse simulation

`chip.pulse_sequence()` creates a pulse sequence and `chip.simulate_pulses(sequence)` executes sequential single-qubit rectangular pulses in a rotating-frame model. Each pulse declares target, drive amplitude, duration, phase and detuning. The simulator uses the exact two-level unitary for each constant pulse. Simultaneous drives, shaped envelopes, leakage levels, cross-resonance, crosstalk, hardware calibration and platform-specific pulse constraints are not included.


## OpenQASM circuit export

`circuit.to_qasm()` and `chip.export_qasm(circuit, path=...)` export the supported gate subset as OpenQASM 2.0 with optional all-qubit measurements. This is a circuit interchange format only; it is not a physical chip layout, calibration bundle or foundry fabrication package.


## Engineering bundle export

`chip.export_bundle(path, circuits=(...))` creates a ZIP archive containing the engineering manifest, optional layout JSON/SVG, optional fabrication process traveler, calibration records and OpenQASM circuit files. The archive includes an explicit scope notice. It is a reviewable engineering handoff bundle, not a foundry-ready package, mask set or fabrication authorization.


### T1/T2-derived density noise

When a chip declares T1/T2, `chip.device_noise(gate_time_us)` derives per-gate amplitude and pure-dephasing probabilities. `chip.simulate_density(..., gate_time_us=...)` applies this model after each gate; callers may instead supply an explicit `DensityNoiseModel`, but not both. The conversion assumes a constant gate duration and Markovian exponential relaxation/dephasing. T2 is validated against the physical upper bound 2*T1 when both values are supplied. This is a simplified noise model, not a fitted pulse-level or platform-specific solver.


## Bill of materials

`chip.bill_of_materials()` creates Quenting's own material catalog and BOM. Add `MaterialSpec` records and quantity-bearing `BOMLine` records, validate references, and export the BOM as JSON. The engineering bundle includes the BOM when one is attached, and `chip.design()` includes its reference validation when present. This is a standalone engineering register; it has no TACTO dependency and does not place purchase orders or authorize procurement.


## External QPU and foundry adapter contracts

`chip.hardware_runner(backend)` creates a `HardwareRunner`, which accepts a caller-supplied `QuantumHardwareBackend` that receives OpenQASM and shot settings and returns validated hardware counts/job metadata. Without a backend, it refuses to submit a job. `chip.foundry_handoff(backend)` creates a `FoundryHandoff`, which accepts a caller-supplied `FoundryBackend` and a Quenting ZIP bundle; without a backend, it refuses to submit the package. These are integration contracts only—no vendor or foundry adapter is included or invoked by default.


## Product roadmap and progress tracking

The forward-looking Quenting development plan is maintained in [Quenting Product Roadmap](quenting-roadmap.md). The durable session checkpoint, current phase, next task, blockers and work log are maintained in [Quenting Development Progress Register](quenting-progress.md). Update the progress register after every meaningful work session so development can resume accurately after interruptions.


## Simulation backend discovery and resource estimates

Quenting exposes a provider-neutral simulation backend interface. Use `quenting.create_default_backend_registry()` to discover the built-in state-vector and density-matrix adapters, inspect their `BackendCapabilities`, and select explicitly by qubit limit, operation set, noise-model identifier and optional memory budget. See [Simulation Backends](quenting-backends.md) for the contract and estimate semantics.

`backend.estimate_resources(circuit)` reports analytical dense complex128 payload bytes: (16 × 2^n) for state vectors and (16 × 4^n) for density matrices. This excludes Python object/container overhead and temporary workspaces, so it is a lower-bound payload estimate—not a process-RAM guarantee or runtime prediction. Registry selection does not execute circuits and does not silently fall back between engines.

The current default registry contains only the existing local dense simulators. GPU, sparse, stabilizer, tensor-network and remote execution backends remain future work; no acceleration or additional simulator capability is implied.


## Reproducible simulator benchmarks

Run `python scripts/quenting_benchmark.py` from the repository root to compare the built-in state-vector and density-matrix backends on deterministic small circuits. Configure `--qubits`, `--family`, `--warmups`, `--repeats`, `--shots` and `--seed`; use `--output report.json` to save the versioned report. See [Q1.7 benchmark methodology](quenting-benchmarking.md) for interpretation of wall time, Python allocation peaks and analytical payload estimates. Benchmarks are environment-specific observations, not CI speed gates or hardware-performance claims.


## Instrument Adapter SDK (Q8.1)

The provider-neutral instrument SDK is available from `idiot.quenting`:

```python
from idiot.quenting import (
    DeterministicInstrumentSimulator,
    InstrumentAdapterRunner,
    InstrumentRequest,
)

runner = InstrumentAdapterRunner(DeterministicInstrumentSimulator())
```

Adapters implement the asynchronous connect, identify, configure, execute, cancel and disconnect lifecycle and declare an `InstrumentCapabilities` record. Each execution request carries an operator identifier, authorization identifier, required safety-check acknowledgements, finite JSON-compatible parameters, a timeout and provenance. The runner validates the declared instrument identity, operation and safety requirements, enforces the adapter timeout limit, requests cancellation on timeout when supported, and validates typed measurement results.

`DeterministicInstrumentSimulator` is a software-only reference adapter for tests and local SDK examples. It is not a vendor adapter and does not contact physical equipment. Operator/authorization identifiers and safety-check acknowledgements are caller-supplied declarations; this SDK does not authenticate people or independently inspect physical interlocks. Vendor SDKs, transport, credentials and live hardware authorization remain host/application responsibilities. See [Q8.1 Instrument Adapter SDK](quenting-q8-1-instrument-adapter-sdk.md).


## Experiment Scheduler (Q8.2)

The experiment scheduler is exported from `idiot.quenting`:

```python
from idiot.quenting import (
    ExperimentScheduler,
    InstrumentAdapterRunner,
    SQLiteExperimentStore,
)

runner = InstrumentAdapterRunner(adapter)  # host-selected Q8.1 adapter
await runner.connect()
store = SQLiteExperimentStore("lab-runs.sqlite3")
scheduler = ExperimentScheduler(runner, store)
await scheduler.start()
job_id = await scheduler.submit(instrument_request, priority=0)
job = await scheduler.wait(job_id)
await scheduler.shutdown()
scheduler.close_store()
```

Lower integer priority values execute first; ties preserve FIFO order. The scheduler serializes work through one already-connected Q8.1 runner and persists queued requests and typed results in SQLite. Queued jobs recover after restart. A job interrupted while running is marked failed and is not automatically replayed because it may already have reached a physical device. See [Q8.2 Experiment Scheduler](quenting-q8-2-experiment-scheduler.md) for state, cancellation and durability boundaries.
