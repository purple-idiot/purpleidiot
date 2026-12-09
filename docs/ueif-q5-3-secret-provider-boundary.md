# Q5.3 — Secret-Provider Boundary

## Purpose

Q5.3 defines a neutral boundary for credentials needed by trusted host-side EDA
integrations. Credential values must not enter model context, EDA request payloads,
provider manifests, job records, logs, audit events, evidence bundles or artifacts.
Requests may carry an opaque `SecretReference` identifier when the host workflow
requires one; the identifier is not a credential and must not encode credential
material.

## Contract

- `SecretReference` contains a host provider ID, opaque secret ID, optional version
  and optional purpose allowlist. Its serialized form contains metadata only.
- `SecretProviderBoundary` is constructed by trusted host code with an explicit
  provider mapping and mandatory host authorization callback. Requests cannot
  register providers or replace the authorizer.
- Providers implement `get_secret(secret_id, version=None)`. No vault SDK is
  imported by UEIF and no provider is discovered or installed automatically.
- Resolution checks the reference purpose, configured provider and host callback
  before asking the provider for material. Unknown providers, denied purposes,
  authorization failures and provider failures fail closed.
- `SecretLease` exposes a short-lived memoryview only inside a context manager.
  Closing the lease releases the view and overwrites its backing bytearray.
  String/repr and serialization do not expose secret material.
- Provider and authorization exceptions are replaced with sanitized errors so
  exception messages cannot accidentally propagate secret values.

## Host responsibilities and limitations

The host owns vault integration, provider credentials, authentication,
authorization policy, secret rotation/revocation, provider lifecycle, transport
security, memory/process isolation, audit policy and adapter injection. The host
must pass the lease only to the trusted adapter operation that needs it and must
not copy the bytes into requests, model prompts, logs, exception text, job
metadata, artifacts or evidence.

Python cannot guarantee secure erasure of immutable copies, memory snapshots,
swap, provider/runtime copies or copies deliberately made by caller code. A
memoryview can also be copied by its recipient. The lease is a best-effort
lifetime and accidental-disclosure boundary, not a hardware security boundary,
vault implementation, encryption system or guarantee against malicious code.

## Non-goals

This milestone does not integrate a specific vault (AWS Secrets Manager, Azure
Key Vault, HashiCorp Vault, etc.), implement authentication or secret rotation,
inject secrets into existing EDA adapters, change the EDA request schema, persist
credentials, or claim end-to-end secret isolation in Studio. No live provider is
connected or tested. Those require a separately configured host integration.

## Acceptance

Focused tests cover reference metadata, strict provider configuration, host
authorization, purpose allowlists, sanitized failures, lease closure/serialization
and invalid provider output. This is a software contract only; it does not certify
the host's vault, memory protection or adapter behavior.
