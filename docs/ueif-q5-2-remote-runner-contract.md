# UEIF Q5.2 — Optional Remote Runner Contract

Status: Implementation in progress.
Prerequisite: Q5.1 host execution profiles.
Package: `src/idiot/eda/`

## Scope

Q5.2 defines an optional, dependency-free contract for trusted remote runner deployments. It records exact HTTPS endpoint origins and per-deployment runner-ID allowlists in immutable host configuration, and authorizes a host-authenticated runner identity against those allowlists.

Remote execution remains disabled unless a trusted host explicitly enables a deployment in its policy. The contract does not add a network client, remote dispatch, token issuance, token parsing, cryptographic verification, DNS resolution or transport implementation.

## Trusted deployment configuration

- `RemoteRunnerDeployment` binds one stable deployment ID to one canonical HTTPS origin and a non-empty, unique set of allowed runner IDs.
- The origin is exact and contains no credentials, path, query or fragment. Plain HTTP and ambiguous/non-canonical origins are rejected.
- A deployment is disabled by default. Only host configuration can enable it.
- `RemoteRunnerTrustPolicy` binds a policy ID, exact audience, allowed identity issuers, deployment allowlists and required scopes. Duplicate IDs are rejected.
- The authorization result returns the endpoint from the matched host policy. No endpoint is accepted from a request, identity claim, artifact or model-generated payload.

## Authentication and authorization boundary

`HostAuthenticatedRemoteRunnerIdentity` is a typed container for claims already authenticated by trusted host middleware. It contains no bearer token, private key, client secret or credential material. Constructing the object is not proof of authentication.

Before passing identity claims to UEIF, the host authentication provider must verify the token/signature, issuer, audience, expiry, revocation and any deployment-specific transport binding. UEIF then checks the authenticated issuer and audience against policy, resolves the deployment from the policy, checks the runner ID against that deployment's exact allowlist, checks required scopes, and enforces issued/expiry timestamps.

Unknown issuers, audiences, deployments, runners, scopes and expired/not-yet-valid identities fail closed. Policy and identity records are immutable and policy configuration has a canonical SHA-256 digest.

## Security and non-goals

- This module performs policy checks only. It does not independently authenticate a token or cryptographically verify a signature.
- It does not make HTTP requests, resolve DNS, dispatch jobs, transfer artifacts or accept remote endpoint URLs from untrusted input.
- It does not store credentials or define a secret-provider implementation; that is Q5.3.
- It does not define time/memory/disk/output/concurrency quotas, cancellation enforcement, retries or recovery; those are later Q5 milestones.
- The host remains responsible for TLS certificate validation, outbound network controls, DNS/IP egress restrictions, SSRF protection, authentication provider configuration, durable policy storage, audit logging and transport security.
- An authorization result is a policy decision, not evidence that a remote runner is reachable, healthy, isolated, correctly provisioned or qualified.

## Q5.2 acceptance criteria

1. Remote deployments are optional and disabled by default.
2. Host policy explicitly allowlists exact HTTPS deployment origins and runner IDs.
3. Authenticated identity claims are bound to an allowed issuer, audience, deployment, runner ID, scope set and validity window.
4. Unknown, expired, disabled or mismatched identities fail closed.
5. Endpoint selection comes only from trusted host policy; request/model payloads cannot supply it.
6. The core remains dependency-light and performs no network or credential operations.
7. Focused tests and Python 3.9–3.13 CI pass.
