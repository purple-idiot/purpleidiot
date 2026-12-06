# Quenting Benchmark Suite Regression

Q3.11 adds suite-level orchestration over the Q3.9 ordered benchmark suite
reports and the Q3.10 per-case regression comparator.

## Public API

- `BenchmarkSuiteRegressionPairing`: one caller-declared baseline case ID,
  candidate case ID and that pair's `BenchmarkRegressionThreshold` values.
- `BenchmarkSuiteRegressionPairResult`: the declared pairing and its Q3.10
  `BenchmarkRegressionReport`.
- `BenchmarkSuiteRegressionReport`: ordered pair results, original suite case
  ID order, unresolved pairing issues and tri-state suite outcome.
- `compare_validation_benchmark_suites(baseline, candidate, pairings)`:
  orchestrates only the supplied pairings.

## Pairing rules

Pairings are explicit and processed in the order supplied. Every baseline and
candidate case must be referenced exactly once. Unknown IDs, reused cases,
unpaired cases, duplicate case IDs in an input report and an empty pairing list
are reported. The function never matches by case name, suite position, model,
dataset or any inferred similarity.

Each valid pair delegates to `compare_validation_benchmarks`. Therefore the
Q3.10 exact case identity, dataset/version/source, manifest digest, evidence
classification, model/device/platform, mapping/tolerance and uncertainty
compatibility rules still apply. The baseline and candidate case IDs must
therefore retain the same stable identity across archived suites.

A suite with any unresolved pairing or incompatible pair is not compatible
and cannot pass. If every pair is compatible but at least one metric threshold
is absent, the suite threshold outcome remains unknown. Otherwise the suite
passes only when every explicitly thresholded per-repetition comparison passes.

## No inferred aggregate

The orchestration does not average values, pool repetitions, rank cases,
calculate suite-wide means, infer statistical significance or propagate
uncertainty. Pair order and each Q3.10 comparison are preserved in the
machine-readable report. A threshold pass describes only the supplied
software-output deltas; it is not evidence of physical validation.

## Example

```python
from idiot.quenting import (
    BenchmarkRegressionThreshold,
    BenchmarkSuiteRegressionPairing,
    compare_validation_benchmark_suites,
)

pairings = (
    BenchmarkSuiteRegressionPairing(
        baseline_case_id="case-a",
        candidate_case_id="case-a",
        thresholds=(
            BenchmarkRegressionThreshold(
                reference_name="frequency_ref",
                output_name="frequency",
                unit="GHz",
                qubit=None,
                maximum_absolute_change=0.02,
            ),
        ),
    ),
)
report = compare_validation_benchmark_suites(
    archived_baseline_suite,
    candidate_suite,
    pairings,
)
print(report.as_dict())
```

Use synthetic suite reports for tests unless an authoritative, appropriately
licensed reference dataset is available. Keep the original Q3.8 manifest and
Q3.9 per-case reports with each archived suite.
