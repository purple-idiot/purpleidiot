# Q4.4 — Regression Comparison

## Purpose

Q4.4 compares a named, immutable verification baseline with a candidate result set from a distinct immutable revision of the same design object. It reports structural changes in findings and measurements without deciding engineering acceptance.

## Contracts

- `VerificationBaseline` names one `VerificationResultSet` and exposes a canonical digest over the name, baseline identity and result-set digest.
- `compare_verification_results` requires the same exact verification-check digest and the same project, domain, object kind and object ID.
- Baseline and candidate must identify distinct immutable revisions.
- Findings are matched by stable finding ID and classified as added, resolved, unchanged or changed. Comparison ignores the execution binding when determining whether the finding content itself changed; each side's result set still retains its own execution provenance.
- Measurements are matched by stable measurement ID. A matching quantity and exact unit permits a numeric delta (candidate minus baseline). Different quantities or units are marked incomparable; no unit conversion is attempted.
- Comparison output includes baseline/candidate revision identities, baseline and candidate result-set digests, finding/measurement statuses and a deterministic digest.

## Trust and domain boundaries

UEIF validates comparison compatibility and reports structural differences only. It does not infer that a changed severity is acceptable, decide whether a finding is a regression, normalize provider-specific IDs, convert units, or choose engineering thresholds. TACTO and Quenting retain domain interpretation and acceptance.

A comparison is only as trustworthy as its host-supplied result records and provenance. A result-set comparison is not a live-tool rerun, safety certification, release approval or physical sign-off.

## Acceptance evidence

Focused tests cover named baseline identity, exact check compatibility, distinct revision enforcement, finding additions/resolutions/changes, measurement deltas, unit mismatch handling and deterministic digests. Repository CI validates Python 3.9–3.13 and optional extras.

## Non-goals

- Automatic selection or mutation of a release baseline.
- Inferred equivalence between different checks, providers or tool versions.
- Unit conversion, tolerance interpretation or pass/fail thresholds.
- Provider execution, log parsing or physical sign-off.
