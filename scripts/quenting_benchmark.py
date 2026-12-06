#!/usr/bin/env python3
"""Reproducible Quenting simulator benchmark harness; MPS measurements use an optional extra.

Timings are observations for the current Python/runtime/hardware environment,
not CI performance gates or promises of simulator throughput.
"""
import argparse
import json
import math
import platform
import statistics
import sys
import time
import tracemalloc

from idiot.quenting import Circuit, create_default_backend_registry


SCHEMA_VERSION = 2
DEFAULT_SEED = 1729


def build_circuit(qubits, family="layered"):
    """Build a deterministic representative circuit without random inputs."""
    circuit = Circuit(qubits)
    if family == "bell_chain":
        circuit.h(0)
        for target in range(1, qubits):
            circuit.cx(target - 1, target)
        return circuit
    if family != "layered":
        raise ValueError("unsupported circuit family: {}".format(family))
    for qubit in range(qubits):
        circuit.h(qubit)
    for layer in range(2):
        for qubit in range(qubits):
            circuit.rx(qubit, 0.17 * (qubit + 1) * (layer + 1))
        for control in range(qubits - 1):
            circuit.cx(control, control + 1)
        for qubit in range(qubits):
            circuit.rz(qubit, -0.11 * (qubit + 1) * (layer + 1))
    return circuit


def benchmark_backend(backend, circuit, shots, seed, warmups, repeats):
    for _ in range(warmups):
        backend.run(circuit, shots=shots, seed=seed)
    durations = []
    peak_allocations = []
    tracemalloc.start()
    try:
        for _ in range(repeats):
            tracemalloc.reset_peak()
            started = time.perf_counter()
            backend.run(circuit, shots=shots, seed=seed)
            durations.append(time.perf_counter() - started)
            _, peak = tracemalloc.get_traced_memory()
            peak_allocations.append(peak)
    finally:
        tracemalloc.stop()
    return {
        "runtime_seconds_min": min(durations),
        "runtime_seconds_median": statistics.median(durations),
        "python_tracemalloc_peak_bytes_max": max(peak_allocations),
    }


def run_benchmarks(qubits_values, warmups=1, repeats=3, shots=128,
                   seed=DEFAULT_SEED, family="layered", include_mps=False,
                   mps_max_bond_dimension=None, mps_truncation_tolerance=0.0):
    if warmups < 0 or repeats < 1 or shots < 1:
        raise ValueError("warmups must be >= 0; repeats and shots must be >= 1")
    if (isinstance(mps_truncation_tolerance, bool) or
            not isinstance(mps_truncation_tolerance, (int, float)) or
            not math.isfinite(mps_truncation_tolerance) or
            not 0.0 <= mps_truncation_tolerance < 1.0):
        raise ValueError("mps_truncation_tolerance must be between 0 and 1")
    if (mps_max_bond_dimension is not None and
            (isinstance(mps_max_bond_dimension, bool) or
             not isinstance(mps_max_bond_dimension, int) or
             mps_max_bond_dimension < 1)):
        raise ValueError("mps_max_bond_dimension must be a positive integer or None")
    qubits_values = list(qubits_values)
    if not qubits_values:
        raise ValueError("qubit counts must contain at least one positive integer")
    for qubit_count in qubits_values:
        if (isinstance(qubit_count, bool) or not isinstance(qubit_count, int)
                or qubit_count < 1):
            raise ValueError("qubit counts must be positive integers")
    registry = create_default_backend_registry()
    rows = []
    mps_backend = None
    mps_unavailable = None
    if include_mps:
        try:
            from idiot.quenting import MPSSimulator
            mps_backend = MPSSimulator(
                max_qubits=max(qubits_values),
                max_bond_dimension=mps_max_bond_dimension,
                truncation_tolerance=mps_truncation_tolerance,
            )
        except ImportError as exc:
            mps_unavailable = str(exc)
    for qubits in qubits_values:
        circuit = build_circuit(qubits, family=family)
        for capabilities in registry.available():
            backend = registry.get(capabilities.name)
            if qubits > capabilities.max_qubits:
                rows.append({
                    "backend": capabilities.name,
                    "simulator_kind": capabilities.simulator_kind,
                    "qubits": qubits,
                    "status": "skipped_qubit_limit",
                    "max_qubits": capabilities.max_qubits,
                })
                continue
            unsupported = sorted(
                set(circuit.count_ops()) - set(capabilities.supported_operations)
            )
            if unsupported:
                rows.append({
                    "backend": capabilities.name,
                    "simulator_kind": capabilities.simulator_kind,
                    "qubits": qubits,
                    "status": "skipped_unsupported_operations",
                    "unsupported_operations": unsupported,
                })
                continue
            estimate = backend.estimate_resources(circuit)
            observed = benchmark_backend(
                backend, circuit, shots, seed, warmups, repeats
            )
            rows.append({
                "backend": capabilities.name,
                "simulator_kind": capabilities.simulator_kind,
                "qubits": qubits,
                "circuit_family": family,
                "gate_count": estimate.operation_count,
                "circuit_depth": estimate.circuit_depth,
                "shots": shots,
                "seed": seed,
                "status": "measured",
                "theoretical_payload_bytes": estimate.theoretical_payload_bytes,
                "resource_estimate_kind": estimate.estimate_kind,
                "warmups": warmups,
                "repeats": repeats,
                **observed
            })
        if include_mps:
            if mps_backend is None:
                rows.append({
                    "backend": "mps",
                    "simulator_kind": "matrix_product_state",
                    "qubits": qubits,
                    "circuit_family": family,
                    "status": "skipped_optional_dependency",
                    "install_hint": "pip install purple-idiot[mps]",
                    "reason": mps_unavailable,
                })
            else:
                observed = benchmark_backend(
                    mps_backend, circuit, shots, seed, warmups, repeats
                )
                state = mps_backend.state(circuit)
                diagnostics = state.diagnostics
                rows.append({
                    "backend": "mps",
                    "simulator_kind": "matrix_product_state",
                    "qubits": qubits,
                    "circuit_family": family,
                    "gate_count": len(circuit.operations),
                    "circuit_depth": circuit.depth,
                    "shots": shots,
                    "seed": seed,
                    "status": "measured",
                    "mps_tensor_elements": state.tensor_elements,
                    "mps_tensor_payload_bytes": state.tensor_payload_bytes,
                    "max_bond_dimension": diagnostics.max_bond_dimension,
                    "truncation_count": diagnostics.truncation_count,
                    "discarded_weights": list(diagnostics.discarded_weights),
                    "cumulative_discarded_weight": diagnostics.cumulative_discarded_weight,
                    "truncation_tolerance": diagnostics.truncation_tolerance,
                    "approximate": diagnostics.approximate,
                    "warmups": warmups,
                    "repeats": repeats,
                    **observed
                })
    return {
        "schema_version": SCHEMA_VERSION,
        "environment": {
            "python": sys.version.split()[0],
            "implementation": platform.python_implementation(),
            "platform": platform.platform(),
            "processor": platform.processor() or None,
        },
        "configuration": {
            "circuit_family": family,
            "qubits": list(qubits_values),
            "warmups": warmups,
            "repeats": repeats,
            "shots": shots,
            "seed": seed,
            "include_mps": include_mps,
            "mps_max_bond_dimension": mps_max_bond_dimension,
            "mps_truncation_tolerance": mps_truncation_tolerance,
        },
        "measurement_notes": {
            "runtime": "perf_counter wall time; report min and median across measured repetitions",
            "observed_memory": "tracemalloc peak Python allocations; excludes native allocations and is not process RSS",
            "theoretical_memory": "dense complex128 state payload estimate from backend contract; excludes containers and workspaces",
            "mps_memory": "mps_tensor_payload_bytes is the stored complex tensor payload only; tracemalloc does not include NumPy native buffers or full process RSS",
            "mps_approximation": "MPS is exact when truncation_count is zero; positive truncation_tolerance permits approximation and reports per-split discarded weights",
            "comparability": "compare runs only when environment, circuit, shots, seed and configuration match",
        },
        "results": rows,
    }


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--qubits", default="1,2,3,4",
                        help="comma-separated positive qubit counts (default: 1,2,3,4)")
    parser.add_argument("--warmups", type=int, default=1)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--shots", type=int, default=128)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--family", choices=("layered", "bell_chain"), default="layered")
    parser.add_argument("--include-mps", action="store_true",
                        help="also benchmark MPS; requires pip install purple-idiot[mps]")
    parser.add_argument("--mps-max-bond-dimension", type=int,
                        help="optional MPS bond cap; fails closed if exact mode cannot meet it")
    parser.add_argument("--mps-truncation-tolerance", type=float, default=0.0,
                        help="explicit per-split relative discarded squared-weight tolerance (0=exact)")
    parser.add_argument("--output", help="optional JSON output path; stdout when omitted")
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    try:
        qubits = [int(item.strip()) for item in args.qubits.split(",") if item.strip()]
        if not qubits:
            raise ValueError("--qubits must contain at least one count")
        report = run_benchmarks(
            qubits, args.warmups, args.repeats, args.shots, args.seed, args.family,
            include_mps=args.include_mps,
            mps_max_bond_dimension=args.mps_max_bond_dimension,
            mps_truncation_tolerance=args.mps_truncation_tolerance,
        )
    except ValueError as exc:
        raise SystemExit(str(exc))
    rendered = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.output:
        with open(args.output, "w", encoding="utf-8") as handle:
            handle.write(rendered)
    else:
        sys.stdout.write(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
