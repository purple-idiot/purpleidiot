# Quenting — Quantum Engineering Toolkit

Quenting is an independent Purple Idiot module for quantum-circuit simulation and staged quantum-chip engineering. Its only framework dependency is the shared Purple Idiot Core; it does not import or depend on TACTO.

## Public entry point

```python
from idiot import quenting

project = quenting.Project("QuantumProcessor")
chip = project.chip(
    name="QP-01",
    platform="superconducting",
    qubits=2,
    connectivity=((0, 1),),
)
circuit = chip.circuit()
circuit.h(0).cnot(0, 1)
result = chip.simulate(circuit, shots=2048, seed=42)
print(result.report())
```

`from idiot import quenting` is the stable namespace. `quenting.Quantum` is currently an alias for `Project`.

## Implemented in the initial engineering slice

- Dependency-free state-vector simulation for small circuits.
- X, Y, Z, H, S, T, RX, RY, RZ, CNOT/CX and CZ gates.
- Seeded shot sampling and simple stochastic Pauli bit-/phase-flip trajectories.
- Device metadata and connectivity validation for superconducting, trapped-ion, neutral-atom, silicon-spin and photonic platform labels.
- Design checks and JSON engineering-manifest export.
- Public Python API and automated tests.

Qubit 0 is the least-significant bit in the simulator's internal state index. Displayed bitstrings are zero-padded with the most-significant qubit at the left.

## Simulator limits

The state-vector simulator has exponential memory/time growth and defaults to a 20-qubit upper bound. The stochastic noise model applies simple Pauli trajectories; it is not a calibrated physical noise channel. The first release does not yet implement density-matrix evolution, pulse-level simulation, stabilizer simulation, tensor networks, hardware calibration, or vendor backend execution.

## Hardware-platform limits

The five platform names are validated architecture identifiers and device metadata containers. They do not imply complete platform-specific Hamiltonian, electromagnetic, optical, ion-trap, cryogenic, or fabrication-process solvers. Such models require separately validated physical equations, parameter provenance, and experimental calibration.

## Chip engineering limits

`design()` and `verify()` currently perform structural checks on declared metadata. `export_design()` emits an engineering manifest, not GDSII/OASIS, mask data, a foundry PDK design, or a fabrication-ready package. `optimize()` is deliberately conservative and currently performs no rewrite. Physical layout, EDA integration, DRC/LVS, process simulation, fabrication, laboratory instrument control, measured characterization, yield qualification and production release remain future milestones.

## Development and testing

Run the focused tests with:

```bash
python -m pytest tests/test_quenting.py
```

The package targets the repository's Python 3.9–3.13 compatibility matrix and keeps NumPy/Qiskit/Cirq and hardware-vendor SDKs out of the mandatory dependency set.


## Circuit inspection and readout effects

`Circuit.depth` reports a greedy layer depth, `count_ops()` summarizes gate counts, and `draw()` returns a compact terminal diagram. `SimulationResult.histogram()` renders observed shot frequencies. A device model's optional `readout_error` is applied as an independent classical bit-flip probability per measured bit. This is a simple measurement-error model, not a detector calibration.


## Density-matrix simulator

`DensityMatrixSimulator` provides exact dense density-operator evolution for small circuits. It supports amplitude damping, phase damping and depolarizing channels through Kraus operators, plus classical readout flips during shot sampling. The default limit is five qubits because a dense density matrix requires O(4^n) storage. Results expose the final density matrix and purity. These are mathematical channel models; their parameters must be supplied and calibrated by the application and are not inferred from a physical chip.


## Platform parameter schemas

`chip.configure_platform(**parameters)` attaches a validated parameter record for the chip's selected architecture. The schemas cover transmon energy/coupling/coherence inputs, trapped-ion species/trap/Rabi/heating inputs, neutral-atom species/wavelength/Rabi/detuning/blockade inputs, silicon-spin material/valley/exchange/field inputs, and photonic wavelength/transmission/indistinguishability/detector/loss inputs. The superconducting schema exposes the common approximate transmon transition-frequency expression `sqrt(8 * EJ * EC) - EC` when EJ and EC are supplied in GHz. Other parameters are stored as declared engineering inputs; none of these schemas constitutes a calibrated platform solver.


## Parametric chip layout

`chip.layout(width_um, height_um, min_spacing_um=...)` creates a technology-neutral layout workspace. Add circular qubit-site footprints with `place_qubit()`, connect placed sites with `connect()`, and inspect `chip.layout_report()` for outline and minimum-spacing violations. `export_json()` and `export_svg()` create reviewable planning artifacts. `chip.design()` includes layout geometry checks when a layout is attached. These checks use generic circular footprints and user-supplied spacing; they are not PDK-aware DRC/LVS or mask sign-off.


## Fabrication planning, laboratory and production evidence

- `chip.fabrication_plan()` creates a process traveler draft with ordered, validated process-step records. It does not connect to fab equipment or produce masks.
- `chip.virtual_lab()` runs software circuit simulations. `ExperimentRunner` requires an explicitly supplied `LabBackend` to record real instrument measurements; without one it fails rather than inventing results.
- `YieldAnalyzer` computes observed die yield, failure-code counts and a Wilson 95% confidence interval from supplied die outcomes.
- `ProductionReadiness` evaluates a human-supplied evidence checklist covering process review, physical characterization, reliability, quality-system review, foundry qualification and independent approval.

These are engineering records and evidence checks. They do not perform fabrication, operate instruments, certify reliability, qualify a foundry, or authorize mass production.


## Studio workbench

When the optional local Studio host is running, Quenting is available at `/quenting`. The workbench supports circuit entry, platform selection, state-vector or density-matrix execution, shot sampling, circuit diagrams and result summaries through `POST /api/quenting/simulate`. It is a local simulation interface and never connects to physical quantum hardware. The endpoint validates the gate allowlist and simulator limits.


`ReliabilityAnalyzer` summarizes supplied device exposure hours, failure counts, observed MTBF and failure conditions. A zero-failure sample reports MTBF as unavailable rather than infinite. The calculation is descriptive only and does not constitute accelerated-life testing, reliability prediction or qualification.


## Matrix-free quantum dynamics

`Hamiltonian` represents a Hermitian Pauli-sum operator and applies it without materializing a dense matrix. It computes state expectation values and evolves small state vectors with fourth-order Runge–Kutta integration of the Schrödinger equation. Use `chip.hamiltonian()` and `chip.simulate_dynamics(...)`. Choose integration steps to check convergence; this is a generic mathematical Hamiltonian engine, not a calibrated platform Hamiltonian or pulse-level device solver.


## Quantum-state analysis

The analysis helpers expose pure-state and density-matrix Bloch coordinates, pure-state fidelity, and one-qubit reduced-state von Neumann entanglement entropy. They validate state dimensions and normalization. Entanglement entropy currently targets one selected qubit against the remainder of a pure state; it is not a general mixed-state entanglement measure.


## Conservative circuit optimization

`circuit.optimize()` returns a new optimized circuit and an `OptimizationReport`; the original circuit is not mutated. The initial rewrite set cancels adjacent self-inverse X/Y/Z/H/CNOT/CZ gates, combines adjacent same-axis rotations, and simplifies adjacent T/T and S/S pairs. This is a local rewrite pass, not a globally optimal compiler or topology-aware transpiler.


The Studio workbench also includes a parametric layout form backed by `POST /api/quenting/layout`. It accepts qubit placements and coupler links, returns generic geometry/design reports, and supplies an SVG preview. It does not generate foundry masks or apply process-specific DRC.
