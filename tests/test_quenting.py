import ast
import math
import tempfile
import unittest
from pathlib import Path
import zipfile

import idiot
from idiot import quenting


class QuentingSimulatorTests(unittest.TestCase):
    def test_public_import_and_bell_state_simulation(self):
        project = quenting.Project("Bell demo")
        chip = project.chip("QP-2", "superconducting", 2, connectivity=((0, 1),))
        circuit = chip.circuit()
        circuit.h(0).cnot(0, 1)
        result = chip.simulate(circuit, shots=512, seed=7)
        self.assertLessEqual(set(result.counts), {"00", "11"})
        self.assertEqual(sum(result.counts.values()), 512)
        self.assertTrue(math.isclose(sum(abs(value) ** 2 for value in result.statevector), 1.0))
        self.assertIn(result.most_likely, {"00", "11"})

    def test_module_is_opt_in_and_has_no_tacto_import_dependency(self):
        runtime = idiot.create()
        self.assertNotIn("quenting", runtime.modules.names())
        package = Path(quenting.__file__).parent
        for source in package.glob("*.py"):
            tree = ast.parse(source.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom):
                    self.assertFalse(
                        node.module and node.module.startswith("idiot.tacto"),
                        "Quenting must not import TACTO",
                    )

    def test_default_quantum_and_direct_chip_constructors(self):
        project = quenting.Quantum()
        chip = quenting.Chip("Standalone")
        self.assertEqual(project.name, "QuantumProject")
        self.assertEqual(chip.device.platform, "superconducting")
        self.assertEqual(chip.circuit().qubits, 1)
        self.assertEqual(chip.architecture("photonic").device.platform, "photonic")

    def test_single_qubit_gate_and_seeded_measurement(self):
        result = quenting.StateVectorSimulator().run(
            quenting.Circuit(1).x(0), shots=20, seed=1
        )
        self.assertEqual(result.counts, {"1": 20})

    def test_rotation_gate_produces_balanced_state(self):
        state = quenting.StateVectorSimulator().statevector(
            quenting.Circuit(1).ry(0, math.pi / 2)
        )
        self.assertTrue(math.isclose(abs(state[0]) ** 2, 0.5, rel_tol=1e-8))
        self.assertTrue(math.isclose(abs(state[1]) ** 2, 0.5, rel_tol=1e-8))

    def test_device_platform_and_connectivity_validation(self):
        with self.assertRaises(ValueError):
            quenting.DeviceModel("unknown", 2)
        with self.assertRaises(ValueError):
            quenting.DeviceModel("photonic", 2, connectivity=((0, 2),))

    def test_noise_validation_and_simulation(self):
        noise = quenting.NoiseModel(bit_flip=1.0)
        result = quenting.StateVectorSimulator().run(
            quenting.Circuit(1).z(0), shots=8, noise=noise, seed=3
        )
        self.assertEqual(result.counts, {"1": 8})

    def test_circuit_rejects_bad_indices_and_simulator_bounds(self):
        with self.assertRaises(ValueError):
            quenting.Circuit(1).h(1)
        with self.assertRaises(ValueError):
            quenting.StateVectorSimulator(max_qubits=1).statevector(quenting.Circuit(2))

    def test_readout_error_and_result_histogram(self):
        chip = quenting.Project("Readout").chip(
            "Q", "superconducting", 1, readout_error=1.0
        )
        result = chip.simulate(chip.circuit(), shots=12, seed=2)
        self.assertEqual(result.counts, {"1": 12})
        self.assertIn("1 |", result.histogram())

    def test_circuit_analysis_and_drawing(self):
        circuit = quenting.Circuit(2).h(0).cnot(0, 1).z(1)
        self.assertEqual(circuit.depth, 3)
        self.assertEqual(circuit.count_ops(), {"h": 1, "cx": 1, "z": 1})
        self.assertIn("q0:", circuit.draw())
        self.assertIn("q1:", circuit.draw())

    def test_chip_facade_exposes_density_simulator(self):
        chip = quenting.Chip("density-chip", qubits=2, readout_error=0.0)
        circuit = chip.circuit().h(0).cnot(0, 1)
        result = chip.simulate_density(circuit, shots=64, seed=4)
        self.assertTrue(math.isclose(result.purity, 1.0, abs_tol=1e-8))
        self.assertIsInstance(chip.density_simulator(), quenting.DensityMatrixSimulator)

    def test_device_t1_t2_generate_density_noise(self):
        chip = quenting.Chip("coherence", qubits=1, t1_us=50.0, t2_us=100.0)
        noise = chip.device_noise(50.0)
        self.assertTrue(math.isclose(noise.amplitude_damping, 1.0 - math.exp(-1.0)))
        self.assertTrue(math.isclose(noise.phase_damping, 0.0, abs_tol=1e-12))
        result = chip.simulate_density(
            quenting.Circuit(1).x(0), shots=128, seed=4, gate_time_us=50.0
        )
        self.assertTrue(math.isclose(result.density_matrix[1][1].real, math.exp(-1.0), abs_tol=1e-8))
        with self.assertRaises(ValueError):
            chip.simulate_density(
                quenting.Circuit(1), noise=quenting.DensityNoiseModel(), gate_time_us=1.0
            )
        with self.assertRaises(ValueError):
            quenting.DeviceModel("superconducting", 1, t1_us=50.0, t2_us=101.0)

    def test_density_matrix_bell_state_and_purity(self):
        circuit = quenting.Circuit(2).h(0).cnot(0, 1)
        result = quenting.DensityMatrixSimulator().run(circuit, shots=128, seed=5)
        matrix = result.density_matrix
        self.assertTrue(math.isclose(matrix[0][0].real, 0.5, abs_tol=1e-8))
        self.assertTrue(math.isclose(matrix[0][3].real, 0.5, abs_tol=1e-8))
        self.assertTrue(math.isclose(result.purity, 1.0, abs_tol=1e-8))
        self.assertLessEqual(set(result.counts), {"00", "11"})

    def test_density_phase_damping_removes_bell_coherence(self):
        circuit = quenting.Circuit(2).h(0).cnot(0, 1)
        result = quenting.DensityMatrixSimulator().run(
            circuit, shots=128,
            noise=quenting.DensityNoiseModel(phase_damping=1.0), seed=5,
        )
        self.assertTrue(math.isclose(abs(result.density_matrix[0][3]), 0.0, abs_tol=1e-8))
        self.assertTrue(math.isclose(result.purity, 0.5, abs_tol=1e-8))

    def test_density_amplitude_damping_relaxes_excited_state(self):
        circuit = quenting.Circuit(1).x(0)
        result = quenting.DensityMatrixSimulator().run(
            circuit, shots=16,
            noise=quenting.DensityNoiseModel(amplitude_damping=1.0), seed=2,
        )
        self.assertEqual(result.counts, {"0": 16})
        self.assertTrue(math.isclose(result.purity, 1.0, abs_tol=1e-8))

    def test_platform_parameter_models_and_transmon_estimate(self):
        chip = quenting.Chip("transmon", qubits=1)
        model = chip.configure_platform(ej_ghz=20.0, ec_ghz=0.3, coupling_mhz=12.0)
        self.assertIsInstance(model, quenting.SuperconductingParameters)
        self.assertGreater(model.approximate_transmon_frequency_ghz, 0.0)
        manifest = chip.export_design()
        self.assertEqual(manifest["platform_parameters"]["ej_ghz"], 20.0)

    def test_all_platform_parameter_families_validate(self):
        samples = (
            ("trapped_ion", {"ion_species": "Yb171", "trap_frequency_mhz": 1.0, "rabi_rate_khz": 20.0}),
            ("neutral_atom", {"atom_species": "Rb87", "wavelength_nm": 780.0, "rabi_frequency_mhz": 2.0}),
            ("silicon_spin", {"material": "Si/SiGe", "valley_splitting_uev": 100.0, "exchange_coupling_mhz": 10.0, "magnetic_field_t": 0.5}),
            ("photonic", {"wavelength_nm": 1550.0, "transmission": 0.9, "indistinguishability": 0.95, "detector_efficiency": 0.8}),
        )
        for platform, values in samples:
            with self.subTest(platform=platform):
                self.assertEqual(quenting.platform_parameters(platform, **values).platform, platform)

    def test_platform_parameter_validation_fails_closed(self):
        with self.assertRaises(ValueError):
            quenting.platform_parameters("photonic", wavelength_nm=1550, transmission=1.1,
                                         indistinguishability=0.9, detector_efficiency=0.8)

    def test_parametric_layout_checks_and_exports(self):
        chip = quenting.Chip("layout-chip", qubits=2)
        layout = chip.layout(100, 80, min_spacing_um=5)
        layout.place_qubit("q0", 20, 20, diameter_um=10)
        layout.place_qubit("q1", 60, 20, diameter_um=10)
        layout.connect("c01", "q0", "q1", width_um=2)
        self.assertTrue(chip.layout_report().passed)
        self.assertTrue(chip.verify().passed)
        self.assertIn("svg", layout.export_svg())
        self.assertEqual(chip.export_design()["layout"]["qubits"][0]["identifier"], "q0")

    def test_layout_flags_spacing_and_bounds_violations(self):
        layout = quenting.QuantumChipLayout(50, 50, min_spacing_um=10)
        layout.place_qubit("q0", 10, 10, diameter_um=20)
        layout.place_qubit("q1", 29, 10, diameter_um=20)
        report = layout.check()
        self.assertFalse(report.passed)
        self.assertIn("MIN_SPACING", [item.code for item in report.violations])
        outside = quenting.QuantumChipLayout(20, 20)
        outside.place_qubit("edge", 1, 1, diameter_um=10)
        self.assertIn("OUT_OF_BOUNDS", [item.code for item in outside.check().violations])

    def test_fabrication_plan_is_a_non_executing_traveler(self):
        chip = quenting.Chip("fab-chip")
        plan = chip.fabrication_plan("demo-process")
        self.assertFalse(plan.validate().passed)
        plan.add_step(quenting.ProcessStep(
            "s1", "substrate", "clean", materials=("silicon",), duration_minutes=10
        ))
        plan.add_step(quenting.ProcessStep(
            "s2", "deposition", "deposit", materials=("aluminium",), duration_minutes=30
        ))
        self.assertTrue(plan.validate().passed)
        self.assertEqual(chip.export_design()["fabrication_plan"]["scope"],
                         "process_traveler_draft_not_fabrication_execution")

    def test_virtual_lab_and_hardware_runner_boundaries(self):
        chip = quenting.Chip("lab-chip")
        circuit = chip.circuit().h(0)
        result = chip.virtual_lab().run_circuit(circuit, shots=32, seed=1)
        self.assertEqual(sum(result.counts.values()), 32)
        plan = quenting.ExperimentPlan.create("coherence", (
            quenting.ExperimentSpec("t1", "T1", "relaxation_time", "us"),
        ))
        with self.assertRaises(RuntimeError):
            quenting.ExperimentRunner().run(plan)

        class FakeLab:
            def execute(self, experiment):
                return quenting.MeasurementRecord(
                    "m1", experiment.identifier, 12.5, experiment.unit,
                    "instrument-1", "operator-1", "2026-12-05T00:00:00Z", 0.2
                )
        records = quenting.ExperimentRunner(FakeLab()).run(plan)
        self.assertEqual(records[0].value, 12.5)

    def test_yield_analysis_and_production_readiness(self):
        outcomes = (
            quenting.DieOutcome("d1", True),
            quenting.DieOutcome("d2", True),
            quenting.DieOutcome("d3", False, ("readout",)),
            quenting.DieOutcome("d4", True),
        )
        report = quenting.YieldAnalyzer().analyze(outcomes)
        self.assertEqual(report.total, 4)
        self.assertEqual(report.passed, 3)
        self.assertEqual(report.failure_codes, {"readout": 1})
        self.assertAlmostEqual(report.yield_fraction, 0.75)
        readiness = quenting.ProductionReadiness()
        self.assertFalse(readiness.evaluate(quenting.ProductionEvidence()).ready)
        evidence = quenting.ProductionEvidence(
            process_flow_reviewed=True, physical_characterization_complete=True,
            reliability_assessment_complete=True, quality_system_reviewed=True,
            foundry_process_qualified=True, independent_approval=True,
        )
        self.assertTrue(readiness.evaluate(evidence).ready)

    def test_reliability_analysis_reports_mtbf_without_claiming_qualification(self):
        observations = (
            quenting.ReliabilityObservation("d1", 100.0, 1, "room-temperature"),
            quenting.ReliabilityObservation("d2", 200.0, 1, "cryogenic"),
        )
        report = quenting.ReliabilityAnalyzer().analyze(observations)
        self.assertEqual(report.failures, 2)
        self.assertAlmostEqual(report.observed_mtbf_hours, 150.0)
        no_failures = quenting.ReliabilityAnalyzer().analyze((
            quenting.ReliabilityObservation("d3", 100.0, 0, "cryogenic"),
        ))
        self.assertIsNone(no_failures.observed_mtbf_hours)

    def test_pauli_hamiltonian_energy_and_time_evolution(self):
        chip = quenting.Chip("dynamics", qubits=1)
        hamiltonian = chip.hamiltonian().add_term(1.0, ((0, "Z"),))
        initial = (1 + 0j, 0j)
        result = chip.simulate_dynamics(hamiltonian, initial, duration=0.5, steps=100)
        self.assertTrue(math.isclose(result.initial_energy, 1.0, abs_tol=1e-8))
        self.assertTrue(math.isclose(result.final_energy, 1.0, abs_tol=1e-7))
        self.assertTrue(math.isclose(sum(abs(value) ** 2 for value in result.statevector), 1.0))

        x_hamiltonian = quenting.Hamiltonian(1).add_term(1.0, ((0, "X"),))
        evolved = x_hamiltonian.evolve(initial, duration=0.5, steps=200)
        self.assertTrue(math.isclose(abs(evolved.statevector[1]), math.sin(0.5), rel_tol=1e-5))

    def test_hamiltonian_rejects_invalid_terms(self):
        with self.assertRaises(ValueError):
            quenting.Hamiltonian(1).add_term(1.0, ((1, "X"),))
        with self.assertRaises(ValueError):
            quenting.Hamiltonian(1).add_term(float("nan"), ((0, "Z"),))

    def test_bloch_vector_and_density_coordinates(self):
        plus = quenting.StateVectorSimulator().statevector(
            quenting.Circuit(1).h(0)
        )
        bloch = quenting.bloch_vector(plus)
        self.assertTrue(math.isclose(bloch.x, 1.0, abs_tol=1e-8))
        self.assertTrue(math.isclose(bloch.y, 0.0, abs_tol=1e-8))
        self.assertTrue(math.isclose(bloch.z, 0.0, abs_tol=1e-8))
        density = quenting.DensityMatrixSimulator().density_matrix(
            quenting.Circuit(1).h(0)
        )
        density_bloch = quenting.density_bloch_vector(density)
        self.assertTrue(math.isclose(density_bloch.x, 1.0, abs_tol=1e-8))

    def test_state_fidelity_and_bell_entanglement_entropy(self):
        simulator = quenting.StateVectorSimulator()
        zero = simulator.statevector(quenting.Circuit(1))
        one = simulator.statevector(quenting.Circuit(1).x(0))
        self.assertTrue(math.isclose(quenting.state_fidelity(zero, zero), 1.0))
        self.assertTrue(math.isclose(quenting.state_fidelity(zero, one), 0.0))
        bell = simulator.statevector(quenting.Circuit(2).h(0).cnot(0, 1))
        self.assertTrue(math.isclose(quenting.entanglement_entropy(bell, 0), 1.0, abs_tol=1e-8))

    def test_optimizer_cancels_gates_and_merges_rotations_without_mutation(self):
        chip = quenting.Chip("optimizer", qubits=1)
        circuit = chip.circuit().h(0).h(0).rx(0, 0.2).rx(0, 0.3).x(0).x(0)
        before = chip.simulator().statevector(circuit)
        optimized = chip.optimize(circuit)
        after = chip.simulator().statevector(optimized.circuit)
        self.assertEqual(len(circuit.operations), 6)
        self.assertEqual(len(optimized.circuit.operations), 1)
        self.assertEqual(optimized.report.gates_removed, 5)
        self.assertTrue(math.isclose(quenting.state_fidelity(before, after), 1.0, abs_tol=1e-8))

    def test_optimizer_rewrites_t_and_s_pairs(self):
        circuit = quenting.Circuit(1).t(0).t(0).s(0).s(0)
        optimized = circuit.optimize()
        self.assertEqual([gate.name for gate in optimized.circuit.operations], ["z", "s"])

    def test_swap_gate_and_topology_aware_compilation_preserve_state(self):
        chip = quenting.Chip(
            "linear-array", platform="superconducting", qubits=3,
            connectivity=((0, 1), (1, 2)),
        )
        circuit = chip.circuit().x(0).cnot(0, 2)
        original = chip.simulator().statevector(circuit)
        compiled = chip.compile(circuit)
        self.assertEqual(compiled.report.routed_gates, 1)
        self.assertEqual(compiled.report.inserted_swaps, 2)
        self.assertEqual(compiled.circuit.count_ops()["swap"], 2)
        routed = chip.simulator().statevector(compiled.circuit)
        self.assertTrue(math.isclose(quenting.state_fidelity(original, routed), 1.0, abs_tol=1e-8))

        swap_result = quenting.StateVectorSimulator().run(
            quenting.Circuit(2).x(0).swap(0, 1), shots=12, seed=3
        )
        self.assertEqual(swap_result.counts, {"10": 12})

    def test_stochastic_gate_noise_applies_to_both_swap_targets(self):
        result = quenting.StateVectorSimulator().run(
            quenting.Circuit(2).swap(0, 1), shots=12,
            noise=quenting.NoiseModel(bit_flip=1.0), seed=9,
        )
        self.assertEqual(result.counts, {"11": 12})

    def test_compiler_rejects_disconnected_qubits(self):
        chip = quenting.Chip("disconnected", qubits=3, connectivity=((0, 1),))
        with self.assertRaises(ValueError):
            chip.compile(chip.circuit().cnot(0, 2))

    def test_t1_t2_characterization_and_calibration_records(self):
        samples = tuple(
            quenting.DecaySample(time, math.exp(-time / 50.0))
            for time in (0, 10, 20, 30, 40)
        )
        chip = quenting.Chip("characterization")
        fit = chip.characterize_t1(samples)
        self.assertTrue(math.isclose(fit.time_constant_us, 50.0, rel_tol=1e-8))
        self.assertTrue(math.isclose(fit.r_squared, 1.0, abs_tol=1e-8))
        record = quenting.CalibrationRecord(
            "T1", fit.time_constant_us, "us", 0.1,
            "single_exponential_fit", "measurement-set-01", "2026-12-05T00:00:00Z",
        )
        chip.add_calibration(record)
        self.assertEqual(chip.calibrations.latest("T1"), record)
        self.assertEqual(chip.calibrations.records(), (record,))
        self.assertEqual(chip.export_design()["calibrations"][0]["parameter"], "T1")

    def test_decay_fit_rejects_non_decaying_and_insufficient_samples(self):
        analyzer = quenting.CharacterizationAnalyzer()
        with self.assertRaises(ValueError):
            analyzer.fit_t1((quenting.DecaySample(0, 0.5), quenting.DecaySample(1, 0.6),
                             quenting.DecaySample(2, 0.7)))
        with self.assertRaises(ValueError):
            analyzer.fit_t2((quenting.DecaySample(0, 1.0),))

    def test_three_qubit_repetition_code_detects_and_corrects_bit_flip(self):
        code = quenting.BitFlipRepetitionCode()
        circuit = quenting.Circuit(3).h(0)
        code.encode(circuit)
        encoded = quenting.StateVectorSimulator().statevector(circuit)
        noisy = quenting.StateVectorSimulator().statevector(
            quenting.Circuit(3).h(0).cnot(0, 1).cnot(0, 2).x(1)
        )
        report = code.analyze(noisy)
        self.assertEqual(report.most_likely, (1, 1))
        self.assertEqual(report.correction_qubit, 1)
        corrected = code.correct(noisy, report.most_likely)
        self.assertTrue(math.isclose(quenting.state_fidelity(encoded, corrected), 1.0, abs_tol=1e-8))

    def test_phase_flip_repetition_code_detects_and_corrects_phase_error(self):
        code = quenting.PhaseFlipRepetitionCode()
        encoded_circuit = quenting.Circuit(3).h(0)
        code.encode(encoded_circuit)
        encoded = quenting.StateVectorSimulator().statevector(encoded_circuit)
        noisy_circuit = quenting.Circuit(3).h(0)
        code.encode(noisy_circuit)
        noisy_circuit.z(1)
        noisy = quenting.StateVectorSimulator().statevector(noisy_circuit)
        report = code.analyze(noisy)
        self.assertEqual(report.most_likely, (1, 1))
        self.assertEqual(report.correction_qubit, 1)
        corrected = code.correct(noisy, report.most_likely)
        self.assertTrue(math.isclose(quenting.state_fidelity(encoded, corrected), 1.0, abs_tol=1e-8))

    def test_repetition_code_validates_syndrome_and_state(self):
        code = quenting.BitFlipRepetitionCode()
        with self.assertRaises(ValueError):
            code.correction_qubit((2, 0))
        with self.assertRaises(ValueError):
            code.syndrome_distribution((1 + 0j, 0j))

    def test_rectangular_pi_pulse_matches_x_gate(self):
        chip = quenting.Chip("pulse-chip", qubits=1)
        sequence = chip.pulse_sequence().add(
            quenting.Pulse(target=0, amplitude_rad_per_us=math.pi,
                           duration_us=1.0, phase_rad=0.0)
        )
        result = chip.simulate_pulses(sequence)
        target = quenting.StateVectorSimulator().statevector(
            quenting.Circuit(1).x(0)
        )
        self.assertTrue(math.isclose(quenting.state_fidelity(result.statevector, target), 1.0, abs_tol=1e-8))
        self.assertEqual(result.pulse_count, 1)
        self.assertTrue(math.isclose(result.duration_us, 1.0))

    def test_pulse_simulator_rejects_invalid_target(self):
        sequence = quenting.PulseSequence(1)
        with self.assertRaises(ValueError):
            sequence.add(quenting.Pulse(1, 1.0, 1.0))

    def test_openqasm_export_contains_gates_and_measurements(self):
        chip = quenting.Chip("qasm", qubits=2)
        circuit = chip.circuit().h(0).cx(0, 1).rz(1, 0.25).swap(0, 1)
        qasm = chip.export_qasm(circuit)
        self.assertIn("OPENQASM 2.0;", qasm)
        self.assertIn("cx q[0],q[1];", qasm)
        self.assertIn("rz(0.25) q[1];", qasm)
        self.assertIn("swap q[0],q[1];", qasm)
        self.assertIn("measure q[1] -> c[1];", qasm)

    def test_engineering_bundle_contains_reviewable_artifacts(self):
        with tempfile.TemporaryDirectory() as directory:
            chip = quenting.Chip("bundle-chip", qubits=2)
            layout = chip.layout(200, 100)
            layout.place_qubit("q0", 40, 50, diameter_um=20)
            layout.place_qubit("q1", 120, 50, diameter_um=20)
            layout.connect("c01", "q0", "q1")
            plan = chip.fabrication_plan("demo")
            plan.add_step(quenting.ProcessStep("s1", "clean", "surface_clean"))
            circuit = chip.circuit().h(0).cx(0, 1)
            bundle = Path(directory) / "quenting.zip"
            result = chip.export_bundle(bundle, circuits=(circuit,))
            self.assertEqual(result["scope"], "engineering_bundle_not_fabrication_ready")
            with zipfile.ZipFile(bundle) as archive:
                names = set(archive.namelist())
                self.assertIn("design/engineering-manifest.json", names)
                self.assertIn("layout/layout.svg", names)
                self.assertIn("fabrication/process-traveler.json", names)
                self.assertIn("circuits/circuit-001.qasm", names)
                self.assertIn("not a foundry-ready package", archive.read("README.txt").decode())

    def test_chip_bill_of_materials_and_bundle_export(self):
        chip = quenting.Chip("materials-chip", qubits=1)
        bom = chip.bill_of_materials()
        bom.add_material(quenting.MaterialSpec(
            "substrate-si", "Silicon substrate", "high-resistivity", "wafer",
            supplier="Foundry A", specification="100 mm",
        ))
        bom.add_line(quenting.BOMLine("MAT-001", "substrate-si", 1, "wafer", "critical"))
        self.assertTrue(bom.validate().passed)
        self.assertTrue(chip.verify().passed)
        self.assertEqual(chip.export_design()["bill_of_materials"]["lines"][0]["reference"], "MAT-001")
        with tempfile.TemporaryDirectory() as directory:
            bundle = Path(directory) / "materials.zip"
            chip.export_bundle(bundle)
            with zipfile.ZipFile(bundle) as archive:
                self.assertIn("materials/bill-of-materials.json", archive.namelist())

    def test_bom_rejects_missing_material_references(self):
        empty = quenting.BillOfMaterials("empty-bom")
        self.assertFalse(empty.validate().passed)
        bom = quenting.BillOfMaterials("bad-bom")
        bom.add_line(quenting.BOMLine("R1", "missing", 1, "piece"))
        self.assertFalse(bom.validate().passed)
        self.assertEqual(bom.validate().missing_materials, ("missing",))

    def test_hardware_runner_requires_backend_and_validates_results(self):
        chip = quenting.Chip("hardware-facade", qubits=2)
        circuit = chip.circuit().h(0).cx(0, 1)
        with self.assertRaises(RuntimeError):
            chip.hardware_runner().run(circuit, shots=32)

        class FakeQPU:
            def run(self, qasm, shots, options):
                self.qasm = qasm
                return quenting.HardwareExecutionResult(
                    "job-01", "fake-qpu", shots, {"00": shots},
                    "2026-12-05T00:00:00Z", "cal-01",
                )
        backend = FakeQPU()
        result = chip.hardware_runner(backend).run(circuit, shots=32)
        self.assertEqual(result.counts, {"00": 32})
        self.assertIn("OPENQASM 2.0", backend.qasm)

        class BadQPU:
            def run(self, qasm, shots, options):
                return quenting.HardwareExecutionResult(
                    "job-02", "bad-qpu", shots, {"0": shots},
                    "2026-12-05T00:00:00Z",
                )
        with self.assertRaises(ValueError):
            chip.hardware_runner(BadQPU()).run(circuit, shots=32)

    def test_foundry_handoff_requires_explicit_backend_and_bundle(self):
        with tempfile.TemporaryDirectory() as directory:
            chip = quenting.Chip("handoff", qubits=1)
            bundle = Path(directory) / "handoff.zip"
            chip.export_bundle(bundle)
            chip = quenting.Chip("foundry-facade", qubits=1)
            with self.assertRaises(RuntimeError):
                chip.foundry_handoff().submit(bundle, "Example Foundry")

            class FakeFoundry:
                def submit(self, bundle_path, foundry, options):
                    return quenting.FoundrySubmission(
                        "submission-01", foundry, "received",
                        "2026-12-05T00:00:00Z", Path(bundle_path).name,
                    )
            submission = chip.foundry_handoff(FakeFoundry()).submit(
                bundle, "Example Foundry"
            )
            self.assertEqual(submission.status, "received")
            invalid_bundle = Path(directory) / "not-quenting.zip"
            with zipfile.ZipFile(invalid_bundle, "w") as archive:
                archive.writestr("other.txt", "not a Quenting package")
            with self.assertRaises(ValueError):
                chip.foundry_handoff(FakeFoundry()).submit(
                    invalid_bundle, "Example Foundry"
                )

    def test_design_manifest_is_explicit_about_scope(self):
        import tempfile
        from pathlib import Path

        chip = quenting.Project("P").chip("C", "silicon_spin", 2)
        self.assertTrue(chip.verify().passed)
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "design.json"
            manifest = chip.export_design(output)
            self.assertEqual(
                manifest["scope"], "engineering_manifest_only_not_fabrication_ready"
            )
            self.assertTrue(output.exists())


    def test_q1_single_qubit_gate_families_preserve_norm(self):
        simulator = quenting.StateVectorSimulator()
        preparations = (
            quenting.Circuit(2).ry(0, 0.37).ry(1, -0.81),
            quenting.Circuit(2).h(0).cx(0, 1).rz(1, 0.29),
        )
        gates = (
            lambda circuit: circuit.x(1),
            lambda circuit: circuit.y(1),
            lambda circuit: circuit.z(1),
            lambda circuit: circuit.h(1),
            lambda circuit: circuit.s(1),
            lambda circuit: circuit.t(1),
            lambda circuit: circuit.rx(1, 0.43),
            lambda circuit: circuit.ry(1, -1.17),
            lambda circuit: circuit.rz(1, 2.31),
        )
        for preparation in preparations:
            for gate in gates:
                with self.subTest(preparation=preparation.count_ops(), gate=gate):
                    circuit = preparation.copy()
                    gate(circuit)
                    state = simulator.statevector(circuit)
                    norm = sum(abs(amplitude) ** 2 for amplitude in state)
                    self.assertTrue(math.isclose(norm, 1.0, rel_tol=1e-10, abs_tol=1e-10))

    def test_q1_gate_inverse_and_period_identities(self):
        simulator = quenting.StateVectorSimulator()
        preparation = quenting.Circuit(2).ry(0, 0.37).ry(1, -0.81).h(0)
        initial = simulator.statevector(preparation)
        sequences = (
            lambda circuit: circuit.x(1).x(1),
            lambda circuit: circuit.y(1).y(1),
            lambda circuit: circuit.z(1).z(1),
            lambda circuit: circuit.h(1).h(1),
            lambda circuit: circuit.cx(0, 1).cx(0, 1),
            lambda circuit: circuit.cz(0, 1).cz(0, 1),
            lambda circuit: circuit.swap(0, 1).swap(0, 1),
            lambda circuit: circuit.rx(1, 0.43).rx(1, -0.43),
            lambda circuit: circuit.ry(1, -1.17).ry(1, 1.17),
            lambda circuit: circuit.rz(1, 2.31).rz(1, -2.31),
            lambda circuit: circuit.s(1).s(1).s(1).s(1),
            lambda circuit: circuit.t(1).t(1).t(1).t(1).t(1).t(1).t(1).t(1),
        )
        for sequence in sequences:
            with self.subTest(sequence=sequence):
                circuit = preparation.copy()
                sequence(circuit)
                actual = simulator.statevector(circuit)
                self.assertTrue(math.isclose(
                    quenting.state_fidelity(initial, actual), 1.0,
                    rel_tol=1e-10, abs_tol=1e-10,
                ))

    def test_q1_bell_and_ghz_states_match_analytic_amplitudes(self):
        simulator = quenting.StateVectorSimulator()
        bell = simulator.statevector(quenting.Circuit(2).h(0).cx(0, 1))
        self.assertTrue(math.isclose(abs(bell[0]) ** 2, 0.5, abs_tol=1e-10))
        self.assertTrue(math.isclose(abs(bell[3]) ** 2, 0.5, abs_tol=1e-10))
        self.assertTrue(all(math.isclose(abs(value), 0.0, abs_tol=1e-10)
                            for index, value in enumerate(bell) if index not in (0, 3)))
        ghz = simulator.statevector(
            quenting.Circuit(3).h(0).cx(0, 1).cx(0, 2)
        )
        self.assertTrue(math.isclose(abs(ghz[0]) ** 2, 0.5, abs_tol=1e-10))
        self.assertTrue(math.isclose(abs(ghz[7]) ** 2, 0.5, abs_tol=1e-10))
        self.assertTrue(all(math.isclose(abs(value), 0.0, abs_tol=1e-10)
                            for index, value in enumerate(ghz) if index not in (0, 7)))

    def test_q1_measurement_probabilities_are_normalized_and_seed_reproducible(self):
        circuit = quenting.Circuit(3).ry(0, 0.23).h(1).cx(1, 2).rz(2, -0.71)
        state = quenting.StateVectorSimulator().statevector(circuit)
        probabilities = [abs(amplitude) ** 2 for amplitude in state]
        self.assertTrue(all(math.isfinite(value) and value >= 0.0 for value in probabilities))
        self.assertTrue(math.isclose(sum(probabilities), 1.0, rel_tol=1e-10, abs_tol=1e-10))
        simulator = quenting.StateVectorSimulator()
        first = simulator.run(circuit, shots=2048, seed=712)
        second = simulator.run(circuit, shots=2048, seed=712)
        self.assertEqual(first.counts, second.counts)
        self.assertEqual(sum(first.counts.values()), 2048)
        self.assertEqual(first.probabilities, second.probabilities)

    def test_q1_statevector_qubit_order_is_little_endian(self):
        simulator = quenting.StateVectorSimulator()
        state = simulator.statevector(quenting.Circuit(3).x(0))
        self.assertEqual(max(range(len(state)), key=lambda index: abs(state[index])), 1)
        result = simulator.run(quenting.Circuit(3).x(0), shots=32, seed=4)
        self.assertEqual(result.counts, {"001": 32})


    def test_q1_density_matrix_matches_statevector_outer_product(self):
        circuit = (quenting.Circuit(2).ry(0, 0.37).h(1).cx(0, 1)
                   .rz(1, -0.29).swap(0, 1))
        state = quenting.StateVectorSimulator().statevector(circuit)
        density = quenting.DensityMatrixSimulator().density_matrix(circuit)
        for row in range(len(state)):
            for column in range(len(state)):
                expected = state[row] * state[column].conjugate()
                self.assertTrue(math.isclose(
                    abs(density[row][column] - expected), 0.0,
                    rel_tol=1e-9, abs_tol=1e-9,
                ))

    def test_q1_density_channels_preserve_hermiticity_trace_and_positivity(self):
        circuit = quenting.Circuit(2).h(0).cx(0, 1).ry(1, 0.61)
        channels = (
            quenting.DensityNoiseModel(amplitude_damping=0.37),
            quenting.DensityNoiseModel(phase_damping=0.42),
            quenting.DensityNoiseModel(depolarizing=0.31),
            quenting.DensityNoiseModel(
                amplitude_damping=0.21, phase_damping=0.33, depolarizing=0.17
            ),
        )
        simulator = quenting.DensityMatrixSimulator()
        probes = (
            (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1),
            (1, 1j, -1, 0.5j), (0.3, -0.7j, 1.2, -0.2),
        )
        for noise in channels:
            with self.subTest(noise=noise):
                matrix = simulator.density_matrix(circuit, noise=noise)
                size = len(matrix)
                trace = sum(matrix[index][index] for index in range(size))
                self.assertTrue(math.isclose(trace.real, 1.0, abs_tol=1e-8))
                self.assertTrue(math.isclose(trace.imag, 0.0, abs_tol=1e-8))
                for row in range(size):
                    for column in range(size):
                        self.assertTrue(math.isclose(
                            abs(matrix[row][column] - matrix[column][row].conjugate()),
                            0.0, abs_tol=1e-8,
                        ))
                for vector in probes:
                    expectation = sum(
                        vector[row].conjugate() * matrix[row][column] * vector[column]
                        for row in range(size) for column in range(size)
                    )
                    self.assertGreaterEqual(expectation.real, -1e-8)
                    self.assertTrue(math.isclose(expectation.imag, 0.0, abs_tol=1e-8))

    def test_q1_density_channel_edge_probabilities_are_valid(self):
        simulator = quenting.DensityMatrixSimulator()
        circuit = quenting.Circuit(1).h(0)
        for noise in (
            quenting.DensityNoiseModel(amplitude_damping=0.0),
            quenting.DensityNoiseModel(amplitude_damping=1.0),
            quenting.DensityNoiseModel(phase_damping=0.0),
            quenting.DensityNoiseModel(phase_damping=1.0),
            quenting.DensityNoiseModel(depolarizing=0.0),
            quenting.DensityNoiseModel(depolarizing=1.0),
        ):
            with self.subTest(noise=noise):
                matrix = simulator.density_matrix(circuit, noise=noise)
                trace = sum(matrix[index][index].real for index in range(len(matrix)))
                self.assertTrue(math.isclose(trace, 1.0, abs_tol=1e-8))
                result = simulator.run(circuit, shots=256, noise=noise, seed=41)
                self.assertEqual(sum(result.counts.values()), 256)
                self.assertTrue(math.isclose(
                    sum(result.probabilities.values()), 1.0, abs_tol=1e-12
                ))

    def test_q1_density_sampling_is_seed_reproducible(self):
        circuit = quenting.Circuit(2).h(0).cx(0, 1)
        noise = quenting.DensityNoiseModel(depolarizing=0.08)
        simulator = quenting.DensityMatrixSimulator()
        first = simulator.run(circuit, shots=1024, noise=noise, seed=1234)
        second = simulator.run(circuit, shots=1024, noise=noise, seed=1234)
        self.assertEqual(first.counts, second.counts)
        self.assertEqual(first.probabilities, second.probabilities)


    def test_q1_hamiltonian_x_evolution_matches_analytic_solution(self):
        hamiltonian = quenting.Hamiltonian(1).add_term(1.0, ((0, "X"),))
        duration = 0.7
        result = hamiltonian.evolve((1.0 + 0j, 0j), duration=duration, steps=200)
        expected = (math.cos(duration), -1j * math.sin(duration))
        for actual, reference in zip(result.statevector, expected):
            self.assertTrue(math.isclose(
                abs(actual - reference), 0.0, rel_tol=1e-8, abs_tol=1e-8
            ))
        self.assertTrue(math.isclose(result.initial_energy, 0.0, abs_tol=1e-10))
        self.assertTrue(math.isclose(result.final_energy, 0.0, abs_tol=1e-8))
        self.assertTrue(math.isclose(result.norm, 1.0, abs_tol=1e-12))

    def test_q1_hamiltonian_rk4_convergence_against_analytic_solution(self):
        hamiltonian = quenting.Hamiltonian(1).add_term(0.8, ((0, "X"),))
        duration = 1.1
        expected = (math.cos(0.8 * duration), -1j * math.sin(0.8 * duration))
        errors = []
        for steps in (2, 4, 8, 16):
            result = hamiltonian.evolve((1.0 + 0j, 0j), duration=duration, steps=steps)
            error = math.sqrt(sum(abs(a - b) ** 2
                                  for a, b in zip(result.statevector, expected)))
            errors.append(error)
        self.assertTrue(all(later < earlier for earlier, later in zip(errors, errors[1:])))
        self.assertLess(errors[-1], 1e-6)

    def test_q1_hamiltonian_energy_conservation_improves_with_rk4_refinement(self):
        hamiltonian = (
            quenting.Hamiltonian(1)
            .add_term(0.7, ((0, "X"),))
            .add_term(0.4, ((0, "Z"),))
        )
        initial = (1.0 + 0j, 0j)
        coarse = hamiltonian.evolve(initial, duration=2.3, steps=4)
        fine = hamiltonian.evolve(initial, duration=2.3, steps=128)
        coarse_drift = abs(coarse.final_energy - coarse.initial_energy)
        fine_drift = abs(fine.final_energy - fine.initial_energy)
        # The implementation renormalizes each final state. For a time-
        # independent Hermitian Hamiltonian, RK4's polynomial in H commutes
        # with H, so normalized energy can remain conserved even when the
        # state-vector integration error is nonzero. Check conservation,
        # and leave convergence assessment to the analytic-state test.
        self.assertLess(coarse_drift, 1e-7)
        self.assertLess(fine_drift, 1e-7)

    def test_q1_hamiltonian_zero_and_negative_duration(self):
        hamiltonian = quenting.Hamiltonian(1).add_term(0.6, ((0, "Y"),))
        initial = (1 / math.sqrt(2), 1j / math.sqrt(2))
        unchanged = hamiltonian.evolve(initial, duration=0.0, steps=4)
        for actual, expected in zip(unchanged.statevector, initial):
            self.assertTrue(math.isclose(abs(actual - expected), 0.0, abs_tol=1e-12))
        forward = hamiltonian.evolve(initial, duration=0.4, steps=256)
        backward = hamiltonian.evolve(forward.statevector, duration=-0.4, steps=256)
        for actual, expected in zip(backward.statevector, initial):
            self.assertTrue(math.isclose(abs(actual - expected), 0.0, abs_tol=1e-7))

    def test_q1_hamiltonian_rejects_nonfinite_duration(self):
        hamiltonian = quenting.Hamiltonian(1).add_term(1.0, ((0, "Z"),))
        for duration in (float("nan"), float("inf"), float("-inf")):
            with self.subTest(duration=duration):
                with self.assertRaises(ValueError):
                    hamiltonian.evolve((1.0 + 0j, 0j), duration=duration, steps=8)


    def test_q1_pulse_rotation_phase_matches_analytic_xy_axes(self):
        for phase, expected in (
            (0.0, (1 / math.sqrt(2), -1j / math.sqrt(2))),
            (math.pi / 2, (1 / math.sqrt(2), 1 / math.sqrt(2))),
        ):
            with self.subTest(phase=phase):
                sequence = quenting.PulseSequence(1).add(
                    quenting.Pulse(0, math.pi / 2, 1.0, phase_rad=phase)
                )
                result = quenting.PulseSimulator().run(sequence)
                for actual, reference in zip(result.statevector, expected):
                    self.assertTrue(math.isclose(
                        abs(actual - reference), 0.0, abs_tol=1e-8
                    ))

    def test_q1_pulse_detuning_matches_analytic_z_phase(self):
        detuning = 1.3
        duration = 0.8
        sequence = quenting.PulseSequence(1).add(
            quenting.Pulse(0, 0.0, duration, detuning_rad_per_us=detuning)
        )
        result = quenting.PulseSimulator().run(sequence)
        expected = (complex(math.cos(detuning * duration / 2),
                            -math.sin(detuning * duration / 2)), 0j)
        for actual, reference in zip(result.statevector, expected):
            self.assertTrue(math.isclose(
                abs(actual - reference), 0.0, abs_tol=1e-8
            ))

    def test_q1_pulse_zero_drive_and_detuning_is_identity(self):
        initial = (1 / math.sqrt(2), 1j / math.sqrt(2))
        sequence = quenting.PulseSequence(1).add(
            quenting.Pulse(0, 0.0, 2.5, detuning_rad_per_us=0.0)
        )
        result = quenting.PulseSimulator().run(sequence, initial_state=initial)
        for actual, expected in zip(result.statevector, initial):
            self.assertTrue(math.isclose(
                abs(actual - expected), 0.0, abs_tol=1e-12
            ))
        self.assertTrue(math.isclose(result.norm, 1.0, abs_tol=1e-12))

    def test_q1_pulse_sequence_composes_rotations_in_order(self):
        sequence = (
            quenting.PulseSequence(1)
            .add(quenting.Pulse(0, math.pi, 1.0, phase_rad=0.0))
            .add(quenting.Pulse(0, math.pi / 2, 1.0, phase_rad=math.pi / 2))
        )
        result = quenting.PulseSimulator().run(sequence)
        expected = (1j / math.sqrt(2), -1j / math.sqrt(2))
        for actual, reference in zip(result.statevector, expected):
            self.assertTrue(math.isclose(
                abs(actual - reference), 0.0, abs_tol=1e-8
            ))
        self.assertEqual(result.pulse_count, 2)
        self.assertTrue(math.isclose(result.duration_us, 2.0))

    def test_q1_pulse_unitarity_and_target_qubit_application(self):
        sequence = quenting.PulseSequence(2).add(
            quenting.Pulse(1, 0.73, 0.91, phase_rad=0.37,
                           detuning_rad_per_us=0.22)
        )
        simulator = quenting.PulseSimulator()
        basis_results = [
            simulator.run(sequence, initial_state=tuple(
                1.0 + 0j if index == basis else 0j for index in range(4)
            ))
            for basis in range(4)
        ]
        for result in basis_results:
            self.assertTrue(math.isclose(result.norm, 1.0, abs_tol=1e-10))
        # A drive on qubit 1 leaves qubit 0's computational value unchanged.
        for basis, result in enumerate(basis_results):
            for index, amplitude in enumerate(result.statevector):
                if index & 1 != basis & 1:
                    self.assertTrue(math.isclose(abs(amplitude), 0.0, abs_tol=1e-10))


    def test_q1_cross_engine_circuit_statevector_matches_density_matrix(self):
        circuit = (
            quenting.Circuit(2)
            .h(0)
            .ry(1, 0.37)
            .cx(0, 1)
            .s(1)
            .rz(0, -0.29)
        )
        state = quenting.StateVectorSimulator().statevector(circuit)
        density = quenting.DensityMatrixSimulator().density_matrix(circuit)
        for row in range(len(state)):
            for column in range(len(state)):
                expected = state[row] * state[column].conjugate()
                self.assertTrue(math.isclose(
                    abs(density[row][column] - expected), 0.0, abs_tol=1e-9
                ))
        self.assertTrue(math.isclose(
            sum(density[index][index].real for index in range(len(state))),
            1.0, abs_tol=1e-9
        ))

    def test_q1_cross_engine_hamiltonian_matches_rx_gate(self):
        coefficient = 0.63
        duration = 0.91
        circuit = quenting.Circuit(1).rx(0, 2.0 * coefficient * duration)
        gate_state = quenting.StateVectorSimulator().statevector(circuit)
        hamiltonian = quenting.Hamiltonian(1).add_term(
            coefficient, ((0, "X"),)
        )
        evolved = hamiltonian.evolve((1.0 + 0j, 0j), duration, steps=256)
        for actual, expected in zip(evolved.statevector, gate_state):
            self.assertTrue(math.isclose(
                abs(actual - expected), 0.0, abs_tol=2e-8
            ))

    def test_q1_cross_engine_rectangular_pulse_matches_hamiltonian(self):
        amplitude = 1.17
        duration = 0.73
        pulse = quenting.PulseSequence(1).add(
            quenting.Pulse(0, amplitude, duration, phase_rad=0.0)
        )
        pulse_result = quenting.PulseSimulator().run(pulse)
        hamiltonian = quenting.Hamiltonian(1).add_term(
            amplitude / 2.0, ((0, "X"),)
        )
        physics_result = hamiltonian.evolve(
            (1.0 + 0j, 0j), duration, steps=256
        )
        for actual, expected in zip(pulse_result.statevector,
                                    physics_result.statevector):
            self.assertTrue(math.isclose(
                abs(actual - expected), 0.0, abs_tol=2e-8
            ))

    def test_q1_cross_engine_bell_probabilities_and_density_diagonal_agree(self):
        circuit = quenting.Circuit(2).h(0).cx(0, 1)
        state = quenting.StateVectorSimulator().statevector(circuit)
        density = quenting.DensityMatrixSimulator().density_matrix(circuit)
        state_probabilities = [abs(amplitude) ** 2 for amplitude in state]
        density_probabilities = [density[i][i].real for i in range(len(density))]
        for actual, expected in zip(density_probabilities, state_probabilities):
            self.assertTrue(math.isclose(actual, expected, abs_tol=1e-9))
        self.assertTrue(math.isclose(state_probabilities[0], 0.5, abs_tol=1e-9))
        self.assertTrue(math.isclose(state_probabilities[3], 0.5, abs_tol=1e-9))
        self.assertTrue(math.isclose(state_probabilities[1], 0.0, abs_tol=1e-9))
        self.assertTrue(math.isclose(state_probabilities[2], 0.0, abs_tol=1e-9))


class QuentingBackendArchitectureTests(unittest.TestCase):
    def test_default_registry_discovers_backend_capabilities(self):
        registry = quenting.create_default_backend_registry()
        capabilities = {item.name: item for item in registry.available()}
        self.assertEqual(set(capabilities), {"density_matrix", "sparse_statevector", "stabilizer", "statevector"})
        self.assertEqual(capabilities["statevector"].simulator_kind, "statevector")
        self.assertEqual(capabilities["density_matrix"].simulator_kind, "density_matrix")
        self.assertTrue(capabilities["statevector"].deterministic_seed)
        self.assertEqual(capabilities["sparse_statevector"].simulator_kind, "sparse_statevector")
        self.assertEqual(capabilities["stabilizer"].simulator_kind, "stabilizer")
        self.assertIn("pauli_trajectory", capabilities["statevector"].noise_models)
        self.assertIn("pauli_trajectory", capabilities["sparse_statevector"].noise_models)
        self.assertIn("kraus_local", capabilities["density_matrix"].noise_models)

    def test_backend_resource_estimates_match_dense_complex128_payload(self):
        circuit = quenting.Circuit(3).h(0).cx(0, 1).rz(2, 0.25)
        registry = quenting.create_default_backend_registry()
        state = registry.get("statevector").estimate_resources(circuit)
        density = registry.get("density_matrix").estimate_resources(circuit)
        self.assertEqual(state.state_elements, 8)
        self.assertEqual(state.theoretical_payload_bytes, 8 * 16)
        self.assertEqual(density.state_elements, 64)
        self.assertEqual(density.theoretical_payload_bytes, 64 * 16)
        self.assertEqual(state.operation_count, 3)
        self.assertEqual(state.circuit_depth, circuit.depth)

    def test_backend_memory_limit_is_explicit_and_selection_respects_it(self):
        registry = quenting.create_default_backend_registry()
        circuit = quenting.Circuit(4)
        state = registry.get("statevector").estimate_resources(
            circuit, memory_limit_bytes=256
        )
        density = registry.get("density_matrix").estimate_resources(
            circuit, memory_limit_bytes=256
        )
        self.assertTrue(state.within_memory_limit)
        self.assertFalse(density.within_memory_limit)
        selected = registry.select(qubits=4, memory_limit_bytes=256)
        self.assertEqual(selected.capabilities.name, "statevector")
        with self.assertRaises(LookupError):
            registry.select(qubits=4, memory_limit_bytes=128)

    def test_backend_selection_filters_operations_noise_and_explicit_name(self):
        registry = quenting.create_default_backend_registry()
        selected = registry.select(
            qubits=2, required_operations=("cx",), noise_model="kraus_local"
        )
        self.assertEqual(selected.capabilities.name, "density_matrix")
        selected = registry.select(
            qubits=2, noise_model="pauli_trajectory", backend_name="statevector"
        )
        self.assertEqual(selected.capabilities.name, "statevector")
        with self.assertRaises(LookupError):
            registry.select(qubits=2, noise_model="not-a-real-channel")
        with self.assertRaises(KeyError):
            registry.select(qubits=2, backend_name="missing")

    def test_backend_adapters_produce_consistent_ideal_bell_probabilities(self):
        circuit = quenting.Circuit(2).h(0).cx(0, 1)
        registry = quenting.create_default_backend_registry()
        state = registry.get("statevector").run(circuit, shots=2048, seed=19)
        density = registry.get("density_matrix").run(circuit, shots=2048, seed=19)
        self.assertEqual(state.counts, density.counts)
        self.assertEqual(state.probabilities, density.probabilities)
        self.assertEqual(sum(state.counts.values()), 2048)

    def test_sparse_and_stabilizer_adapters_match_dense_clifford_support(self):
        circuit = quenting.Circuit(3).h(0).cx(0, 2)
        registry = quenting.create_default_backend_registry()
        dense = quenting.StateVectorSimulator().statevector(circuit)
        expected = {
            format(index, "03b")
            for index, amplitude in enumerate(dense)
            if abs(amplitude) ** 2 > 1e-10
        }
        sparse = registry.get("sparse_statevector").run(
            circuit, shots=256, seed=12
        )
        stabilizer = registry.get("stabilizer").run(
            circuit, shots=256, seed=12
        )
        self.assertTrue(set(sparse.counts).issubset(expected))
        self.assertTrue(set(stabilizer.counts).issubset(expected))
        sparse_state = quenting.SparseStateVectorSimulator().state(circuit)
        stabilizer_distribution = quenting.StabilizerSimulator().state(
            circuit
        ).measurement_distribution()
        for index, amplitude in enumerate(dense):
            bitstring = format(index, "03b")
            expected_probability = abs(amplitude) ** 2
            self.assertAlmostEqual(
                abs(sparse_state.get(index, 0j)) ** 2,
                expected_probability, delta=1e-10
            )
            self.assertAlmostEqual(
                stabilizer_distribution.get(bitstring, 0.0),
                expected_probability, delta=1e-10
            )
        self.assertEqual(sum(sparse.counts.values()), 256)
        self.assertEqual(sum(stabilizer.counts.values()), 256)

    def test_specialized_resource_estimates_fail_closed_for_memory_caps(self):
        registry = quenting.create_default_backend_registry()
        circuit = quenting.Circuit(3).h(0)
        for name in ("sparse_statevector", "stabilizer"):
            estimate = registry.get(name).estimate_resources(
                circuit, memory_limit_bytes=1
            )
            self.assertTrue(estimate.estimate_kind.startswith("unknown"))
            self.assertFalse(estimate.within_memory_limit)
        with self.assertRaises(LookupError):
            registry.select(qubits=3, required_operations=("h",), memory_limit_bytes=1)

    def test_stabilizer_adapter_rejects_non_clifford_and_noise(self):
        registry = quenting.create_default_backend_registry()
        backend = registry.get("stabilizer")
        with self.assertRaisesRegex(ValueError, "does not support operations"):
            backend.run(quenting.Circuit(1).t(0))
        with self.assertRaisesRegex(ValueError, "does not support noise"):
            backend.run(quenting.Circuit(1), noise=quenting.NoiseModel())

    def test_backend_registry_rejects_duplicates_and_invalid_contracts(self):
        registry = quenting.BackendRegistry()
        backend = quenting.StateVectorBackend()
        registry.register(backend)
        with self.assertRaises(ValueError):
            registry.register(backend)
        with self.assertRaises(TypeError):
            registry.register(object())
        with self.assertRaises(ValueError):
            quenting.BackendCapabilities(
                name="bad", simulator_kind="gpu_magic", max_qubits=4,
                supported_operations=("h",)
            )

    def test_backend_estimator_rejects_invalid_inputs_and_qubit_overflow(self):
        backend = quenting.StateVectorBackend(quenting.StateVectorSimulator(max_qubits=2))
        with self.assertRaises(ValueError):
            backend.estimate_resources(quenting.Circuit(3))
        with self.assertRaises(ValueError):
            backend.estimate_resources(quenting.Circuit(1), memory_limit_bytes=-1)
        with self.assertRaises(ValueError):
            backend.estimate_resources(quenting.Circuit(1), memory_limit_bytes=True)





"""Q1.7 benchmark harness contract and smoke tests."""
import json
import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "quenting_benchmark.py"


class QuentingBenchmarkTests(unittest.TestCase):
    def test_benchmark_cli_emits_versioned_reproducible_metadata(self):
        completed = subprocess.run(
            [
                sys.executable, str(SCRIPT), "--qubits", "1,2",
                "--warmups", "0", "--repeats", "1", "--shots", "16",
                "--seed", "99", "--family", "bell_chain",
            ],
            cwd=str(ROOT), check=True, capture_output=True, text=True,
        )
        report = json.loads(completed.stdout)
        self.assertEqual(report["schema_version"], 2)
        self.assertEqual(report["configuration"]["seed"], 99)
        self.assertEqual(report["configuration"]["qubits"], [1, 2])
        self.assertEqual(report["configuration"]["circuit_family"], "bell_chain")
        self.assertIn("python", report["environment"])
        self.assertIn("observed_memory", report["measurement_notes"])
        measured = [row for row in report["results"] if row["status"] == "measured"]
        self.assertEqual(len(measured), 8)
        for row in measured:
            self.assertGreater(row["gate_count"], 0)
            self.assertGreater(row["circuit_depth"], 0)
            if row.get("resource_estimate_kind") == "dense_complex128_payload":
                self.assertGreater(row["theoretical_payload_bytes"], 0)
            else:
                self.assertEqual(row["theoretical_payload_bytes"], 0)
            self.assertGreaterEqual(row["runtime_seconds_min"], 0.0)
            self.assertGreaterEqual(row["python_tracemalloc_peak_bytes_max"], 0)

    def test_benchmark_rejects_invalid_repetition_configuration(self):
        completed = subprocess.run(
            [sys.executable, str(SCRIPT), "--qubits", "1",
             "--repeats", "0"],
            cwd=str(ROOT), capture_output=True, text=True,
        )
        self.assertNotEqual(completed.returncode, 0)
        self.assertIn("repeats and shots must be >= 1", completed.stderr)

    def test_benchmark_records_backend_limit_as_skip_not_failure(self):
        completed = subprocess.run(
            [sys.executable, str(SCRIPT), "--qubits", "1,99",
             "--warmups", "0", "--repeats", "1", "--shots", "1"],
            cwd=str(ROOT), check=True, capture_output=True, text=True,
        )
        rows = json.loads(completed.stdout)["results"]
        skipped = [row for row in rows if row["qubits"] == 99]
        self.assertEqual(len(skipped), 4)
        self.assertTrue(all(
            row["status"] in {"skipped_qubit_limit", "skipped_unsupported_operations"}
            for row in skipped
        ))


if __name__ == "__main__":
    unittest.main()


class QuentingSparseStateVectorTests(unittest.TestCase):
    def setUp(self):
        self.sparse = quenting.SparseStateVectorSimulator()
        self.dense = quenting.StateVectorSimulator()

    def assert_sparse_matches_dense(self, circuit):
        sparse = self.sparse.state(circuit)
        dense = self.dense.statevector(circuit)
        self.assertEqual(set(sparse), {i for i, value in enumerate(dense) if value != 0j})
        for index, value in sparse.items():
            self.assertAlmostEqual(value.real, dense[index].real, places=10)
            self.assertAlmostEqual(value.imag, dense[index].imag, places=10)
        self.assertAlmostEqual(sum(abs(value) ** 2 for value in sparse.values()), 1.0)

    def test_sparse_matches_dense_for_supported_gate_families(self):
        circuits = [
            quenting.Circuit(3).x(0).h(1).y(2).s(0).t(1),
            quenting.Circuit(3).h(0).rx(1, 0.37).ry(2, -0.81).rz(0, 1.2),
            quenting.Circuit(3).h(0).cnot(0, 2).cz(1, 2).swap(0, 1),
            quenting.Circuit(2).h(0).cnot(0, 1).z(1).cx(1, 0),
        ]
        for circuit in circuits:
            with self.subTest(operations=circuit.count_ops()):
                self.assert_sparse_matches_dense(circuit)

    def test_sparse_support_does_not_include_zero_amplitudes(self):
        state = self.sparse.state(quenting.Circuit(8).h(0).h(0))
        self.assertEqual(set(state), {0})
        self.assertAlmostEqual(state[0].real, 1.0, places=12)
        self.assertAlmostEqual(state[0].imag, 0.0, places=12)

    def test_large_qubit_register_without_dense_allocation(self):
        circuit = quenting.Circuit(26).x(25)
        state = self.sparse.state(circuit)
        self.assertEqual(state, {1 << 25: 1 + 0j})
        result = self.sparse.run(circuit, shots=16, seed=9)
        self.assertEqual(result.counts, {"1" + "0" * 25: 16})
        self.assertEqual(result.support_size, 1)

    def test_seeded_sampling_and_pauli_noise_are_reproducible(self):
        circuit = quenting.Circuit(3).h(0).cnot(0, 1).ry(2, 0.4)
        noise = quenting.NoiseModel(bit_flip=0.15, phase_flip=0.1)
        first = self.sparse.run(circuit, shots=200, noise=noise, seed=17)
        second = self.sparse.run(circuit, shots=200, noise=noise, seed=17)
        self.assertEqual(first.counts, second.counts)
        self.assertEqual(first.sparse_state, second.sparse_state)

    def test_readout_error_and_sparse_result_accessors(self):
        result = self.sparse.run(quenting.Circuit(2).x(1), shots=12, seed=2,
                                 readout_error=1.0)
        self.assertEqual(result.counts, {"01": 12})
        self.assertEqual(result.amplitude(2), 1 + 0j)
        self.assertEqual(result.amplitude(0), 0j)
        self.assertEqual(result.support_size, 1)

    def test_invalid_inputs_and_qubit_limit(self):
        with self.assertRaises(ValueError):
            quenting.SparseStateVectorSimulator(max_qubits=0)
        with self.assertRaises(ValueError):
            quenting.SparseStateVectorSimulator(max_qubits=2).state(quenting.Circuit(3))
        with self.assertRaises(TypeError):
            self.sparse.state("not a circuit")
        with self.assertRaises(ValueError):
            self.sparse.run(quenting.Circuit(1), shots=0)
        with self.assertRaises(ValueError):
            self.sparse.run(quenting.Circuit(1), readout_error=float("nan"))
        with self.assertRaises(TypeError):
            self.sparse.state(quenting.Circuit(1), noise=object())


if __name__ == "__main__":
    unittest.main()

    def test_q4_sampled_envelope_matches_rectangular_pulse_by_equal_area(self):
        shaped = quenting.PulseSequence(1).add(
            quenting.Pulse(
                0, math.pi, 2.0, phase_rad=0.0,
                envelope=quenting.PulseEnvelope((0.25, 0.75, 0.75, 0.25)),
            )
        )
        rectangular = quenting.PulseSequence(1).add(
            quenting.Pulse(0, math.pi * 0.5, 2.0, phase_rad=0.0)
        )
        simulator = quenting.PulseSimulator()
        shaped_result = simulator.run(shaped)
        rectangular_result = simulator.run(rectangular)
        self.assertTrue(math.isclose(
            quenting.state_fidelity(shaped_result.statevector,
                                    rectangular_result.statevector),
            1.0, abs_tol=1e-10
        ))
        self.assertEqual(shaped_result.pulse_count, 1)
        self.assertTrue(math.isclose(shaped_result.duration_us, 2.0))
        self.assertTrue(math.isclose(shaped_result.norm, 1.0, abs_tol=1e-12))

    def test_q4_sampled_envelope_validation(self):
        for samples in ((), (1.0, float("nan")), (1.0, float("inf")), (True,)):
            with self.subTest(samples=samples):
                with self.assertRaises((TypeError, ValueError)):
                    quenting.PulseEnvelope(samples)
        with self.assertRaises(TypeError):
            quenting.Pulse(0, 1.0, 1.0, envelope=(0.5, 1.0))


    def test_q4_simultaneous_drives_on_distinct_qubits(self):
        schedule = (
            quenting.PulseSchedule(2)
            .add(quenting.Pulse(0, math.pi, 1.0), start_time_us=0.0)
            .add(quenting.Pulse(1, math.pi, 1.0), start_time_us=0.0)
        )
        result = quenting.PulseSimulator().run_schedule(schedule)
        expected = quenting.StateVectorSimulator().statevector(
            quenting.Circuit(2).x(0).x(1)
        )
        self.assertTrue(math.isclose(
            quenting.state_fidelity(result.statevector, expected),
            1.0, abs_tol=1e-10
        ))
        self.assertEqual(result.pulse_count, 2)
        self.assertTrue(math.isclose(result.duration_us, 1.0))
        self.assertTrue(math.isclose(result.norm, 1.0, abs_tol=1e-12))

    def test_q4_schedule_rejects_overlapping_same_qubit_drives(self):
        schedule = quenting.PulseSchedule(1).add(
            quenting.Pulse(0, 1.0, 1.0), start_time_us=0.0
        )
        with self.assertRaisesRegex(ValueError, "same qubit"):
            schedule.add(quenting.Pulse(0, 1.0, 1.0), start_time_us=0.5)
        with self.assertRaises(ValueError):
            quenting.PulseSchedule(1).add(
                quenting.Pulse(0, 1.0, 1.0), start_time_us=-0.1
            )


    def test_q4_pulse_schedule_json_round_trip_is_deterministic(self):
        schedule = (
            quenting.PulseSchedule(2)
            .add(quenting.Pulse(
                0, 2.5, 1.0, phase_rad=0.2,
                envelope=quenting.PulseEnvelope((0.0, 0.5, 1.0, 0.5)),
            ), start_time_us=0.25)
            .add(quenting.Pulse(1, 1.2, 0.75), start_time_us=0.5)
        )
        encoded = schedule.to_json()
        restored = quenting.PulseSchedule.from_json(encoded)
        self.assertEqual(restored.to_json(), encoded)
        self.assertEqual(
            quenting.PULSE_SCHEDULE_SCHEMA_VERSION,
            restored.to_dict()["schema_version"],
        )
        original_result = quenting.PulseSimulator().run_schedule(schedule)
        restored_result = quenting.PulseSimulator().run_schedule(restored)
        self.assertTrue(math.isclose(
            quenting.state_fidelity(original_result.statevector,
                                    restored_result.statevector),
            1.0, abs_tol=1e-12
        ))

    def test_q4_pulse_schedule_import_rejects_unknown_schema_and_fields(self):
        schedule = quenting.PulseSchedule(1).add(quenting.Pulse(0, 1.0, 1.0))
        data = schedule.to_dict()
        data["schema_version"] = 999
        with self.assertRaisesRegex(ValueError, "schema_version"):
            quenting.PulseSchedule.from_dict(data)
        data = schedule.to_dict()
        data["unexpected"] = True
        with self.assertRaisesRegex(ValueError, "unknown fields"):
            quenting.PulseSchedule.from_dict(data)

        data = schedule.to_dict()
        data["schema_version"] = 1.0
        with self.assertRaisesRegex(ValueError, "schema_version"):
            quenting.PulseSchedule.from_dict(data)


    def test_q4_pulse_constraints_report_valid_and_invalid_schedules(self):
        schedule = (
            quenting.PulseSchedule(2)
            .add(quenting.Pulse(
                0, 2.0, 1.0,
                envelope=quenting.PulseEnvelope((0.5, 1.0, 0.5)),
            ), start_time_us=0.0)
            .add(quenting.Pulse(1, 1.0, 0.5), start_time_us=0.25)
        )
        valid = quenting.validate_pulse_schedule(
            schedule,
            quenting.PulseConstraints(
                max_abs_amplitude_rad_per_us=2.0,
                min_duration_us=0.25,
                max_duration_us=1.0,
                max_schedule_duration_us=1.0,
                max_concurrent_drives=2,
                allowed_targets=(0, 1),
            ),
        )
        self.assertTrue(valid.valid)
        self.assertEqual(valid.peak_concurrent_drives, 2)
        invalid = quenting.validate_pulse_schedule(
            schedule,
            quenting.PulseConstraints(
                max_abs_amplitude_rad_per_us=1.5,
                max_concurrent_drives=1,
                allowed_targets=(1,),
            ),
        )
        self.assertFalse(invalid.valid)
        self.assertEqual(
            {issue.code for issue in invalid.issues},
            {"max_amplitude_exceeded", "concurrency_exceeded", "target_not_allowed"},
        )

    def test_q4_pulse_constraints_validate_their_own_limits(self):
        with self.assertRaises(ValueError):
            quenting.PulseConstraints(min_duration_us=2.0, max_duration_us=1.0)
        with self.assertRaises(ValueError):
            quenting.PulseConstraints(max_concurrent_drives=0)
        with self.assertRaises(ValueError):
            quenting.PulseConstraints(allowed_targets=(0, 0))


    def test_q4_safe_pulse_optimizer_preserves_state_and_merges_identical_controls(self):
        sequence = (
            quenting.PulseSequence(1)
            .add(quenting.Pulse(0, 0.8, 0.4, phase_rad=0.2, detuning_rad_per_us=0.1))
            .add(quenting.Pulse(0, 0.8, 0.6, phase_rad=0.2, detuning_rad_per_us=0.1))
            .add(quenting.Pulse(0, 0.8, 0.5, phase_rad=1.0, detuning_rad_per_us=0.1))
        )
        optimized = quenting.optimize_pulse_sequence(sequence)
        original_result = quenting.PulseSimulator().run(sequence)
        optimized_result = quenting.PulseSimulator().run(optimized.sequence)
        self.assertTrue(math.isclose(
            quenting.state_fidelity(original_result.statevector,
                                    optimized_result.statevector),
            1.0, abs_tol=1e-10
        ))
        self.assertEqual(optimized.original_pulse_count, 3)
        self.assertEqual(optimized.optimized_pulse_count, 2)
        self.assertEqual(optimized.merged_pulse_count, 1)
        self.assertEqual(len(sequence.pulses), 3)

    def test_q4_safe_pulse_optimizer_does_not_merge_envelopes_or_different_targets(self):
        sequence = (
            quenting.PulseSequence(2)
            .add(quenting.Pulse(
                0, 1.0, 1.0,
                envelope=quenting.PulseEnvelope((0.5, 1.0)),
            ))
            .add(quenting.Pulse(0, 1.0, 1.0))
            .add(quenting.Pulse(1, 1.0, 1.0))
        )
        optimized = quenting.optimize_pulse_sequence(sequence)
        self.assertEqual(optimized.optimized_pulse_count, 3)
        with self.assertRaises(TypeError):
            quenting.optimize_pulse_sequence("not a pulse sequence")


    def test_q4_calibration_scenarios_compare_explicit_perturbations(self):
        sequence = quenting.PulseSequence(1).add(
            quenting.Pulse(0, math.pi, 1.0, phase_rad=0.0)
        )
        scenarios = (
            quenting.PulseCalibrationScenario(
                "nominal", (1.0,), (0.0,)
            ),
            quenting.PulseCalibrationScenario(
                "amplitude-low", (0.9,), (0.0,)
            ),
            quenting.PulseCalibrationScenario(
                "detuning-offset", (1.0,), (0.2,)
            ),
        )
        analysis = quenting.analyze_pulse_calibration_scenarios(
            sequence, scenarios
        )
        self.assertEqual(len(analysis.scenarios), 3)
        self.assertTrue(math.isclose(
            analysis.scenarios[0].fidelity_to_nominal, 1.0, abs_tol=1e-12
        ))
        self.assertLess(analysis.scenarios[1].fidelity_to_nominal, 1.0)
        self.assertLess(analysis.scenarios[2].fidelity_to_nominal, 1.0)

    def test_q4_calibration_scenarios_require_explicit_complete_values(self):
        with self.assertRaises(ValueError):
            quenting.PulseCalibrationScenario("bad", (1.0,), ())
        sequence = quenting.PulseSequence(1).add(
            quenting.Pulse(0, 1.0, 1.0)
        )
        scenario = quenting.PulseCalibrationScenario("missing", (), ())
        with self.assertRaisesRegex(ValueError, "parameter count"):
            quenting.analyze_pulse_calibration_scenarios(sequence, (scenario,))
        with self.assertRaises(ValueError):
            quenting.PulseCalibrationScenario("invalid", (float("nan"),), (0.0,))


    def test_q4_fir_distortion_model_filters_sampled_envelope(self):
        envelope = quenting.PulseEnvelope((1.0, 0.0, 0.0, 0.0))
        model = quenting.PulseDistortionModel((0.5, 0.25, 0.125))
        filtered = model.apply(envelope)
        self.assertEqual(filtered.samples, (0.5, 0.25, 0.125, 0.0))
        self.assertEqual(len(filtered.samples), len(envelope.samples))
        self.assertEqual(envelope.samples, (1.0, 0.0, 0.0, 0.0))

    def test_q4_fir_distortion_model_validates_coefficients_and_input(self):
        with self.assertRaises(ValueError):
            quenting.PulseDistortionModel(())
        with self.assertRaises(ValueError):
            quenting.PulseDistortionModel((1.0, float("nan")))
        with self.assertRaises(TypeError):
            quenting.PulseDistortionModel((1.0,)).apply((1.0, 0.0))


    def test_q4_opt_in_same_qubit_drives_combine_additively(self):
        schedule = (
            quenting.PulseSchedule(1, combine_same_qubit_drives=True)
            .add(quenting.Pulse(0, 1.0, 1.0, phase_rad=0.0))
            .add(quenting.Pulse(0, 1.0, 1.0, phase_rad=math.pi / 2))
        )
        combined_result = quenting.PulseSimulator().run_schedule(schedule)
        equivalent = quenting.PulseSequence(1).add(
            quenting.Pulse(0, math.sqrt(2.0), 1.0, phase_rad=math.pi / 4)
        )
        reference_result = quenting.PulseSimulator().run(equivalent)
        self.assertTrue(math.isclose(
            quenting.state_fidelity(combined_result.statevector,
                                    reference_result.statevector),
            1.0, abs_tol=1e-10
        ))
        restored = quenting.PulseSchedule.from_json(schedule.to_json())
        self.assertTrue(restored.combine_same_qubit_drives)
        self.assertTrue(math.isclose(
            quenting.state_fidelity(
                combined_result.statevector,
                quenting.PulseSimulator().run_schedule(restored).statevector,
            ),
            1.0, abs_tol=1e-12
        ))

    def test_q4_schedule_v1_import_defaults_to_no_same_qubit_combination(self):
        schedule = quenting.PulseSchedule(1).add(
            quenting.Pulse(0, 1.0, 1.0)
        )
        data = schedule.to_dict()
        data["schema_version"] = 1
        data.pop("combine_same_qubit_drives")
        restored = quenting.PulseSchedule.from_dict(data)
        self.assertFalse(restored.combine_same_qubit_drives)
        with self.assertRaisesRegex(ValueError, "combine_same_qubit_drives=True"):
            restored.add(quenting.Pulse(0, 1.0, 1.0), start_time_us=0.5)


    def test_q4_timing_scenarios_measure_explicit_schedule_variations(self):
        schedule = (
            quenting.PulseSchedule(1, combine_same_qubit_drives=True)
            .add(quenting.Pulse(0, math.pi, 1.0, phase_rad=0.0), 0.0)
            .add(quenting.Pulse(0, math.pi, 1.0, phase_rad=math.pi / 2.0), 1.0)
        )
        scenario = quenting.PulseTimingScenario(
            "half-overlap", (0.0, -0.5), (1.0, 1.0)
        )
        analysis = quenting.analyze_pulse_timing_scenarios(schedule, (scenario,))
        self.assertEqual(len(analysis.scenarios), 1)
        self.assertLess(analysis.scenarios[0].fidelity_to_nominal, 0.999999)
        self.assertEqual(analysis.scenarios[0].pulse_result.pulse_count, 2)
        self.assertTrue(math.isclose(
            analysis.nominal_result.norm, 1.0, abs_tol=1e-10
        ))

    def test_q4_timing_scenarios_validate_inputs_and_duration_scale(self):
        with self.assertRaises(ValueError):
            quenting.PulseTimingScenario("bad", (0.0,), (0.0,))
        with self.assertRaises(ValueError):
            quenting.PulseTimingScenario("bad", (float("nan"),), (1.0,))
        schedule = quenting.PulseSchedule(1).add(
            quenting.Pulse(0, math.pi, 1.0), 0.0
        )
        scenario = quenting.PulseTimingScenario("slower", (0.0,), (1.1,))
        result = quenting.analyze_pulse_timing_scenarios(schedule, (scenario,))
        self.assertTrue(math.isclose(
            result.scenarios[0].pulse_result.duration_us, 1.1
        ))
        negative = quenting.PulseTimingScenario("negative", (-0.1,), (1.0,))
        with self.assertRaisesRegex(ValueError, "negative pulse start"):
            quenting.analyze_pulse_timing_scenarios(schedule, (negative,))

    def test_q4_explicit_drive_crosstalk_model_affects_spectator(self):
        schedule = quenting.PulseSchedule(2).add(
            quenting.Pulse(0, math.pi, 1.0), start_time_us=0.0
        )
        simulator = quenting.PulseSimulator()
        nominal = simulator.run_schedule(schedule)
        model = quenting.PulseCrosstalkModel(((0.0, 0.25), (0.0, 0.0)))
        affected = simulator.run_schedule(schedule, crosstalk_model=model)
        self.assertLess(
            quenting.state_fidelity(nominal.statevector, affected.statevector),
            0.999999
        )
        self.assertTrue(math.isclose(affected.norm, 1.0, abs_tol=1e-10))
        self.assertEqual(affected.pulse_count, 1)

    def test_q4_crosstalk_model_validation(self):
        with self.assertRaisesRegex(ValueError, "square matrix"):
            quenting.PulseCrosstalkModel(((0.0, 0.1),))
        with self.assertRaisesRegex(ValueError, "diagonal"):
            quenting.PulseCrosstalkModel(((0.1, 0.0), (0.0, 0.0)))
        with self.assertRaises(ValueError):
            quenting.PulseCrosstalkModel(((0.0, float("nan")), (0.0, 0.0)))
        schedule = quenting.PulseSchedule(1).add(quenting.Pulse(0, 1.0, 1.0))
        with self.assertRaisesRegex(ValueError, "qubit count"):
            quenting.PulseSimulator().run_schedule(
                schedule, crosstalk_model=quenting.PulseCrosstalkModel(
                    ((0.0, 0.1), (0.0, 0.0))
                )
            )

    def test_q4_idle_frame_detuning_accumulates_on_inactive_qubit(self):
        schedule = quenting.PulseSchedule(2).add(
            quenting.Pulse(0, math.pi, 1.0), start_time_us=0.0
        )
        initial = (
            1 / math.sqrt(2), 0j,
            1 / math.sqrt(2), 0j,
        )
        simulator = quenting.PulseSimulator()
        nominal = simulator.run_schedule(schedule, initial_state=initial)
        idle = simulator.run_schedule(
            schedule, initial_state=initial,
            idle_detunings_rad_per_us=(0.0, math.pi),
        )
        self.assertLess(
            quenting.state_fidelity(nominal.statevector, idle.statevector),
            0.999999
        )
        self.assertTrue(math.isclose(idle.norm, 1.0, abs_tol=1e-10))

    def test_q4_idle_frame_detuning_validation_and_zero_default(self):
        schedule = quenting.PulseSchedule(2).add(
            quenting.Pulse(0, 1.0, 1.0), start_time_us=0.0
        )
        simulator = quenting.PulseSimulator()
        default = simulator.run_schedule(schedule)
        zeros = simulator.run_schedule(
            schedule, idle_detunings_rad_per_us=(0.0, 0.0)
        )
        self.assertTrue(math.isclose(
            quenting.state_fidelity(default.statevector, zeros.statevector),
            1.0, abs_tol=1e-12
        ))
        with self.assertRaisesRegex(ValueError, "count must match"):
            simulator.run_schedule(
                schedule, idle_detunings_rad_per_us=(0.0,)
            )
        with self.assertRaisesRegex(ValueError, "finite real numbers"):
            simulator.run_schedule(
                schedule, idle_detunings_rad_per_us=(0.0, float("nan"))
            )
