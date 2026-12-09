# UEIF Q6.5 — Language-Neutral Adapter Interoperability

**Status:** In progress  
**Protocol:** ueif.adapter.v1  
**Scope:** optional C/C++, Rust, JavaScript and Dart adapter implementations through a stable language-neutral wire contract.

## Decision

UEIF remains Python-first at the host layer. Third-party adapters may be implemented in another language without requiring that language runtime or SDK in the UEIF core. The first interoperability boundary is UTF-8 JSON Lines with a versioned message envelope. It is transport-neutral at the contract level; a trusted host may connect it to a process, local socket or another supervised transport.

This milestone deliberately does not add a process launcher, socket server, dynamic library loader, FFI bridge, runtime installer or automatic adapter discovery. Those are host deployment decisions and require a concrete provider integration, threat review and lifecycle policy. No language-specific runtime becomes a mandatory dependency.

## Protocol v1

Each message is one UTF-8 JSON object terminated by a newline. The protocol identifier is ueif.adapter.v1. Every message has a correlation ID.

Message kinds:

- request: id, method, params
- response: id, result
- error: id, error.code and error.message

The initial method allowlist is initialize, submit, status, cancel and shutdown. Unknown methods and extra envelope fields are rejected. Message size is bounded to 1 MiB. Duplicate JSON object keys and non-finite numeric values are rejected.

The initialize result contains an AdapterWireHandshake with:
- adapter ID and adapter version;
- minimum and maximum supported UEIF API versions;
- ToolCapabilities using the existing neutral contract fields;
- protocol identifier.

The host evaluates the advertised API range through Q6.3 compatibility negotiation before making the adapter eligible for explicit host registration. A compatible handshake is not authorization, trust, conformance or engineering qualification.

## Method payload conventions

- initialize: empty params; result is the handshake.
- submit: params contains one serialized EDARequest; result contains a provider-scoped job ID.
- status: params contains provider_job_id; result contains one canonical UEIF job state.
- cancel: params contains provider_job_id; result contains accepted as a boolean. Acceptance is not cancellation completion.
- shutdown: empty params; result confirms orderly adapter-side shutdown.

All identifiers and job IDs are opaque strings. Artifact bytes are not sent inline by this protocol; requests refer to existing host-authorized artifact references. Provider-native payloads and measurements remain preserved in the existing contracts.

## Language policy

C/C++, Rust, JavaScript and Dart can implement the same JSON-lines schema with their standard JSON libraries. No per-language ABI or SDK is introduced without a named integration that needs it. This avoids freezing four redundant client libraries before a real adapter requires them. Language-specific examples and tutorials belong in Q6.6 after the wire contract is accepted.

## Security and host responsibilities

- The protocol validator parses messages only; it never launches processes, opens pipes/sockets or executes adapter code.
- The host owns executable identity, runtime path, environment, working directory, process lifetime, CPU/memory quotas, output limits, cancellation, authentication and audit.
- A model, project file or remote adapter message cannot choose executable paths, command arguments, environment variables, credentials or host permissions.
- The host must explicitly authorize the adapter and explicitly register the validated adapter instance.
- A process transport must enforce timeouts and terminate/reap the child on protocol violations. The pure protocol module cannot interrupt a hung process.
- Treat foreign adapter code as trusted executable code, not sandboxed code. Use a dedicated environment and least privilege.
- Handshake and schema validity do not imply Q6.2 conformance. Run conformance using a disposable adapter and approved test request.

## Implementation

- src/idiot/eda/adapter_wire.py: bounded JSONL envelope encoder/decoder, strict method and field validation, handshake validation and Q6.3 compatibility evaluation.
- schemas/ueif-adapter-wire-v1.schema.json: language-neutral JSON Schema.
- tests/test_eda_adapter_wire.py: protocol, malformed input, duplicate key, size limit and compatibility tests.

No runtime dependency or cross-domain import is added.

## Acceptance

- Deterministic request/response/error envelopes and correlation IDs.
- Strict bounded parsing with duplicate-key, unknown-field, invalid UTF-8 and non-finite-number rejection.
- Typed handshake bound to existing ToolCapabilities and UEIF API compatibility range.
- C/C++, Rust, JavaScript and Dart can implement the same wire contract without per-language runtime dependencies in UEIF core.
- No subprocess, socket, FFI, dynamic loader, import or auto-registration behavior is introduced.
- Python 3.9–3.13 and MPS optional-extra CI pass.
