# UEIF Q5.1 — Host Execution Profiles

Status: Implementation in progress.
Prerequisites: Q1–Q4 software contracts merged.
Package: `src/idiot/eda/`

## Scope

Q5.1 introduces immutable, trusted-host configuration for local execution profiles and an explicit in-process profile lifecycle. A profile identifies the host platform, working directory and named executable locations. A host must supply the profile directly; it is never inferred from a request, design artifact, AI model or provider manifest.

## Profile contract

- `LocalExecutionProfile` has a stable profile ID, display name, platform label, absolute working directory and a non-empty set of named `LocalExecutable` entries.
- Each executable has a stable identifier and an absolute host path. Executables are selected only by their registered identifier.
- Duplicate profile or executable identifiers are rejected. Relative paths and parent-directory traversal are rejected.
- Profile values are immutable and can be serialized for host configuration/audit display.
- Windows and POSIX absolute path forms can be represented without resolving them on the machine running contract tests.

## Lifecycle

`LocalExecutionProfileRegistry` accepts only typed profiles and registers them in `configured` state. A host must explicitly call `enable` before a profile becomes enabled. Enabled profiles must be explicitly disabled before removal. Listing is deterministic by profile ID. Repeated enable/disable operations are idempotent.

The bundled registry is in-memory and process-local. Durable storage, host authentication/authorization, filesystem and executable verification, process supervision, environment construction, resource quotas and telemetry remain host/runtime responsibilities or later Q5 milestones.

## Security and non-goals

- This milestone adds configuration and lifecycle only; it does not launch processes or execute version probes.
- No shell command, argument vector, environment variable, URL, credential or executable path is accepted from a client/request/model.
- A registered path is host-supplied configuration, not proof that the file exists, is executable, trusted or qualified.
- No implicit PATH lookup, executable discovery, provider install, remote runner, retry, timeout, resource enforcement or durable persistence is introduced.
- Enabling a profile is a host configuration state, not authorization for an arbitrary request to execute. A later execution boundary must bind adapter operations to host policy.

## Q5.1 acceptance criteria

1. Host profiles and named executable entries are immutable and strictly validated.
2. Profile registration is explicit and begins in the configured state.
3. Enable, disable, list and remove operations follow the documented lifecycle.
4. Unknown profile/executable IDs and unsafe path forms fail closed.
5. The package remains dependency-light and does not execute processes.
6. Focused tests and Python 3.9–3.13 CI pass.
