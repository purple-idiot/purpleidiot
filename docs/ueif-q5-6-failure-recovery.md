# UEIF Q5.6 — Failure Recovery

**Status:** Complete — PR #362 merged  
**Branch:** `ueif/q5-6-failure-recovery`  
**Baseline:** Q5.5 telemetry and diagnostics  
**Scope:** idempotency records, bounded retry decisions, and safe reconciliation of interrupted jobs.

## Objective

Make interrupted execution recoverable without blindly replaying work, exceeding retry budgets, or claiming provider success without digest-bound result evidence.

## Deliverables

1. **Idempotency ledger:** immutable records bind a caller-provided idempotency key to the exact request digest, selected adapter identity and UEIF job ID. Reuse with a different request digest is a conflict. Reuse with the same digest returns a decision to reuse an existing result or reconcile the existing attempt; it never authorizes a second execution.
2. **Atomic host-store contract:** define the operations a durable host implementation must make atomic. Include a bounded, thread-safe in-memory implementation for tests and single-process demonstrations only. It is not durable across process restarts.
3. **Bounded retry policy:** deterministic, explicit allowlist of retryable normalized error codes, maximum total attempts, capped exponential backoff, and host-supplied current time. No implicit retries, sleeps, timers, jitter, or provider calls.
4. **Interrupted-job reconciliation:** accept an explicit host-collected provider observation bound to both UEIF and provider job IDs. Reject stale/future observations for automated reconciliation. Never poll or resubmit. Preserve unknown state; do not regress lifecycle state. A succeeded observation requires a valid result digest; a failed observation requires a stable error code and sanitized message.
5. **Tests and documentation:** test key reuse/conflicts, state transitions, concurrency, retry ceilings/backoff, stale/future/mismatched observations, terminal-state preservation, and evidence requirements.

## Safety boundaries

- Idempotency is only as durable and cross-process safe as the host-provided store. The in-memory implementation is explicitly ephemeral.
- The caller must validate the request and selected adapter before claiming, then gate dispatch strictly on the first `execute` decision. The host must persist the idempotency claim and job record transactionally before external dispatch. If a crash leaves dispatch outcome uncertain, reconcile the existing provider job; do not submit again.
- This milestone defines the neutral ledger and host-store contract; it does not automatically wrap the existing `EDAService.submit` method or claim that existing Studio dispatch paths are wired to use it.
- A UEIF idempotency key does not magically guarantee provider-side exactly-once execution. Providers must support and honor their own idempotency token for that stronger guarantee.
- Retry policy evaluation is advisory and deterministic. The host owns scheduling, attempt execution, cancellation, resource accounting and audit.
- Reconciliation consumes supplied observations only. It does not call adapters, probe executables, poll providers, resubmit jobs or persist records.
- A provider-reported success without a valid result digest is not accepted as success.
- No automatic retry, background worker, filesystem persistence, network access or mandatory dependency is added.

## Acceptance criteria

- Immutable, strictly validated idempotency and recovery records.
- Same key + same request digest cannot authorize duplicate dispatch; same key + different digest is rejected.
- Concurrent in-memory claims for one key resolve to exactly one new claim.
- Retry decisions enforce explicit error-code allowlists and total-attempt ceilings; backoff is capped and reproducible.
- Reconciliation binds observations to exact job/provider IDs and respects timestamps, state transitions and result evidence.
- Terminal jobs remain terminal; uncertain or stale observations require host/operator reconciliation rather than replay.
- Python 3.9–3.13 and existing MPS optional-extra CI pass.
- No mandatory runtime dependency.

## Implementation sequence

1. Inspected the existing job lifecycle, job-store protocol, remote runner and quota contracts.
2. Implemented idempotency, retry and interrupted-job recovery contracts without changing the existing adapter submit protocol.
3. Added focused tests for determinism, concurrency, lifecycle safety and evidence handling.
4. Exact-head CI passed all 10 jobs; PR #362 was reviewed and squash-merged. Roadmap and interactive tracker record the merge and CI evidence.


## Merge and acceptance record

- PR: [#362](https://github.com/purple-idiot/purpleidiot/pull/362)
- Exact PR head: `19c172bb1381e5bf09143778126952edc011fbca`
- Exact-head CI: [run #48251162977](https://github.com/purple-idiot/purpleidiot/actions/runs/48251162977), 10/10 jobs passed (Python 3.9–3.13 and MPS optional extras).
- Squash merge: `4b7152cf1c7f0bf604b46ae1c65c0bf371f8fe8e`.
- Host dispatch integration and provider-side exactly-once guarantees are explicitly not claimed.
