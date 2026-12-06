# Quenting Validation Benchmark Suite — Q3.9

Status: implementation submitted for review; acceptance depends on pull-request CI.

## Purpose

Q3.9 adds a repeatable, provider-neutral runner around the Q3.7 reference
comparison and Q3.8 manifest contracts. Applications supply the exact plugin
instance, device, reference manifest, mappings and repetition count. Quenting
does not discover, download or select plugins or datasets for the caller.

## Example

```python
from idiot import quenting

case = quenting.ReferenceValidationBenchmarkCase(
    case_id="transmon-model-vs-reference-v1",
    plugin=selected_plugin,
    device=device,
    manifest=reference_manifest,
    mappings=(
        quenting.ReferenceOutputMapping(
            "f01_reference", "frequency_01", "GHz",
            absolute_tolerance=0.02,
        ),
    ),
    repetitions=5,
)

suite = quenting.ReferenceValidationBenchmarkSuite((case,))
report = suite.run()
print(report.as_dict())
```

Each case validates declared input compatibility and the plugin's validation
report before evaluation. It then calls the selected plugin the requested
number of times and compares each result against the manifest's dataset using
the existing exact-unit, one-to-one mapping rules. A suite executes cases in
the order supplied and requires unique case IDs.

## Report contents

The JSON-compatible report includes case, dataset, manifest digest, evidence
classification, model/version, device/platform, repetition count, per-run
elapsed seconds and the complete Q3.7 comparison reports. Contract validity is
aggregated separately from tolerance outcome. If any comparison has no
explicit tolerance, the aggregate tolerance outcome is `null`, not pass.
A failed tolerance remains failed in the aggregate.

## Interpretation and boundaries

Elapsed time is observational and environment-dependent; no speed threshold,
ranking or performance guarantee is applied. Repetition is useful for
repeatability checks, not statistical confidence or uncertainty estimation.
The runner does not aggregate model outputs, combine uncertainties, infer
confidence, convert units, fit parameters or establish physical accuracy.

Evidence classification and manifest digest are retained in every case
report. Synthetic fixtures remain synthetic; they must not be presented as
published reference or hardware evidence. The digest detects content changes
but does not authenticate the source or grant data-use rights.

Only explicitly supplied plugin instances are executed. Plugin code runs
in-process under the host application's trust policy. No automatic platform
selection, plugin discovery, fallback, remote data access or hardware control
is introduced.
