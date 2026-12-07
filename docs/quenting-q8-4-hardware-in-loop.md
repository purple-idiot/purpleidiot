# Quenting Q8.4 — Hardware-in-the-Loop Testing

Status: implementation in progress. This milestone adds an execution-classified test harness; it does not certify a vendor adapter or physical device.

## Scope

Q8.4 builds a reusable contract-test runner on the Q8.1 instrument lifecycle and Q8.3 provider/device selection boundary. It runs a caller-supplied suite against one explicitly selected, already-connected instrument runner. It does not discover providers, list/select devices, connect, configure, schedule, retry or fall back.

## Public API

Exported from `idiot.quenting`:

- `HARDWARE_IN_LOOP_SCHEMA_VERSION`
- `LIVE_HARDWARE_ACKNOWLEDGEMENT`
- `HILMeasurementExpectation` — exact measurement name/unit and optional inclusive numeric bounds.
- `HardwareInLoopTestCase` — unique case ID, Q8.1 request and required measurement expectations.
- `HardwareInLoopCaseResult` — passed/failed outcome, typed result and sanitized diagnostic.
- `HardwareInLoopReport` — selected provider/device, execution mode, case outcomes and counts.
- `HardwareInLoopTestSuite` — sequential execution and strict identity, evidence-classification and measurement validation.

## Execution modes and safety boundary

- `simulator` expects result provenance `execution=software_simulation`.
- `provider_sandbox` requires `allow_sandbox=True` and expects `execution=provider_sandbox`.
- `live_hardware` requires `allow_live_hardware=True` plus the exact `LIVE_HARDWARE_ACKNOWLEDGEMENT` value and expects `execution=live_hardware`.
- Every case still uses Q8.1 requests with explicit operator, authorization ID, safety-check declarations and timeout.
- The suite requires a connected runner whose declared provider/device and identified instrument exactly match the caller's selection. It never connects or retries.
- Required measurements must exist, use exact units and satisfy caller-supplied inclusive bounds. Extra measurements are retained.
- A case failure does not stop later cases; task cancellation propagates.
- Provider exception messages are omitted from persisted/report diagnostics to reduce accidental secret leakage.

The execution classification is provider-reported provenance, not independently authenticated proof. The opt-in flags and acknowledgement are host-side guardrails, not operator authentication, external authorization, physical interlocks or laboratory safety procedures. A passing simulator report is software evidence only. Sandbox results are not physical-device qualification. Live hardware evidence must be reviewed separately and tied to provider/device, firmware, calibration, test conditions and external records by the host application.

## Acceptance tests

`tests/test_quenting_q8_4_hardware_in_loop.py` covers simulator pass, opt-in sandbox and live modes, exact execution classification, connected-runner and provider/device identity checks, measurement name/unit/bounds validation, continuation after case failure, cancellation propagation, exception redaction and invalid/duplicate cases.

Acceptance requires all focused tests, the complete Python 3.9–3.13 CI matrix, all five MPS optional-extra jobs, wheel/sdist audits, latest-head PR CI, merge, post-merge main CI and hosted tracker deployment.

## Explicit limitations

No vendor SDK, sandbox credentials, physical instrument, calibration database, safety interlock, hardware scheduling, measurement authenticity or independent device qualification is bundled. The suite validates the selected adapter's reported contract and provenance. It cannot prove that a provider's "sandbox" or "live" label is truthful.
