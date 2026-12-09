# Q4.2 — Multi-tool Workflow DAGs

## Purpose

Q4.2 composes the revision-bound verification profiles from Q4.1 into a deterministic dependency graph. It validates graph structure and provides a host-facing scheduler state machine with bounded dispatch and explicit failure propagation. It does not execute providers or interpret engineering results.

## Contracts

- `WorkflowStep` binds one unique step ID to one profile ID and declares prerequisite step IDs.
- `VerificationWorkflowDAG` binds the complete set of profiles in one `VerificationPlan` to that plan's domain and immutable target revision.
- Workflow construction rejects duplicate step IDs, duplicate profile use, unknown dependencies, unknown profiles, missing plan-profile coverage, invalid concurrency limits and dependency cycles.
- A stable lexicographic Kahn topological sort produces a deterministic execution order independent of input step ordering.
- The workflow digest covers the workflow identity, exact revision, plan digest, concurrency limit and normalized topological step graph.
- `WorkflowExecutionState.dispatch_ready()` dispatches only steps whose prerequisites passed and never exceeds the declared concurrency limit.
- `complete()` accepts host-reported passed/failed outcomes only for running steps. A failure requires a rationale and transitively blocks pending descendants; independent branches remain eligible to run.
- State snapshots preserve workflow and plan digests alongside deterministic step states and failure reasons.

## Trust and execution boundaries

The scheduler returns step IDs; it does not invoke tools, resolve executables, install providers, accept commands or access artifacts. The trusted host must resolve each step to its already-approved profile/provider/job boundary, enforce authorization and resource limits, and attach actual execution evidence through the existing Q3/Q4 contracts. A host-reported pass is not physical sign-off, certification or release approval.

TACTO and Quenting retain ownership of their domain requirements, check semantics, units and interpretation. A workflow is bound to one domain and one exact revision; it cannot combine profiles from another domain or revision.

## Acceptance evidence

Focused tests cover deterministic topological ordering and digest identity, missing dependencies, cycles, duplicate IDs, unknown and incomplete profile references, positive concurrency limits, bounded deterministic dispatch, prerequisite gating, transitive failure blocking, independent branch continuation and validation-before-state-transition. Repository CI remains responsible for Python 3.9–3.13 compatibility.

## Non-goals

- Provider execution, executable resolution or installation.
- Automatic retries, durable scheduler persistence or cross-process recovery.
- Model-supplied commands, arbitrary scripts or dynamic adapter loading.
- Treating a workflow completion state as proof of engineering correctness.
