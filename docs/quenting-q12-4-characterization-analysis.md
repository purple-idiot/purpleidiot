# Quenting Q12.4 — Characterization and analysis workflow

Status: verified. PR #286 is merged; latest-head CI #47972306786 and post-merge main CI #47972604281 passed all ten jobs across Python 3.9–3.13 and MPS optional extras. Q12.4 connects the existing Q9.1 templates, Q9.2 statistical analyzer and Q9.3 calibration lifecycle to the exact Q12.1/Q12.2 reference artifacts. It does not introduce a second experiment runner or execute instruments.

## Public API

- CharacterizationObservation: one caller-supplied sweep/value point and optional one-standard-deviation uncertainty.
- ReferenceCharacterizationDataset: immutable dataset declaration binding the design/revision, baseline digest, Q12.2 workflow digest, Q9.1 template, measurement and sweep units, calibration parameter and unit, acquisition conditions, provenance, evidence classification and observations.
- run_reference_characterization_workflow(baseline, reference_workflow, calibration_lifecycle, dataset, analysis_method="weighted_linear", confidence_level=0.95): validates all bindings and calls the existing Q9.2 analyzer.
- ReferenceCharacterizationWorkflowResult: returns dataset/calibration digests, selected analysis, ordered stages, evidence classification and a deterministic workflow digest.

## Required evidence and provenance

Every dataset declares a timezone-aware acquisition timestamp, non-empty acquisition conditions and provenance with source and source_reference. Evidence classes remain distinct:

- synthetic: requires an explicit generator in acquisition conditions.
- measured: requires explicit instrument_id, operator and positive integer shots.
- published: requires an explicit publication reference.
- software_simulation: requires an explicit simulator identifier.

The workflow preserves the dataset classification unchanged. A synthetic reference baseline or ideal Q12.2 simulation does not turn a separate measured or published dataset into synthetic evidence, nor does a synthetic fixture become a measurement.

## Calibration binding

The dataset must name an existing Q9.3 calibration revision, calibration parameter and calibration unit. The revision must contain that parameter, the selected record unit must match exactly, and the record timestamp, revision creation and latest approved decision must predate acquisition. Its content-addressed revision ID and snapshot digest are recorded in the output. This validates declared provenance; it does not execute calibration, establish reviewer identity or prove physical accuracy. A calibration revision is not inferred or selected automatically.

## Analysis and limitations

- weighted_linear is an explicitly selected descriptive weighted least-squares fit. If uncertainties are supplied, every observation must carry a positive standard deviation; otherwise the fit is explicitly unweighted.
- exponential_decay uses the existing Q9.2 zero-offset single-exponential log-linear fit and is currently limited to the coherence.t1 template. It requires positive signal values. Ramsey oscillation/envelope models and multi-exponential/offset models are not silently approximated.
- readout_assignment summarizes the two explicitly prepared basis states (0 and 1), validates both probabilities are in [0, 1], and reports their mean and asymmetry. It does not infer a full confusion matrix or readout calibration.
- Sweep and measurement units must match the selected Q9.1 template. No unit conversion or uncertainty inference occurs.
- The analysis consumes caller-supplied observations only. No instrument, provider, hardware, PDK or external measurement is contacted.
- The result's evidence classification is exactly the dataset classification. Fit quality is descriptive and does not establish device qualification.

## Acceptance coverage

The Q12.4 tests cover exact baseline/workflow binding, calibration revision integrity and approval timing, required acquisition/provenance fields, evidence-classification separation, template/unit compatibility, uncertainty completeness, supported fit models, deterministic dataset digests and tamper rejection.
