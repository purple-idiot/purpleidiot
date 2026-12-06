# Quenting Reference Validation Harness — Q3.7

Status: implementation submitted for review; acceptance depends on pull-request CI.

## Purpose

Q3.7 compares a selected platform-model plugin's output values with a versioned
`ReferenceDataset`. It is platform-neutral and requires the application to
supply the model, device, dataset and explicit mappings.

## Example

```python
from idiot import quenting

mapping = (
    quenting.ReferenceOutputMapping(
        reference_name="f01_reference",
        output_name="frequency_01",
        unit="GHz",
        absolute_tolerance=0.02,
    ),
)

report = quenting.validate_platform_model_against_reference(
    capabilities=plugin.capabilities,
    device=device,
    result=plugin.evaluate(device),
    dataset=reference_dataset,
    mappings=mapping,
)

print(report.valid, report.tolerance_passed)
print(report.as_dict())
```

Every dataset parameter and every model output must be mapped exactly once.
Mappings include the qubit scope and exact unit string. No unit conversion or
parameter-name inference occurs. Duplicate, missing, undeclared, scope or unit
mismatches are recorded as issues.

## Comparison semantics

For each mapped pair the report records model minus reference, absolute
difference, values, units and both declared uncertainty values. An optional
absolute tolerance is supplied explicitly in the mapping and is evaluated in
the same unit. If no tolerance is supplied, `within_tolerance` is `None`;
if any comparison lacks a tolerance, report-level `tolerance_passed` is
`None`.

Reference and model uncertainty semantics and coverage factors are retained
separately. The harness does not combine uncertainties, convert between
standard and expanded uncertainty, infer confidence intervals, or derive
tolerances from uncertainty. It does not infer a pass from overlapping
uncertainty ranges.

## Evidence and limitations

The report preserves dataset ID, version, source, model ID/version, device ID
and platform. Synthetic fixtures are labeled as synthetic; a passing synthetic
test is not experimental validation. A successful numeric comparison only
means the explicitly mapped values met the explicitly supplied tolerance and
the declared contracts were consistent. It does not prove model accuracy,
causality, predictive performance or physical-device validity.

No platform is selected by default. No solver, hardware integration, reference
data download, fitting, unit conversion or uncertainty propagation is added.
