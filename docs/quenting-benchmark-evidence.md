# Quenting Benchmark Evidence Bundle

Q3.12 adds a portable archive for Q3.9 benchmark suite reports and Q3.11
suite-regression outputs (including their embedded Q3.10 per-case comparisons).

## Public API

- `BENCHMARK_EVIDENCE_SCHEMA_VERSION`: evidence-bundle schema version.
- `BenchmarkEvidenceBundle.create(bundle_id, baseline_suite, candidate_suite,
  regression_report)`: snapshots two typed Q3.9 suite reports and one typed
  Q3.11 suite-regression report.
- `to_dict()` and `to_json()`: deterministic JSON-compatible export.
- `from_dict()` and `from_json()`: strict restore with schema, structure and
  SHA-256 digest verification.
- `verify()`: recomputes the digest over the stored payload.
- Read-only snapshot properties expose the baseline suite, candidate suite
  and regression report as fresh JSON-compatible copies.

The archive preserves case order, per-run validation reports and timings,
dataset and manifest provenance, evidence classification, explicit baseline
and candidate case IDs, every declared pairing, per-pair thresholds, and the
Q3.10 comparison outputs. It does not rerun benchmark cases or load plugins.

## Integrity and compatibility

Canonical JSON uses sorted keys, compact separators, UTF-8 text and rejects
NaN/infinity. SHA-256 covers the complete payload excluding the digest field.
Restore rejects unsupported bundle versions, malformed required structures,
unexpected top-level fields, duplicate JSON object keys, non-finite values and
digest mismatches. Suite case order must agree with the regression report.

The bundle stores JSON snapshots rather than reconstructing plugin objects,
device instances, datasets or executable code. This makes archival and restore
independent of plugin installation and prevents restore from importing or
executing third-party plugins.

## Example

```python
from idiot.quenting import BenchmarkEvidenceBundle

bundle = BenchmarkEvidenceBundle.create(
    bundle_id="release-candidate-1",
    baseline_suite=baseline_suite_report,
    candidate_suite=candidate_suite_report,
    regression_report=suite_regression_report,
)
archive_text = bundle.to_json()

restored = BenchmarkEvidenceBundle.from_json(archive_text)
assert restored.verify()
print(restored.content_digest)
```

## Trust boundary

The digest detects accidental or deliberate content changes relative to the
recorded digest. It does not prove who created the bundle, authenticate source
reports, establish chain of custody, prove reference-data accuracy, establish
physical-device validity, or grant dataset usage rights. No signature,
certificate, network fetch, plugin discovery or plugin loading is performed.
Keep the original sources and provenance records when independent review is
required.

Use synthetic reports for tests unless authoritative, appropriately licensed
reference evidence is available.
