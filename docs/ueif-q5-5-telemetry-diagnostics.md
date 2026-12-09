# UEIF Q5.5 — Telemetry and Diagnostics

**Status:** Complete — PR #361 merged  
**Branch:** `ueif/q5-5-telemetry-diagnostics`  
**Baseline:** Q5.4 resource-quota contracts  
**Scope:** dependency-light telemetry contracts and deterministic adapter-health diagnostics.

## Objective

Make UEIF operations observable without coupling the core package to a logging, metrics, tracing, monitoring, or vendor SDK. Host applications own exporters, storage, transport, retention, access control and alert delivery.

## Deliverables

1. **Structured events:** immutable, schema-versioned event records with stable event names, timestamps supplied by the host, severity, component, correlation/job identifiers and JSON-compatible attributes.
2. **Redaction boundary:** deny secret-like fields and redact credential-bearing values before an event can leave the core boundary. Never serialize secret leases or resolved secret material. Avoid logging raw request payloads, environment values, arbitrary paths or provider output by default.
3. **Metrics:** typed metric descriptors and observations for counters, gauges and histograms; validate names, units, finite values and bounded labels. No high-cardinality identifiers as metric labels.
4. **Adapter health:** explicit host-reported health snapshots with adapter identity/version, capability summary, observation time, status (`healthy`, `degraded`, `unavailable`, `unknown`), reason codes and freshness. Health is descriptive, not a tool probe.
5. **In-memory/test sinks:** deterministic interfaces and test doubles; no implicit background threads, network calls, filesystem writes or exporter installation.
6. **Diagnostics report:** combine explicitly supplied health snapshots and recent event/metric summaries while preserving source timestamps and stale/unknown states.

## Acceptance tests

- Strict validation and immutable records.
- Stable canonical serialization/digests where records require identity.
- Secret and sensitive-value redaction, including nested structures and hostile provider error text.
- Reject non-finite metric values, unbounded label sets and high-cardinality label keys.
- Preserve host-supplied health status and timestamp; report stale/unknown data without probing adapters.
- Verify Python 3.9–3.13 compatibility and existing MPS optional-extra CI.
- Ensure importing UEIF telemetry adds no mandatory runtime dependency.

## Non-goals and trust boundaries

- No automatic adapter probing or process execution.
- No OpenTelemetry/vendor SDK dependency in the core.
- No implicit export, network transmission, durable storage, alerting or dashboard.
- No claim that an adapter is operational merely because it is configured.
- No credential values, secret leases, raw environment data or unrestricted provider output in telemetry.
- Host applications remain responsible for authenticated identity, authorization, clock quality, exporter security, retention and operational response.

## Implementation sequence

1. Existing job, adapter, secret and quota contracts were inspected; secret redaction reuses the established install-audit redactor.
2. Implemented event, metric, health and diagnostics records plus a bounded in-memory sink.
3. Added focused redaction, validation, determinism, health freshness and bounded-storage tests.
4. Exact-head CI passed all 10 jobs; PR #361 was manually reviewed and squash-merged. Roadmap and interactive tracker record the merge and CI evidence.
