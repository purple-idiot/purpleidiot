"""Q6.4 dependency-aware scheduling and resource-report tests."""
import math
import unittest

from idiot.quenting import (
    Chip, Circuit, TargetProfile, schedule_circuit,
)


class CircuitSchedulingTests(unittest.TestCase):
    def test_independent_gates_overlap_and_dependencies_are_preserved(self):
        circuit = Circuit(3).h(0).x(1).cx(0, 2).rz(1, 0.5)
        result = schedule_circuit(
            circuit, {"h": 2.0, "x": 1.0, "cx": 3.0, "rz": 1.0}, "ns"
        )
        by_index = {item.operation_index: item for item in result.operations}
        self.assertEqual(by_index[0].start_time, 0.0)
        self.assertEqual(by_index[1].start_time, 0.0)
        self.assertEqual(by_index[2].start_time, 2.0)
        self.assertEqual(by_index[3].start_time, 1.0)
        self.assertEqual(result.report.makespan, 5.0)
        self.assertEqual(result.report.dependency_depth, 2)
        self.assertEqual(result.report.critical_path_time, 5.0)
        self.assertEqual(result.report.peak_parallel_gates, 2)
        self.assertEqual(result.report.time_unit, "ns")

    def test_resource_capacity_serializes_unrelated_gates(self):
        circuit = Circuit(2).h(0).x(1)
        result = schedule_circuit(
            circuit, {"h": 2.0, "x": 1.0}, "us",
            resource_capacities={"drive": 1},
            operation_resources={0: ("drive",), 1: ("drive",)},
        )
        by_index = {item.operation_index: item for item in result.operations}
        self.assertEqual(by_index[0].start_time, 0.0)
        self.assertEqual(by_index[1].start_time, 2.0)
        self.assertEqual(result.report.makespan, 3.0)
        usage = result.report.resource_usage[0]
        self.assertEqual(usage.resource, "drive")
        self.assertEqual(usage.peak_usage, 1)
        self.assertEqual(usage.busy_time, 3.0)
        self.assertTrue(math.isclose(usage.utilization, 1.0))

    def test_resource_capacity_allows_declared_parallelism(self):
        circuit = Circuit(3).h(0).x(1).z(2)
        result = schedule_circuit(
            circuit, {"h": 2.0, "x": 1.0, "z": 3.0}, "ns",
            resource_capacities={"readout-drive": 2},
            operation_resources={0: ("readout-drive",), 1: ("readout-drive",),
                                 2: ("readout-drive",)},
        )
        by_index = {item.operation_index: item for item in result.operations}
        self.assertEqual(by_index[0].start_time, 0.0)
        self.assertEqual(by_index[1].start_time, 0.0)
        self.assertEqual(by_index[2].start_time, 1.0)
        self.assertEqual(result.report.peak_parallel_gates, 2)
        self.assertEqual(result.report.makespan, 4.0)

    def test_resource_conflict_later_in_candidate_interval_is_detected(self):
        circuit = Circuit(3).h(1).x(1).z(2)
        result = schedule_circuit(
            circuit, {"h": 5.0, "x": 5.0, "z": 10.0}, "ns",
            resource_capacities={"shared-control": 1},
            operation_resources={1: ("shared-control",), 2: ("shared-control",)},
        )
        by_index = {item.operation_index: item for item in result.operations}
        self.assertEqual(by_index[1].start_time, 5.0)
        self.assertEqual(by_index[2].start_time, 10.0)
        self.assertEqual(by_index[2].finish_time, 20.0)

    def test_operation_duration_overrides_gate_default(self):
        circuit = Circuit(2).h(0).h(1).cx(0, 1)
        result = schedule_circuit(
            circuit, {"h": 1.0, 1: 4.0, "cx": 2.0}, "cycles"
        )
        by_index = {item.operation_index: item for item in result.operations}
        self.assertEqual(by_index[1].duration, 4.0)
        self.assertEqual(by_index[2].start_time, 4.0)
        self.assertEqual(result.report.makespan, 6.0)

    def test_target_profile_validation(self):
        circuit = Circuit(2).h(0).cx(0, 1)
        target = TargetProfile(
            "target-a", 2, ("h", "cx"), connectivity=((0, 1),)
        )
        result = schedule_circuit(
            circuit, {"h": 1.0, "cx": 2.0}, "ns", target_profile=target
        )
        self.assertEqual(result.report.target_id, "target-a")
        incompatible = TargetProfile("target-b", 2, ("h",), connectivity=((0, 1),))
        with self.assertRaisesRegex(ValueError, "incompatible with target"):
            schedule_circuit(
                circuit, {"h": 1.0, "cx": 2.0}, "ns",
                target_profile=incompatible,
            )

    def test_chip_schedule_facade(self):
        chip = Chip("schedule-chip", qubits=2)
        result = chip.schedule(chip.circuit().h(0).x(1), {"h": 1.0, "x": 2.0}, "ns")
        self.assertEqual(result.report.gate_count, 2)
        self.assertEqual(result.report.makespan, 2.0)

    def test_invalid_duration_resources_and_units_fail_closed(self):
        circuit = Circuit(1).h(0)
        with self.assertRaisesRegex(ValueError, "explicit duration"):
            schedule_circuit(circuit, {}, "ns")
        with self.assertRaises(ValueError):
            schedule_circuit(circuit, {"h": 0}, "ns")
        with self.assertRaises(ValueError):
            schedule_circuit(circuit, {"h": 1}, "")
        with self.assertRaises(ValueError):
            schedule_circuit(
                circuit, {"h": 1}, "ns",
                resource_capacities={"drive": 0},
            )
        with self.assertRaises(ValueError):
            schedule_circuit(
                circuit, {"h": 1}, "ns",
                resource_capacities={"drive": 1},
                operation_resources={0: ("missing",)},
            )

    def test_empty_circuit_reports_zero_cost(self):
        result = schedule_circuit(Circuit(2), {}, "ns")
        self.assertEqual(result.report.gate_count, 0)
        self.assertEqual(result.report.makespan, 0.0)
        self.assertEqual(result.report.average_parallelism, 0.0)


if __name__ == "__main__":
    unittest.main()
