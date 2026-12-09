# UEIF Adapter Integration Cookbook

## A. Add an in-process Python adapter

1. Subclass AdapterBase.
2. Declare ToolCapabilities with a stable adapter_id and supported operations/formats.
3. Implement validate, submit, status and cancel.
4. Keep validate deterministic and side-effect free.
5. Use an explicit host-owned AdapterRegistry.
6. Run check_adapter_conformance with a disposable request.
7. Add provider-specific tests for malformed outputs, cancellation, timeout and secret redaction.

## B. Ship a Python adapter package

1. Build a wheel; do not distribute source archives through the initial Q6.4 workflow.
2. Review package provenance and license.
3. Stage it in a host-controlled wheel directory.
4. Compute SHA-256 and pin package name/version plus the UEIF API range in a trusted manifest.
5. Create a plan and display it to an administrator.
6. Require the host's authorization and administrator callbacks.
7. Audit the request and outcome.
8. After installation, separately review, construct, test and explicitly register the adapter.

## C. Implement a foreign-language adapter

1. Implement ueif.adapter.v1 using the shared JSON Schema.
2. Support initialize, submit, status, cancel and shutdown.
3. Return the existing ToolCapabilities fields in the handshake.
4. Keep request/response correlation IDs unchanged.
5. Return canonical job states and boolean cancellation acceptance.
6. Use provider-scoped opaque job IDs.
7. Never put artifact bytes, secrets, commands or filesystem paths in the protocol envelope.
8. Let the trusted host supervise the runtime and enforce quotas/timeouts.

## D. Operate safely

- Keep adapters in a dedicated environment with least privilege.
- Pin package artifacts by digest and preserve audit records.
- Keep adapter installation separate from activation/registration.
- Treat malformed messages, unexpected output and timeouts as failures.
- Preserve native provider evidence and distinguish software CI from live-tool qualification.
