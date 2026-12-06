# Quenting Q1.7 — Reproducible performance and memory baseline

The benchmark harness is `scripts/quenting_benchmark.py`. It uses only the Python
standard library and the public Quenting backend registry.

## Run

From the repository root (or an environment with the package installed):

```bash
python scripts/quenting_benchmark.py
python scripts/quenting_benchmark.py --qubits 1,2,3 --warmups 2 --repeats 5 --shots 256
python scripts/quenting_benchmark.py --family bell_chain --qubits 2,3,4 --output quenting-benchmark.json
```

The default suite runs deterministic layered circuits on 1–4 qubits, one warm-up,
three measured repetitions and 128 shots. The alternative `bell_chain` family
creates a GHZ-style entangling chain. The report includes Python/runtime/platform
metadata, seed, circuit gate count/depth, backend, theoretical dense payload,
minimum/median wall time and peak Python allocation.

## Measurement interpretation

- Timing uses `time.perf_counter()`; warm-ups are excluded from measured samples.
  Minimum and median are reported; there are deliberately no wall-clock CI gates.
- Observed memory is `tracemalloc` peak Python allocation during a measured run.
  It does not capture all native allocations and is not process RSS.
- Theoretical payload is the backend's dense complex128 estimate. It excludes
  Python object/container overhead and temporary workspaces.
- Backend/qubit combinations above a declared backend limit are emitted as
  `skipped_qubit_limit`, not silently run or treated as failures.
- Compare results only when circuit family, qubits, shots, seed, warm-ups,
  repetitions and environment are equivalent. Shared CI timing is not a
  stable performance ranking.
- These results characterize this software/runtime environment only. They are
  not hardware measurements, physical-device validation or throughput claims.

## Acceptance checks

The unit tests smoke-test the CLI, JSON schema version, required metadata,
measurement fields, deterministic configuration reporting, invalid arguments
and explicit backend-limit skips. Full numerical timing comparisons remain an
opt-in developer activity; CI checks correctness and report shape, not speed.
