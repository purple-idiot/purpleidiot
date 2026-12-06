# Quenting Benchmark Regression Comparison

Q3.10 adds an explicit comparison layer for archived Q3.9
`ReferenceValidationBenchmarkReport` objects.

## Public API

- `BenchmarkRegressionThreshold`: caller-supplied maximum absolute change for
  one reference/output/qubit/unit metric.
- `BenchmarkRegressionValue`: one paired baseline/candidate observation for a
  single repetition and metric.
- `BenchmarkRegressionReport`: compatibility issues, declared thresholds,
  per-repetition comparisons and tri-state threshold outcome.
- `compare_validation_benchmarks(baseline, candidate, thresholds)`: compares
  exactly the two report objects supplied by the caller.

## Compatibility rules

The reports must match exactly on case ID, dataset ID/version/source, manifest
SHA-256 digest, evidence classification, model ID/version, device ID, platform
and repetition count. Their mappings (including original Q3.7 absolute
tolerances), mapped metric keys, and reference/model uncertainty semantics and
coverage factors must also agree. Invalid validation runs make the reports
incompatible. Incompatibility produces issues and no metric comparisons.

A changed manifest digest is not treated as equivalent even if its dataset
identifier is unchanged. The caller must establish and archive a new comparable
baseline rather than silently overriding provenance differences.

## Threshold semantics

Thresholds are keyed by exact reference name, output name, qubit scope and unit.
They express a maximum absolute candidate-minus-baseline model-value change in
that same unit. There is no default threshold, unit conversion, relative
normalization or assumption that higher/lower is better. Missing thresholds
remain `None`; duplicate or unmapped threshold entries are rejected.

Repetitions are paired by their stored order and compared individually. The
utility does not average, reorder, pool, propagate uncertainties, infer
statistical significance or derive confidence intervals. Timing observations
are intentionally not compared. A passing threshold only means the supplied
software-output deltas met the supplied limits; it is not physical validation.

## Example

```python
from idiot.quenting import (
    BenchmarkRegressionThreshold,
    compare_validation_benchmarks,
)

threshold = BenchmarkRegressionThreshold(
    reference_name="frequency_ref",
    output_name="frequency",
    unit="GHz",
    qubit=None,
    maximum_absolute_change=0.02,
)
report = compare_validation_benchmarks(
    archived_baseline_report,
    candidate_report,
    thresholds=(threshold,),
)
print(report.as_dict())
```

Use synthetic reports for tests and examples unless an authoritative,
appropriately licensed reference dataset is available. Preserve the original
Q3.8 manifest with every archived Q3.9 report.
