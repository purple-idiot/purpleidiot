# UEIF Q6.1 — Adapter Authoring SDK

Status: In progress.
Package: `src/idiot/eda/`
Reference implementation: `examples/eda_adapter/`

## Purpose

Q6.1 gives adapter developers a typed, low-friction starting point while preserving
the existing `EDAAdapter` structural protocol and explicit `AdapterRegistry`
registration. It is an authoring convenience layer, not a plugin loader or trust
system.

## Developer surface

Import `AdapterBase`, `EDARequest` and `ToolCapabilities` from `idiot.eda`.
Subclass `AdapterBase` and provide:

- `submit(request: EDARequest) -> str`: submit one already-validated request and
  return a provider-scoped job identifier.
- `status(job_id: str) -> str`: return the canonical UEIF job state.
- `cancel(job_id: str) -> bool`: report whether a cancellation request was accepted;
  acceptance does not mean cancellation has completed.
- `validate(request: EDARequest) -> None`: optionally extend the common validation,
  calling `super().validate(request)` first.

The base class requires an immutable `ToolCapabilities` declaration and validates
request type, declared operation and declared input media types. Provider-specific
validation belongs in the subclass and should be side-effect free.

## Minimal usage

```python
from idiot.eda import AdapterBase, EDARequest, ToolCapabilities

class MyAdapter(AdapterBase):
    def __init__(self):
        super().__init__(ToolCapabilities(
            adapter_id="vendor.tool",
            adapter_version="1.0.0",
            tool_name="Vendor Tool",
            tool_version="2026.1",
            operations=("inspect",),
            input_formats=("application/json",),
        ))

    def submit(self, request: EDARequest) -> str:
        self.validate(request)
        # Delegate to a fixed, host-configured provider integration.
        return "provider-job-123"

    def status(self, job_id: str) -> str:
        return "queued"

    def cancel(self, job_id: str) -> bool:
        return False
```

The returned object still satisfies the original `EDAAdapter` protocol and can be
registered by trusted host code:

```python
from idiot.eda import AdapterRegistry

registry = AdapterRegistry()
registry.register(MyAdapter())
```

## Reference example

`examples/eda_adapter/ExampleAdapter` demonstrates the full interface using a
synthetic in-memory job lifecycle. It does not invoke an EDA tool and must not be
mistaken for a real provider integration.

## Trust and execution boundaries

- Adapter objects are constructed and registered explicitly by trusted host code.
- No entry-point scanning, import-by-string, automatic discovery or installation.
- No subprocess, shell, network, filesystem or credential access is added by the SDK.
- Adapter implementations remain trusted Python code; this SDK does not sandbox them.
- The SDK adds no runtime dependency and does not import TACTO or Quenting.
- Provider-specific output/evidence remains subject to the existing UEIF contracts,
  provenance checks, quotas, approval gates and host execution policy.

## Q6.1 acceptance criteria

1. The SDK is typed and compatible with Python 3.9–3.13.
2. Invalid capabilities and incomplete subclasses fail closed.
3. Common request validation rejects wrong types, undeclared operations and
   unsupported input media types.
4. SDK subclasses satisfy the existing runtime-checkable `EDAAdapter` protocol.
5. A synthetic reference template demonstrates explicit registration and job
   lifecycle methods without claiming real tool execution.
6. Focused tests and the full existing CI matrix pass.
7. No automatic plugin loading, provider installation, or mandatory dependency is
   introduced.

## Next

Q6.2 will add reusable adapter conformance and adversarial tests. Q6.1 intentionally
does not duplicate that future suite.
