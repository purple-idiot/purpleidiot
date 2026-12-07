# Quenting Q8.5 — Security, Credentials and Audit

Status: implementation in progress. This milestone adds host-managed credential references, a fail-closed authorization boundary, redacted security events and a locally verifiable append-only audit chain. It does not replace the host application's identity provider, secret manager, operating-system controls or external audit retention.

## Public API

Exported from `idiot.quenting`:

- `CredentialReference` — opaque provider-scoped handle to a secret in a host-managed store; contains no secret value.
- `CredentialGrant` and `CredentialRequest` — exact principal/provider/resource/operation/authorization identity, scope set and expiry.
- `CredentialAccessPolicy` — exact-match, least-privilege, expiry-aware authorization; rejects mismatches and missing scopes.
- `CredentialResolver` — host-supplied protocol for resolving a reference.
- `CredentialBroker` — records an authorization decision before resolution, resolves only after authorization and required audit persistence, and fails closed on audit or resolver failure.
- `CredentialLease` — short-lived in-process access object with explicit reveal and close operations; its string/repr output is redacted.
- `SecurityAuditEvent`, `SQLiteAuditLog` and `redact_sensitive` — structured redacted events and a durable SHA-256 hash chain.

## Authorization contract

A grant is valid only for the exact principal, provider, resource and authorization ID. The requested operation must be explicitly listed, every requested scope must be granted, and the grant must not be expired. There are no wildcard grants, implicit defaults, provider fallback or credential discovery.

A reference's provider must exactly match the requested provider. The resolver is called only after the authorization decision has been durably audited. Any authorization mismatch, expired grant, audit write failure, missing resolver, resolver failure or empty secret fails closed.

## Credential handling

Quenting accepts only opaque reference IDs. The host application implements `CredentialResolver.resolve(reference)` using its chosen vault, OS key store, cloud secret manager or HSM integration. Secret values are not placed in request metadata, SQLite audit events or diagnostics by this module. The broker does not persist or cache resolved values; callers should pass a lease only to the intended adapter and close it promptly.

Python cannot guarantee zeroization of immutable strings or prevent a trusted in-process adapter from copying/logging a revealed value. Production hosts must enforce process isolation, secret-manager IAM, memory/logging controls, rotation and external authorization. A lease is a best-effort lifetime boundary, not a hardware-backed secure enclave.

## Audit contract

The SQLite audit store uses WAL and FULL synchronous commits, file mode 0600 where supported, append-only UPDATE/DELETE triggers and a SHA-256 hash chain over canonical event JSON. Every event includes actor, action, resource, decision, reason code, correlation ID, timestamp and redacted metadata. Provider exception messages and credential values are not written by the broker.

The hash chain detects modification, deletion, reordering or insertion when verified against a trusted prior digest. SQLite triggers are not protection against a database owner who can replace the file or drop triggers. For stronger guarantees, hosts must export and anchor digests in an independently controlled append-only service or signed external log. Local SQLite is single-host storage, not a distributed audit service.

## Acceptance tests

`tests/test_quenting_q8_5_security_audit.py` covers exact grant matching, principal/provider/resource/authorization mismatches, operation and scope denial, expiry, duplicate/invalid grants, reference-provider mismatch, no resolution on denial, sanitized resolver failures, audit-failure fail-closed behavior, lease redaction/closure, sensitive metadata and inline secret redaction, append-only triggers, persistence and hash-chain verification.

## Explicit limitations

No vendor secret manager, IAM integration, SSO, HSM, hardware-backed key storage, distributed audit backend, external digest anchoring, credential rotation service or production identity verification is bundled. The host application owns identity proof, grant issuance, secret storage, adapter isolation and external audit retention. The local hash chain is tamper-evident under its stated trust assumptions, not tamper-proof.
