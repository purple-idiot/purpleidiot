# UEIF Q6.2 — Adapter Conformance and Security Suite

Status: In progress.
Package: `src/idiot/eda/conformance.py`
Tests: `tests/test_eda_adapter_conformance.py`

## Purpose

Q6.2 provides a reusable, opt-in contract evaluator for trusted adapter
implementations. It checks the existing adapter protocol and exercises the
validate/submit/status/cancel surface using a caller-supplied request.

The evaluator returns an immutable, serializable report with passed, failed and
skipped checks. Exception messages are normalized and redacted through the
existing UEIF adapter-error handling.

## Checks

1. Structural `EDAAdapter` protocol conformance.
2. Typed `ToolCapabilities` declaration.
3. Request validation.
4. Submission returns a non-empty provider-scoped job ID.
5. Status returns one of the canonical UEIF job states.
6. Cancellation returns a boolean acceptance response.

Validation failure prevents provider submission. Submission failure skips status
and cancellation. Malformed status and cancellation responses fail independently.

## Timeout and adversarial behavior

A provider-raised `TimeoutError` is recorded as a failed check and its message is
redacted. The in-process evaluator cannot interrupt a hung synchronous adapter call
or impose a wall-clock deadline. Actual timeouts, process termination, memory/CPU
limits and isolation remain host-runner responsibilities.

The test suite covers successful lifecycle, provider exceptions, timeout exception
handling, malformed job IDs, invalid state values, non-boolean cancellation,
invalid protocol objects, invalid requests and secret redaction.

## Safe use

`check_adapter_conformance` invokes adapter methods and may cause provider-side
effects. Run it only with a disposable adapter and non-production request in a
sandbox/test environment. It is not a security certification, sandbox or
authorization mechanism. The host must still explicitly construct and register
trusted adapter instances.

No dynamic discovery, import-by-string, subprocess, network access, credential
handling, installation or mandatory third-party dependency is introduced.

## Acceptance criteria

- Deterministic immutable conformance report with stable check names.
- Fail-closed handling of malformed adapter outputs.
- Provider exceptions normalized with secret redaction.
- No provider calls after protocol, capability or request rejection.
- Timeout exceptions reported without falsely claiming hard timeout enforcement.
- Focused adversarial regression tests and the full supported CI matrix pass.
