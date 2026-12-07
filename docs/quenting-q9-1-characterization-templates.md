# Quenting Q9.1 — Characterization experiment templates

Status: verified and merged as PR #258; post-merge CI #47861886611 passed all ten jobs. Q9.1 adds reusable, provider-neutral experiment definitions that compile into the existing `lab.ExperimentPlan` and `lab.ExperimentSpec` contracts. It does not introduce a second execution engine.

## Standard templates

- `coherence.t1`: excited-state population versus caller-selected delay points.
- `coherence.t2_ramsey`: Ramsey response versus delay points with explicit caller-supplied detuning.
- `gate.fidelity`: sequence success probability versus positive integer sequence lengths.
- `readout.assignment`: correct assignment probability for both computational-basis preparation states.
- `drift.parameter`: caller-selected calibration parameter versus elapsed time, with a caller-supplied measurement unit.

All sweep points, device identifiers, shot counts, instrument identifiers and operator labels are supplied by the caller. No device, provider, shots policy, physical instrument or calibration parameter is selected implicitly.

## API

- `CharacterizationTemplate`: immutable declarative template with category, measurement, units, required context and sweep validation kind.
- `CharacterizationTemplateCatalog`: stable template registry with optional custom templates.
- `standard_characterization_templates()`: returns the five baseline templates.
- `build_plan(...)`: validates caller context and sweep points, then returns the existing `ExperimentPlan` containing `ExperimentSpec` records.

The plan builder does not execute experiments, connect instruments, schedule jobs or infer results. Callers may pass the resulting plan to the existing Q8 scheduler/runner after their own provider, instrument and authorization choices.

## Validation

- Required context keys must be present; context must be finite JSON-compatible data.
- Reserved template metadata cannot be overridden by caller context.
- Numeric sweeps must be finite, unique and strictly increasing.
- T1/T2 delays must be positive; drift elapsed times non-negative; gate sequence lengths positive integers.
- Readout assignment must include both basis states 0 and 1.
- Sweep size is bounded at 10,000 points.
- Dynamic drift units are explicit caller inputs; no unit conversion is performed.

## Trust and measurement boundary

Templates describe measurement intent, not evidence that a measurement occurred. The execution classification and provenance come from the existing instrument adapter and host workflow. Software simulations, provider sandbox data and physical measurements must remain separately labelled by the execution layer. Q9.1 does not implement fit algorithms, uncertainty estimation, calibration lifecycle, benchmark comparison or digital-twin correlation; those belong to Q9.2–Q9.5.
