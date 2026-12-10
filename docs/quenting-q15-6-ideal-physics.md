# Q15.6 — Ideal transmon physics analysis

Status: **Implementation on `quenting/q15-quantum-lifecycle-closure`; CI acceptance pending**

## Purpose

Connect the existing Q13 ideal charge-basis transmon solver to the approved reference ChipSpecification and persist a per-qubit spectrum report.

## Parameter derivation

The Q13 reference profile supplies synthetic target frequency and anharmonicity values. For each transmon, Quenting derives initial (E_C) and (E_J) using the leading-order transmon approximation:

- (E_C/h = -\alpha)
- (E_J/E_C = (f_{01}+E_C/h)^2 / (8(E_C/h)^2))

The exact charge-basis solver then computes the spectrum. It does not force the exact solver result to match the target; it reports the residuals.

For the current illustrative profile, the solver is numerically converged but does not exactly match the synthetic targets. This is intentional evidence for the next optimization stage, not a pass/fail fabrication decision.

## Model boundary

The analysis runs each transmon independently. It does not model:
- qubit-qubit coupling or the bus coupler;
- readout resonators or feedline;
- loss, decoherence or drive dynamics;
- fabrication variation or junction process;
- electromagnetic or thermal fields;
- foundry design rules.

The charge offset is explicitly recorded as a model setting. Numerical convergence is not physical validation.

## Python API

```python
from idiot import quenting

# specification is a generated ChipSpecification
report = quenting.analyze_reference_transmon_spectrum(
    specification,
    charge_offset=0.0,
    charge_cutoff=16,
    levels=4,
)
```

## Studio and persistence

The Design Intake workspace can run the ideal transmon spectrum model from a saved chip specification. Results are persisted as immutable `physics_analysis` project artifacts, parent-linked to the exact specification. Repeated analysis with identical settings is idempotent.

API:
- `POST /api/quenting/projects/{project_id}/chip-specifications/{artifact_id}/ideal-transmon-analysis`
- `GET /api/quenting/projects/{project_id}/physics-analyses`

The UI shows predicted transition frequency and anharmonicity per qubit, plus the target residuals and explicit scope limitations.

## Next engineering gate

Q15.7 must refine EJ/EC or other design variables against user-approved targets and acceptance tolerances. Coupled-system simulation and EM extraction require additional models/solvers and must remain separate from this ideal single-transmon result.


Q15.6 also includes the finite-difference EJ/EC target-fit optimizer documented in [Q15.6 Ideal Parameter Optimization](quenting-q15-6-ideal-parameter-optimization.md). It refines the ideal single-transmon parameters against the same synthetic frequency and anharmonicity targets; it does not expand the model into coupled-chip or EM simulation.
