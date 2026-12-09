# UEIF Q5.4 — Resource Quotas

Status: Implementation in progress.
Prerequisites: Q5.1 host execution profiles, Q5.2 optional remote runner contract and Q5.3 secret-provider boundary.
Package: `src/idiot/eda/`

## Scope

Q5.4 defines immutable, host-configured quota policy, typed host-measured usage
snapshots and deterministic quota decisions. It covers wall-clock time, memory,
workspace disk, output bytes, concurrency and cancellation grace. The contract
is independent of operating system, process supervisor and remote runner.

## Contract

- `ResourceQuota` contains finite positive ceilings for wall time, memory,
  disk, output and concurrency, plus a non-negative cancellation grace period.
  Booleans, floats, zero ceilings and negative values are rejected where a
  positive ceiling is required.
- Quotas are immutable, versioned and canonically SHA-256 digestible so a host
  can bind an execution to the exact policy snapshot.
- `ResourceUsage` carries non-negative integer measurements supplied by the
  trusted host. `active_jobs` is the projected count including a candidate
  job when evaluating admission.
- Cancellation elapsed time is valid only after cancellation has been requested
  and must be supplied for that state.
- `evaluate_resource_quota` compares the snapshot to all configured limits.
  Equality with a ceiling is permitted; only a value strictly above it exceeds.
- Concurrency excess denies admission but does not by itself direct termination
  of already-running jobs. Exceeded time, memory, disk, output or cancellation
  grace limits set `terminate_execution` for the host to enforce.
- Decisions bind the quota digest and return deterministic exceeded-limit names.

## Host enforcement boundary

This package does not measure resource use, reserve concurrency slots, schedule
jobs, launch or supervise processes, set OS/container limits, kill processes,
clean workspaces or enforce remote runner quotas. A trusted host must obtain
measurements from its process/container/worker supervisor, serialize admission
decisions, enforce limits at the operating-system or worker boundary, and
perform termination and cleanup. It must not treat a quota decision as proof
that a process was actually stopped.

The host must bind the same quota digest to the job's execution, apply policy
before admission, update usage while work runs, and treat missing/stale or
untrusted measurements as unavailable rather than as zero. This module does
not accept quota values from model-generated requests or artifacts.

## Non-goals

No cgroups, Windows Job Objects, container runtime, Kubernetes, cloud worker,
remote-runner enforcement, durable quota store, accounting service or live
process termination is implemented. Those require host-specific integration
and operational acceptance. Q5.4 is a neutral policy and evaluation contract.

## Acceptance

Focused tests cover schema/version validation, immutability and stable digest,
strict numeric types, exact-limit behavior, every resource dimension,
concurrency admission, cancellation grace, deterministic multi-limit results
and invalid input types. CI acceptance is separate from live host enforcement.
