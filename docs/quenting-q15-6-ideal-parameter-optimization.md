# Q15.6 — Ideal EJ / EC parameter optimization

Status: **Implementation on `quenting/q15-quantum-lifecycle-closure`; CI acceptance pending**

## Purpose

Refine each isolated transmon's (E_J) and (E_C) values against the approved synthetic target transition frequency and anharmonicity. This closes the mismatch reported by Q15.6's leading-order parameter estimate within the ideal charge-basis model.

## Method

- Start from the leading-order (E_J/E_C) estimate from the Q15.6 spectrum analysis.
- Evaluate the exact charge-basis spectrum.
- Build a finite-difference 2×2 Jacobian for (f_{01}) and anharmonicity versus (E_J) and (E_C).
- Apply a Newton update with positive-parameter constraints and backtracking.
- Stop when both frequency and anharmonicity residuals are within the requested tolerance, or report non-convergence.

Default tolerance is (10^{-6}) GHz for each residual. The report records the numerical settings, initial and optimized parameters, iteration count, exact predicted spectrum and final residuals.

## Python API

```python
from idiot import quenting

fit = quenting.optimize_reference_transmon_parameters(
    specification,
    charge_offset=0.0,
    charge_cutoff=16,
    levels=4,
    tolerance_GHz=1e-6,
    max_iterations=12,
)
```

## Studio and persistence

The Design Intake workspace exposes **Optimize EJ / EC to match targets** on a saved synthetic reference specification. The result is stored as an immutable `physics_optimization` artifact parent-linked to the exact specification. Identical runs are idempotent.

API:
- `POST /api/quenting/projects/{project_id}/chip-specifications/{artifact_id}/ideal-transmon-optimization`
- `GET /api/quenting/projects/{project_id}/physics-optimizations`

## Scope boundary

This optimizes only the ideal isolated-transmon circuit parameters against the synthetic target (f_{01}) and anharmonicity. It does not optimize the bus coupler, qubit-qubit interaction, resonators, feedline, physical geometry, PDK, fabrication variation, EM or thermal behavior. A converged fit is not a fabricated-device prediction or foundry sign-off.
