# Agent Workstation Architecture and Implementation Plan

**Status:** AWC-9 implementation baseline on `feature/awc-9-codex-session-runtime` (derived from `feature/agent-command-centre`)  
**Repository baseline inspected:** `main` at `e6ce19d874cd85aaeb06c37e7c18a983d3e1d8df` (2026-12-09)  
**Scope:** Separate local development workstation; not a Quenting runtime dependency.

## 1. Product boundary

The Agent Workstation is a developer-side application that coordinates five specialist workers against a checked-out Purple Idiot repository. It is not part of Quenting's runtime and must not be imported by Quenting. The five workers are replaceable execution slots, not five required LLM services. Each worker may use deterministic scripts, language tooling, test runners, APIs, optional model-backed planning, or a combination.

The product director approves priorities, risky actions, and promotion. ChatGPT acts as central architect and reviewer. Local workers execute bounded assignments and report evidence.

## 2. Repository facts established from source

- The repository is Python-first, supports Python 3.9–3.13, and has no base runtime dependencies.
- `pyproject.toml` already has an optional `studio` extra (FastAPI/Uvicorn/OpenTelemetry API) and a `purple-idiot-studio` entry point.
- `src/idiot/studio/server.py` is the existing FastAPI host for Creative, TACTO, EDA and Quenting Studio routes. It already owns a local workspace and audit/lifecycle services.
- `src/idiot/ai/agents.py` implements bounded agents with explicit tool registration and per-agent step limits.
- `src/idiot/ai/orchestration.py` implements host-authored immutable DAG plans, deterministic sequential scheduling, explicit dependency output handoff, bounded context, and fail-fast partial results.
- `src/idiot/eda/audit.py` contains JSONL audit storage; `src/idiot/eda/telemetry.py` contains EDA telemetry primitives.
- Existing Studio documentation describes a loopback-only, single-user service. It has no general remote authentication layer and must not be exposed directly to a LAN/WAN.
- Existing orchestration is an application-level AI workflow abstraction, not an OS process supervisor, workspace manager, git worktree manager, or multi-worker job queue.

These existing systems will be reused only through stable public contracts. The workstation gets its own package and storage namespace.

## 3. Five specialist workers

1. **Quantum Device Physics** (`quantum_device_physics`) — quantum-device physics, materials, device models and device-level behaviour.
2. **Physical CAD & Layout** (`physical_cad_layout`) — geometry, physical layout, placement, routing and layout artifacts.
3. **Simulation & Engineering Analysis** (`simulation_engineering_analysis`) — device/circuit simulation, modelling and engineering analysis with reproducible evidence.
4. **PDK, DRC/LVS & Foundry Integration** (`pdk_drc_lvs_foundry`) — process design kits, design-rule checks, layout-versus-schematic verification and foundry process integration.
5. **Tapeout & Manufacturing** (`tapeout_manufacturing`) — tapeout preparation, manufacturing data, foundry handoff and production integration.

The Command Centre's own software engineering remains platform work, not a sixth semiconductor specialist agent.

Each worker has a stable role ID, independent workspace, explicit capabilities, task history and resource budget. The role definition does not imply a specific model provider or permanent process.

## 4. Target architecture

```
Product Director / ChatGPT Architect
                 |
       Agent Command Centre (web)
                 |
     Workstation API + Controller
       |         |          |
   Scheduler  Approval   Audit/Event Store
       |         |          |
       +---- Worker Registry+
                 |
       Five Specialist Workers
                 |
     Isolated Git Worktrees/Branches
                 |
       Local Execution Supervisor
                 |
       Allowlisted tools and commands
                 |
        Host OS / Git / CI / Tests

Telemetry collector --> Dedicated observability UI
```

### 4.1 Controller and scheduler

- Persistent task records with explicit states: queued, assigned, running, awaiting_approval, succeeded, failed, cancelled.
- Deterministic dependency scheduling, bounded concurrency, per-agent capacity and global resource budgets.
- Lease/heartbeat handling so interrupted workers can be marked stale and recovered without silently replaying side effects.
- Inter-agent messages are structured, addressed, size-bounded, correlated to task IDs, and stored as audit events. Messages are untrusted data, never authority.
- A worker may propose follow-up work; only the controller/product director can accept it into the queue.
- Task execution is idempotency-aware. No automatic replay of an action that may have produced external side effects.

### 4.2 Workspace and Git isolation

- One dedicated Git worktree and branch per active worker assignment, rooted below a configured workstation data directory outside the project checkout.
- Branch naming is constrained to `agent/<worker-id>/<task-id>`; worker code cannot choose `main` or arbitrary refs.
- Worktree paths are canonicalized and checked to remain under the configured workspace root.
- Workers may inspect and modify only their assigned worktree. Cross-worker changes travel through reviewed commits/patches, not shared working directories.
- Commit creation, branch publication, pull-request creation, and promotion are distinct operations with approval policies.
- The workstation never merges to `main`. Promotion to `main` is a separate human-approved release action and is outside this feature's automatic behavior.

### 4.3 Secure local execution

- Commands are passed as argument arrays; shell interpretation is disabled.
- Executable and argument policies are explicit. No arbitrary shell, script, URL, or executable invocation from model output.
- Every process has a validated working directory, minimal environment, timeout, output cap and process-group lifecycle.
- Secrets are not placed in task prompts, audit events, telemetry labels or worker-readable environment by default.
- Default network binding is loopback. Remote/mobile access requires an explicit bind setting plus authentication, CSRF/origin controls, and a documented network exposure warning.
- A local supervisor is the trust boundary; Python workers are not treated as a sandbox. For genuinely untrusted code, use OS/container isolation and least-privilege accounts.
- Resource monitoring reports CPU, memory, disk, process state and worker/task usage. Use `psutil` as an optional provider with a standard-library fallback where possible.

### 4.4 Observability

A separate telemetry surface, not merely a tab in the task UI, shows:
- worker heartbeat and availability;
- queue depth, task duration, success/failure/cancellation;
- CPU and memory per process/worker where supported;
- disk/worktree usage and subprocess counts;
- command policy denials, approvals and Git actions;
- structured logs and correlated audit events.

Telemetry defaults to metadata only. Prompts, model outputs, tool arguments/results, environment values, tokens and file contents are excluded unless a future explicit redaction-reviewed opt-in is added.

### 4.5 Web and mobile UI

The Command Centre provides worker cards, queue and task detail, dependency graph, messages, workspace/branch links, approval inbox and action history. The separate telemetry dashboard provides time-series/resource and health views. Both are responsive for phone/tablet use. Mobile UI is a remote control surface; it does not move execution onto the phone.

## 5. Integration strategy

- Add a separate `idiot.agent_workstation` package; do not import it from `idiot.quenting` or register it as a default framework module.
- Keep base `purple-idiot` dependency-free.
- Add a dedicated optional extra and entry point only after the local API/UI contracts are implemented and tested.
- Reuse existing AI `Agent` / `AgentOrchestrator` only as optional reasoning adapters; the process supervisor and worker scheduler remain deterministic and provider-neutral.
- Reuse existing Studio visual conventions, but do not expose the existing unauthenticated Studio host as the workstation remote API.

## 6. Delivery milestones

| Milestone | Deliverable | Acceptance gate |
|---|---|---|
| AWC-0 | Source audit, architecture contract, branch isolation | Branch exists from inspected main; no main writes |
| AWC-1 | Domain contracts: worker roles, task state, message, policy, approval and audit event | Validation, immutability, serialization and state-transition tests |
| AWC-2 | Persistent controller and scheduler | Dependency ordering, capacity limits, lease/heartbeat and restart tests |
| AWC-3 | Worktree manager and Git lifecycle | Path traversal/ref injection prevention; isolated worktrees; no main mutation |
| AWC-4 | Local execution supervisor and resource monitor | No shell, allowlist enforcement, timeout/output caps, cleanup and resource tests |
| AWC-5 | FastAPI API and approval workflow | Auth, CSRF/origin checks, authorization, audit completeness and API tests |
| AWC-6 | Agent Command Centre web UI | Worker/task/approval workflows and responsive browser tests |
| AWC-7 | Dedicated telemetry dashboard | Metrics, health, correlation and mobile responsiveness |
| AWC-8 | End-to-end hardening and packaging | Python 3.9–3.13 CI, package audit, security review, install/launch docs |

## 7. Explicit exclusions

- No modification or merge into `main`.
- No automatic approval of agent output, Git pushes, PR merges, releases or deployments.
- No assumption that five LLMs are always running.
- No requirement for Quenting to import, install or launch this workstation.
- No direct network exposure of the existing Studio service.
- No claim that subprocess allowlisting alone is a sandbox.
- No unbounded parallelism, autonomous agent spawning, shared writable workspaces or unreviewed cross-agent file access.

## 8. Initial implementation order

Start with the workstation's provider-neutral contracts and append-only audit model. Then implement persistent scheduling and isolated worktree lifecycle before connecting process execution. The web API must be built over those tested services, followed by the Command Centre and the separate telemetry dashboard. This sequence prevents a polished UI from masking missing execution and security guarantees.
