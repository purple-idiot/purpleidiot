# Quenting — Reproducible simulator performance and memory baseline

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
three measured repetitions and 128 shots. The default registry contains dense statevector, density-matrix, sparse statevector and stabilizer backends; MPS is opt-in through `--include-mps`. The default registry contains dense statevector, density-matrix, sparse statevector and stabilizer backends; MPS is opt-in through `--include-mps`. The JSON schema is version 2. The alternative `bell_chain` family
creates a GHZ-style entangling chain. The report includes Python/runtime/platform
metadata, seed, circuit gate count/depth, backend, theoretical dense payload,
minimum/median wall time and peak Python allocation.

## Measurement interpretation

- Timing uses `time.perf_counter()`; warm-ups are excluded from measured samples.
  Minimum and median are reported; there are deliberately no wall-clock CI gates.
- Observed memory is `tracemalloc` peak Python allocation during a measured run.
  It does not capture all native allocations and is not process RSS.
- `resource_estimate_kind` identifies whether a row has a dense complex128 payload estimate or an unknown state-dependent estimate. Sparse, MPS and stabilizer memory depends on support/entanglement/tableau representation; unknown estimates are reported as zero payload with an explicit unknown kind, not as zero actual memory. A memory cap rejects unknown estimates.
- Dense theoretical payload excludes Python object/container overhead and temporary workspaces.
- Backend/qubit combinations above a declared backend limit are emitted as
  `skipped_qubit_limit`. Circuits using unsupported gates are emitted as
  `skipped_unsupported_operations`; they are not silently run or treated as failures.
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


## Optional MPS benchmark

Install the optional numerical dependency and enable MPS explicitly:

```bash
python -m pip install 'purple-idiot[mps]'
python scripts/quenting_benchmark.py --include-mps --family bell_chain --qubits 4,8 --warmups 1 --repeats 3 --shots 128
```

The MPS row reports stored tensor element count and complex tensor payload bytes, observed maximum bond dimension, truncation count, per-split discarded weights, cumulative discarded-weight indicator, configured tolerance and approximation status. `mps_tensor_payload_bytes` is the actual stored tensor payload for the final state, not a full process-memory measurement. `tracemalloc` does not account for NumPy native allocations or RSS.

With no truncation, MPS evolution is exact up to floating-point arithmetic. A positive `--mps-truncation-tolerance` explicitly enables approximation; benchmark output records this and the discarded weights. A configured bond cap that cannot satisfy the tolerance fails closed rather than silently exceeding it. MPS and dense results should only be compared on matching circuits and settings; routing can add SWAP gates and therefore runtime.