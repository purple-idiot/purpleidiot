# Quenting Q9.4 — Benchmarking and Reproducibility

## Purpose

Q9.4 adds explicit protocol definitions, fair-comparison checks, raw-data provenance references and content-addressed reproducibility manifests. It complements the existing Q3 benchmark suite/regression/evidence APIs and the simulator performance CLI; it does not replace them.

## Public API

- `BenchmarkProtocol`: immutable snapshot of experiment template/version, parameters, repetitions, shots, random seed, measurement units, analysis method/parameters and evidence classification
- `RawDataReference.from_bytes(...)`: records byte length and SHA-256 for caller-held raw data, together with media type, source ID, acquisition timestamp and evidence classification; `verify(data)` checks the supplied bytes
- `EnvironmentFingerprint`: explicit Python implementation/version, OS, architecture, package versions, backend and adapter versions; no automatic environment probing
- `ReproducibilityManifest.create(...)`: binds protocol, raw-data references, environment, code revision, calibration revision IDs and creator/timestamp into a deterministic SHA-256 digest
- `to_json()`, `from_json()`, `as_dict()` and `verify()`: portable serialization, strict restore and integrity checking
- `compare_benchmark_manifests(baseline, candidate)`: reports protocol, environment/toolchain, calibration and evidence-classification mismatches

## Fair comparison contract

A comparison is compatible only when the complete protocol is identical (including repetitions, shots, seed, units and analysis settings), the runtime/toolchain fingerprint matches, calibration revision references match and raw-data evidence classifications match. The code revision and raw artifact IDs may differ: they are typically what is being evaluated. No timing normalization, statistical inference, case matching or performance scoring is performed here; existing Q3 regression APIs remain responsible for metric comparisons.

## Raw-data and provenance contract

The manifest stores references and SHA-256 digests, not raw measurement bytes. Callers retain raw data in their own storage and pass bytes to `RawDataReference.verify` when checking integrity. A digest detects changes relative to the recorded value; it does not authenticate the source, establish chain of custody, grant data-use rights or prove measurement accuracy. Source IDs are caller-provided labels, not network locations.

## Boundaries

All environment facts, package versions, backend/adapter identities, code revisions and calibration revision IDs are caller supplied. The module does not inspect the host, select hardware, execute a benchmark, retrieve data, resolve identities or assert physical qualification. Synthetic, sandbox and measured evidence classifications are compared exactly and never silently combined.

## Validation

`tests/test_quenting_q9_4_benchmark_reproducibility.py` covers protocol validation and snapshot isolation, raw-byte digest checks, manifest round trips/tamper detection, duplicate/non-finite JSON rejection, fair-comparison rules and evidence-classification separation.
