#!/usr/bin/env python3
"""Reproducible, dependency-free Quenting simulator benchmark harness.

Timings are observations for the current Python/runtime/hardware environment,
not CI performance gates or promises of simulator throughput.
"""
import argparse
import json
import platform
import statistics
import sys
import time
import tracemalloc

from idiot.quenting import Circuit, create_default_backend_registry


SCHEMA_VERSION = 1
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
                   seed=DEFAULT_SEED, family="layered"):
    if warmups < 0 or repeats < 1 or shots < 1:
        raise ValueError("warmups must be >= 0; repeats and shots must be >= 1")
    registry = create_default_backend_registry()
    rows = []
    for qubits in qubits_values:
        if isinstance(qubits, bool) or not isinstance(qubits, int) or qubits < 1:
            raise ValueError("qubit counts must be positive integers")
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
        },
        "measurement_notes": {
            "runtime": "perf_counter wall time; report min and median across measured repetitions",
            "observed_memory": "tracemalloc peak Python allocations; excludes native allocations and is not process RSS",
            "theoretical_memory": "dense complex128 state payload estimate from backend contract; excludes containers and workspaces",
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
    parser.add_argument("--output", help="optional JSON output path; stdout when omitted")
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    try:
        qubits = [int(item.strip()) for item in args.qubits.split(",") if item.strip()]
        if not qubits:
            raise ValueError("--qubits must contain at least one count")
        report = run_benchmarks(
            qubits, args.warmups, args.repeats, args.shots, args.seed, args.family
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
