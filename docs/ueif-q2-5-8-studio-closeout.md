# UEIF Q2.5.8 — Multi-provider Studio Closeout

**Status:** In progress  
**Branch:** `ueif/q2-5-8-studio-closeout`  
**Depends on:** Q2.5.7 — PR #321

## Objective

Complete the engineering-loop path inside Purple Idiot Studio while retaining the existing UEIF adapter/job/provenance boundaries. Four specialist adapters remain independently configured by trusted host code; TACTO and Quenting remain independent domain entry points.

## Implementation in progress

### Durable engineering-loop store

`idiot.ai.sqlite_engineering_loop_store.SQLiteEngineeringLoopStore` provides:

- Workspace-owner scoped SQLite records and project lookup.
- Full typed `EDARequest` snapshots, including immutable design references, input artifact references, options and idempotency metadata.
- Read-time canonical SHA-256 verification of each run snapshot.
- Transactional updates, version checks and a bounded 4 MiB record limit.
- Append-only audit events with sequence, timestamp, state, version and snapshot digest.
- Immutable iteration/request identity, approval actor, provider job/result digest and assessment lineage.
- Restart-safe serialization of structured assessments and findings.

The store does not persist adapter objects, credentials, provider secrets or raw provider URLs. Provider jobs, results and artifact provenance remain in the existing Studio EDA job store.

### Restart recovery

The loop coordinator can rehydrate a proposal from its durable typed request. If the durable step records a trusted approval actor, the proposal is revalidated against the currently registered host policy and that actor is re-authorized by the host before execution. Missing or changed policy and denied approval fail closed.

### Studio API and operator UI

The current API surface is:

- `GET /api/eda/diagnostics` (configuration-only capability and policy coverage; no provider invocation)\n- `GET /api/eda/engineering/policies`
- `GET /api/eda/engineering-loops` (optional `project_id` filter)
- `POST /api/eda/projects/{project_id}/engineering-loops`
- `GET /api/eda/engineering-loops/{run_id}`
- `POST /api/eda/engineering-loops/{run_id}/approve`
- `POST /api/eda/engineering-loops/{run_id}/reject`
- `POST /api/eda/engineering-loops/{run_id}/execute`
- `POST /api/eda/engineering-loops/{run_id}/refresh`
- `POST /api/eda/engineering-loops/{run_id}/assess`
- `POST /api/eda/engineering-loops/{run_id}/corrections`
- `GET /api/eda/engineering-loops/{run_id}/review-package`
- `GET /api/eda/engineering-loops/{run_id}/events`

The EDA Workbench now includes configuration-only provider diagnostics and an operator panel for configured policy visibility, proposal creation, approval/rejection, execution/refresh, assessment entry, correction snapshot selection, review packages and audit events. It never configures adapters or policies from the browser.

Trusted host configuration supplies `eda_adapters`, `eda_engineering_policies` and `engineering_approval_authorizer` to `create_app`. Client payloads cannot register providers or policies. Reviewer identity is only a claim; the host authorizer is the authority.

### Revision identity

Each Studio project is an immutable snapshot and may have a distinct project ID. A correction may therefore point to a new project snapshot ID, but it must preserve the same domain and domain-owned design ID and use a new revision/content digest. The loop root project ID continues to identify the initial snapshot.

## Remaining acceptance work

- Operator-facing Studio UI for provider configuration diagnostics, loop state, approvals, findings and evidence.
- End-to-end tests for all four configured adapters and representative TACTO and Quenting flows.
- Concurrency, workspace isolation, unauthorized approval, restart recovery and audit tamper tests.
- Python 3.9–3.13 CI and a clear report separating fake-runner CI from real-tool smoke acceptance.
- Real KiCad 11, KLayout/PDK, ngspice and OpenROAD/platform smoke results remain separate external acceptance items.

## Safety boundaries

- No client/model provider installation, executable selection, shell/Tcl/script input, credential entry or arbitrary filesystem paths.
- All provider execution flows through the existing `EngineeringActionRegistry`, `EDAService`, registered adapter and existing job/provenance store.
- The default host has no approval authority; it must inject an authorizer. Approval is denied otherwise.
- Provider success and AI assessment are not physical sign-off, certification, foundry approval or release authorization.
