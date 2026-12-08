# UEIF Q1.5 — Bounded Job Orchestration

Status: Implementation in progress.
Prerequisites: Q1.1–Q1.4 merged.
Package: `src/idiot/eda/`

## Scope

Q1.5 coordinates one request through an explicitly selected, registered adapter. It defines a canonical job record, legal lifecycle transitions, cancellation requests, normalized adapter failures and a host-provided persistence boundary.

This milestone does not implement subprocess isolation, remote worker scheduling, automatic retries, timeout enforcement, artifact byte storage, provenance persistence or real EDA tools.

## Canonical lifecycle

States:

- `queued`
- `running`
- `succeeded`
- `failed`
- `cancel_requested`
- `cancelled`
- `unknown`

Terminal states are `succeeded`, `failed`, `cancelled` and `unknown`. State transitions are monotonic. Terminal states cannot be reopened. A cancellation request is not terminal and does not imply the provider stopped. A provider may finish successfully while cancellation is pending; that race is represented by a transition from `cancel_requested` to `succeeded`.

## Job record

Each immutable `EDAJob` binds:

- UEIF job ID and original request ID/digest;
- selected adapter identity;
- canonical state and timestamps;
- provider-scoped job ID;
- normalized error code/message, when failed;
- optional result digest for later result binding.

A failed job requires a stable error code. User-facing error messages are bounded and stripped of control characters; raw tracebacks remain host diagnostics.

## Orchestration behavior

- `EDAService.submit` requires an explicit adapter ID, validates the request's declared operation and supported input formats, invokes adapter validation, creates a queued job, then submits to the provider.
- Provider submission errors are captured as failed job records.
- `refresh` polls the adapter's canonical job state and persists only legal transitions.
- `cancel` requests provider cancellation and moves the job to `cancel_requested` only when the adapter accepts the request.
- Repeated reads of terminal jobs do not reopen or re-execute work.
- No automatic retries, implicit fallback, or hidden provider selection occur.

## Persistence boundary

`JobStore` is a host-provided protocol with create/get/update operations. `MemoryJobStore` is an ephemeral reference implementation for tests, demos and single-process hosts; it is not durable job history. Durable storage, concurrency control and multi-worker coordination belong to a host-specific implementation and later acceptance work.

## Failure and trust semantics

- Adapter exceptions are normalized to a validated code and bounded message.
- Invalid provider states and invalid cancellation responses fail closed.
- Provider-reported success is still a provider assertion; it is not independent verification, physical sign-off or certification.
- Cancellation acceptance is not cancellation completion.
- Timeouts and retry policies are deliberately not implied by this milestone.

## Q1.5 acceptance criteria

1. Job records bind immutable request and adapter identity.
2. Illegal and terminal-state regressions are rejected.
3. Adapter selection is explicit and capability checked.
4. Submission, polling and cancellation use only the selected registered adapter.
5. Adapter exceptions become bounded, normalized failed-job records.
6. Cancellation remains pending until the provider reports a terminal outcome.
7. Job storage is abstracted behind `JobStore`; the bundled memory store is explicitly non-durable.
8. Python 3.9–3.13 and existing Quenting Q7 regression tests pass.
