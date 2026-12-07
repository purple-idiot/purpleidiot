# Quenting Q10.5 — Reliability, Qualification and Integration Contracts

## Purpose

Q10.5 is the final Q10 checkpoint. It adds provider-neutral evidence structures for reliability exposures, qualification plans and evidence, plus isolated MES/foundry adapter contracts. It does not run tests or contact external systems.

## Reliability evidence

- `ReliabilityTestPlan` binds product/revision, test method, exact exposure unit, sample roster, explicit stress conditions, acceptance criteria, source and evidence classification.
- Plan revisions are append-only and sequential.
- `ReliabilityExposure` records cumulative exposure for one declared sample. A failed sample requires a failure mode; a non-failure exposure is a right-censored observation at the recorded exposure.
- `ReliabilityQualificationLedger.reliability_summary` reports exposure, failures, censored samples, observed failure rate, descriptive MTBF and failure-mode counts.
- No lifetime distribution, acceleration factor, activation energy, confidence bound, field-life projection or accelerated-life extrapolation is inferred. Different exposure units are never combined.

## Qualification evidence

- `QualificationPlan` binds a product revision to explicit standard references and controlled requirements.
- Each `QualificationRequirement` names the evidence kinds required and may require independent review.
- `QualificationEvidence` records status, exact product/revision identity, source, timestamp, evidence classification and optional artifact digest.
- The gate requires passing evidence for every required kind, exact product/revision identity and any declared independent review. Missing, failed, mismatched or unreviewed evidence fails closed.
- The gate evaluates evidence completeness only. It does not authenticate sources, interpret standards, certify a product, grant foundry sign-off or authorize production.

## External integration boundary

- `AdapterCapabilities` declares a provider's system type, version, supported operations and schema versions.
- `AdapterRequest` carries explicit adapter/operation/schema identity, an idempotency key, authorization reference and payload digest.
- `AdapterResult` records the external reference, response digest, status, source and evidence classification.
- `validate_adapter_exchange` checks declared capability and request/result identity. It is a pure local validator: it performs no discovery, network access, credential resolution, dispatch, retry or external side effect.
- A future concrete adapter must be separately installed and explicitly selected by the host application; external authorization and idempotency enforcement remain the provider/host's responsibility.

## Integrity and limitations

The ledger uses append-only identifiers, timezone-aware timestamps, finite JSON-compatible metadata, canonical JSON and SHA-256 integrity verification on export/restore. A digest detects content changes; it does not authenticate a source or prove that an artifact exists or is correct.

Q10.5 does not include test execution, hardware control, a Weibull/lognormal lifetime fitter, acceleration-model fitting, statistical qualification confidence bounds, MES/QMS/foundry connectivity, automatic disposition, production release, certification or independent qualification.

## Acceptance

Focused Q10.5 tests cover plan/sample binding, censored exposures, failure-mode validation, qualification evidence completeness, revision matching, independent-review requirements, fail-closed status, append-only identifiers, export/restore integrity and adapter contract validation. The full Python 3.9–3.13 matrix, five MPS optional-extra jobs, wheel/sdist audit, latest-head PR CI, post-merge main CI and tracker deployment are required for verification.
