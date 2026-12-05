"""Quantum chip project and engineering workflow primitives."""
import json
import math
import zipfile
from dataclasses import asdict, dataclass
from pathlib import Path

from .circuit import Circuit
from .models import DeviceModel, SUPPORTED_PLATFORMS
from .density import DensityMatrixSimulator
from .models import DensityNoiseModel
from .platforms import platform_parameters as build_platform_parameters
from .layout import QuantumChipLayout
from .fabrication import FabricationPlan
from .lab import VirtualLab
from .production import ProductionReadiness, YieldAnalyzer
from .physics import Hamiltonian
from .characterization import CalibrationSet, CalibrationRecord, CharacterizationAnalyzer
from .pulse import PulseSequence, PulseSimulator
from .materials import BillOfMaterials
from .hardware import FoundryHandoff, HardwareRunner
from .simulator import StateVectorSimulator


@dataclass(frozen=True)
class CompilationReport:
    original_gate_count: int
    compiled_gate_count: int
    inserted_swaps: int
    routed_gates: int
    warnings: tuple


@dataclass(frozen=True)
class CompilationResult:
    circuit: Circuit
    report: CompilationReport


@dataclass(frozen=True)
class DesignReport:
    chip_name: str
    platform: str
    qubits: int
    connectivity_edges: int
    checks: tuple
    warnings: tuple

    @property
    def passed(self):
        return all(item[1] for item in self.checks)

    def as_dict(self):
        return {
            "chip_name": self.chip_name, "platform": self.platform,
            "qubits": self.qubits, "connectivity_edges": self.connectivity_edges,
            "passed": self.passed,
            "checks": [{"name": name, "passed": passed, "detail": detail}
                       for name, passed, detail in self.checks],
            "warnings": list(self.warnings),
        }


class Project:
    def __init__(self, name="QuantumProject"):
        if not isinstance(name, str) or not name.strip():
            raise ValueError("project name must not be empty")
        self.name = name.strip()
        self.chips = {}

    def chip(self, name, platform, qubits, connectivity=(), **device_parameters):
        if name in self.chips:
            raise ValueError("chip '{}' already exists".format(name))
        device = DeviceModel(platform, qubits, tuple(connectivity), **device_parameters)
        chip = Chip(name, device)
        self.chips[name] = chip
        return chip


class Chip:
    """Chip-level design, simulation and verification facade."""
    def __init__(self, name, device=None, platform="superconducting", qubits=1,
                 connectivity=(), **device_parameters):
        if not isinstance(name, str) or not name.strip():
            raise ValueError("chip name must not be empty")
        if device is None:
            device = DeviceModel(platform, qubits, tuple(connectivity), **device_parameters)
        if not isinstance(device, DeviceModel):
            raise TypeError("device must be a DeviceModel")
        self.name = name.strip()
        self.device = device
        self.platform_parameters = None
        self._layout = None
        self._fabrication_plan = None
        self._bom = None
        self.calibrations = CalibrationSet()
        self._simulator = StateVectorSimulator(max_qubits=min(20, max(1, device.qubits)))
        self._density_simulator = DensityMatrixSimulator(max_qubits=min(5, max(1, device.qubits)))
        self._pulse_simulator = PulseSimulator(max_qubits=min(20, max(1, device.qubits)))

    def architecture(self, platform):
        """Select a supported platform while retaining the declared device size."""
        self.device = DeviceModel(
            platform, self.device.qubits, self.device.connectivity,
            t1_us=self.device.t1_us, t2_us=self.device.t2_us,
            gate_error=self.device.gate_error, readout_error=self.device.readout_error,
            metadata=dict(self.device.metadata),
        )
        self.platform_parameters = None
        return self

    def layout(self, width_um, height_um, min_spacing_um=5.0):
        """Create and attach a technology-neutral parametric layout."""
        self._layout = QuantumChipLayout(width_um, height_um, min_spacing_um)
        return self._layout

    def layout_report(self):
        if self._layout is None:
            raise ValueError("chip layout has not been created")
        return self._layout.check()

    def fabrication_plan(self, process_name="custom-process"):
        self._fabrication_plan = FabricationPlan(self.name, process_name)
        return self._fabrication_plan

    def bill_of_materials(self):
        self._bom = BillOfMaterials(self.name)
        return self._bom

    def virtual_lab(self):
        return VirtualLab(self)

    def hardware_runner(self, backend=None):
        return HardwareRunner(backend)

    def foundry_handoff(self, backend=None):
        return FoundryHandoff(backend)

    def yield_analyzer(self):
        return YieldAnalyzer()

    def production_readiness(self, evidence):
        return ProductionReadiness().evaluate(evidence)

    def characterize_t1(self, samples):
        return CharacterizationAnalyzer().fit_t1(samples)

    def characterize_t2(self, samples):
        return CharacterizationAnalyzer().fit_t2(samples)

    def add_calibration(self, record):
        return self.calibrations.add(record)

    def configure_platform(self, **parameters):
        """Attach a validated platform-specific parameter record."""
        model = build_platform_parameters(self.device.platform, **parameters)
        self.platform_parameters = model
        return model

    def circuit(self, qubits=None):
        return Circuit(self.device.qubits if qubits is None else qubits)

    def pulse_sequence(self):
        return PulseSequence(self.device.qubits)

    def pulse_simulator(self):
        return self._pulse_simulator

    def simulate_pulses(self, sequence, initial_state=None):
        return self._pulse_simulator.run(sequence, initial_state=initial_state)

    def hamiltonian(self):
        return Hamiltonian(self.device.qubits)

    def simulate_dynamics(self, hamiltonian, initial_state, duration, steps=100):
        if not isinstance(hamiltonian, Hamiltonian):
            raise TypeError("hamiltonian must be a Quenting Hamiltonian")
        if hamiltonian.qubits > self.device.qubits:
            raise ValueError("Hamiltonian uses more qubits than the chip model")
        return hamiltonian.evolve(initial_state, duration, steps=steps)

    def simulator(self):
        return self._simulator

    def density_simulator(self):
        return self._density_simulator

    def device_noise(self, gate_time_us):
        """Derive per-gate amplitude/phase damping from declared T1/T2 values."""
        if (isinstance(gate_time_us, bool) or not isinstance(gate_time_us, (int, float))
                or not math.isfinite(gate_time_us) or gate_time_us <= 0):
            raise ValueError("gate_time_us must be finite and positive")
        amplitude_damping = 0.0
        phase_damping = 0.0
        if self.device.t1_us is not None:
            amplitude_damping = -math.expm1(-gate_time_us / self.device.t1_us)
        if self.device.t2_us is not None:
            inverse_tphi = 1.0 / self.device.t2_us
            if self.device.t1_us is not None:
                inverse_tphi -= 1.0 / (2.0 * self.device.t1_us)
            if inverse_tphi > 0:
                phase_damping = -math.expm1(-2.0 * gate_time_us * inverse_tphi)
        return DensityNoiseModel(
            amplitude_damping=amplitude_damping,
            phase_damping=phase_damping,
        )

    def simulate_density(self, circuit, shots=1024, noise=None, seed=None, gate_time_us=None):
        if not isinstance(circuit, Circuit):
            raise TypeError("circuit must be a Circuit")
        if circuit.qubits > self.device.qubits:
            raise ValueError("circuit uses more qubits than the chip model")
        if noise is not None and gate_time_us is not None:
            raise ValueError("provide either explicit noise or gate_time_us, not both")
        if gate_time_us is not None:
            noise = self.device_noise(gate_time_us)
        return self._density_simulator.run(
            circuit, shots=shots, noise=noise, seed=seed,
            readout_error=self.device.readout_error or 0.0,
        )

    def design(self):
        checks = [
            ("platform_supported", self.device.platform in SUPPORTED_PLATFORMS, self.device.platform),
            ("positive_qubit_count", self.device.qubits > 0, str(self.device.qubits)),
            ("connectivity_valid", all(a != b and a < self.device.qubits and b < self.device.qubits
                                       for a, b in self.device.connectivity), "declared edges are in range"),
        ]
        warnings = ["No foundry-specific design-rule deck is evaluated."]
        if self.platform_parameters is not None:
            checks.append(("platform_parameters_match",
                           self.platform_parameters.platform == self.device.platform,
                           self.platform_parameters.platform))
        else:
            warnings.append("No platform-specific parameter record has been configured.")
        if self._layout is not None:
            layout_report = self._layout.check()
            checks.append(("layout_geometry", layout_report.passed,
                           "{} geometric violations".format(len(layout_report.violations))))
            checks.append(("layout_qubit_count", len(self._layout.qubits) == self.device.qubits,
                           "{} placed for {} declared".format(len(self._layout.qubits), self.device.qubits)))
            warnings.extend(layout_report.warnings)
        else:
            warnings.append("No parametric physical layout has been attached.")
        if self._fabrication_plan is not None:
            fabrication_report = self._fabrication_plan.validate()
            checks.append(("fabrication_plan_structure", fabrication_report.passed,
                           "{} process steps".format(fabrication_report.step_count)))
            warnings.extend(fabrication_report.warnings)
        else:
            warnings.append("No fabrication process traveler has been attached.")
        if self._bom is not None:
            bom_report = self._bom.validate()
            checks.append(("bill_of_materials", bom_report.passed,
                           "{} material lines".format(bom_report.line_count)))
        else:
            warnings.append("No bill of materials has been attached.")
        return DesignReport(self.name, self.device.platform, self.device.qubits,
                            len(self.device.connectivity), tuple(checks), tuple(warnings))

    def simulate(self, circuit, shots=1024, noise=None, seed=None):
        if not isinstance(circuit, Circuit):
            raise TypeError("circuit must be a Circuit")
        if circuit.qubits > self.device.qubits:
            raise ValueError("circuit uses more qubits than the chip model")
        return self._simulator.run(
            circuit, shots=shots, noise=noise, seed=seed,
            readout_error=self.device.readout_error or 0.0,
        )

    def export_qasm(self, circuit, path=None, measure_all=True):
        if not isinstance(circuit, Circuit):
            raise TypeError("circuit must be a Circuit")
        if circuit.qubits > self.device.qubits:
            raise ValueError("circuit uses more qubits than the chip model")
        return circuit.export_qasm(path=path, measure_all=measure_all)

    def compile(self, circuit):
        """Route two-qubit gates over the declared undirected chip connectivity."""
        if not isinstance(circuit, Circuit):
            raise TypeError("circuit must be a Circuit")
        if circuit.qubits > self.device.qubits:
            raise ValueError("circuit uses more qubits than the chip model")
        graph = {index: set() for index in range(self.device.qubits)}
        for first, second in self.device.connectivity:
            graph[first].add(second)
            graph[second].add(first)

        def shortest_path(start, goal):
            queue = [start]
            parent = {start: None}
            for current in queue:
                if current == goal:
                    break
                for neighbor in sorted(graph[current]):
                    if neighbor not in parent:
                        parent[neighbor] = current
                        queue.append(neighbor)
            if goal not in parent:
                raise ValueError("no declared connectivity path between qubits {} and {}".format(start, goal))
            path = []
            current = goal
            while current is not None:
                path.append(current)
                current = parent[current]
            return list(reversed(path))

        compiled = Circuit(circuit.qubits)
        inserted_swaps = routed_gates = 0
        warnings = []
        for operation in circuit.operations:
            if len(operation.targets) != 2:
                compiled.operations.append(operation)
                continue
            first, second = operation.targets
            if not self.device.connectivity:
                compiled.operations.append(operation)
                warnings.append("No connectivity map declared; two-qubit routing was not checked.")
                continue
            if (min(first, second), max(first, second)) in self.device.connectivity:
                compiled.operations.append(operation)
                continue
            path = shortest_path(first, second)
            if operation.name == "swap":
                forward = list(zip(path[:-1], path[1:]))
                sequence = forward + list(reversed(forward[:-1]))
                for a, b in sequence:
                    compiled.swap(a, b)
                inserted_swaps += len(sequence)
                routed_gates += 1
            elif operation.name in Circuit._CONTROLLED:
                forward = list(zip(path[:-2], path[1:-1]))
                for a, b in forward:
                    compiled.swap(a, b)
                compiled._add(operation.name, (path[-2], path[-1]), operation.params)
                for a, b in reversed(forward):
                    compiled.swap(a, b)
                inserted_swaps += 2 * len(forward)
                routed_gates += 1
            else:
                compiled.operations.append(operation)
                warnings.append("Unknown two-qubit operation '{}' was not routed.".format(operation.name))
        return CompilationResult(
            compiled,
            CompilationReport(len(circuit.operations), len(compiled.operations),
                              inserted_swaps, routed_gates, tuple(dict.fromkeys(warnings))),
        )

    def optimize(self, circuit=None):
        if circuit is None:
            return {"optimized": 0, "status": "no_circuit_supplied"}
        if not isinstance(circuit, Circuit):
            raise TypeError("circuit must be a Circuit")
        return circuit.optimize()

    def verify(self):
        return self.design()

    def export_bundle(self, path, circuits=()):
        """Create a reviewable ZIP engineering bundle, never a fabrication package."""
        if path is None:
            raise ValueError("bundle path is required")
        files = {
            "design/engineering-manifest.json": json.dumps(
                self.export_design(), indent=2, sort_keys=True
            ) + "\n",
            "README.txt": (
                "Quenting engineering bundle\n"
                "This archive contains design metadata and planning/interchange artifacts only.\n"
                "It is not a foundry-ready package, mask set, GDSII/OASIS output or fabrication authorization.\n"
            ),
        }
        if self._layout is not None:
            files["layout/layout.json"] = json.dumps(
                self._layout.as_dict(), indent=2, sort_keys=True
            ) + "\n"
            files["layout/layout.svg"] = self._layout.export_svg()
        if self._fabrication_plan is not None:
            files["fabrication/process-traveler.json"] = json.dumps(
                self._fabrication_plan.as_dict(), indent=2, sort_keys=True
            ) + "\n"
        if self._bom is not None:
            files["materials/bill-of-materials.json"] = json.dumps(
                self._bom.as_dict(), indent=2, sort_keys=True
            ) + "\n"
        for index, circuit in enumerate(tuple(circuits), start=1):
            if not isinstance(circuit, Circuit):
                raise TypeError("bundle circuits must contain Circuit instances")
            if circuit.qubits > self.device.qubits:
                raise ValueError("bundle circuit uses more qubits than the chip model")
            files["circuits/circuit-{:03d}.qasm".format(index)] = circuit.to_qasm()
        with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for name, content in files.items():
                archive.writestr(name, content)
        return {"path": str(path), "files": tuple(files), "scope": "engineering_bundle_not_fabrication_ready"}

    def export_design(self, path=None):
        payload = {
            "schema_version": 1, "chip": self.name,
            "device": {
                "platform": self.device.platform, "qubits": self.device.qubits,
                "connectivity": [list(edge) for edge in self.device.connectivity],
                "t1_us": self.device.t1_us, "t2_us": self.device.t2_us,
                "gate_error": self.device.gate_error, "readout_error": self.device.readout_error,
                "metadata": self.device.metadata,
            },
            "platform_parameters": (
                self.platform_parameters.as_dict() if self.platform_parameters is not None else None
            ),
            "layout": self._layout.as_dict() if self._layout is not None else None,
            "fabrication_plan": (
                self._fabrication_plan.as_dict() if self._fabrication_plan is not None else None
            ),
            "calibrations": [asdict(record) for record in self.calibrations.records()],
            "bill_of_materials": self._bom.as_dict() if self._bom is not None else None,
            "scope": "engineering_manifest_only_not_fabrication_ready",
        }
        rendered = json.dumps(payload, indent=2, sort_keys=True)
        if path is not None:
            Path(path).write_text(rendered + "\n", encoding="utf-8")
        return payload

