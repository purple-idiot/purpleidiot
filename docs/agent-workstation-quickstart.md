# Agent Workstation Quick Start

This is a separate developer-side tool. It is not imported by Quenting and is not installed by the base Purple Idiot dependency set.

## Install and launch

From a local checkout of this branch:

```bash
python -m pip install -e ".[agent-workstation]"
purple-idiot-agents --repository .
```

The service binds to `127.0.0.1:8765` by default. Open `http://127.0.0.1:8765` on the PC. Copy the bearer token printed in the terminal into the browser's Access Token field. The token is stored in that browser's local storage. The token file and SQLite/audit data live under `~/.purpleidiot/agent-workstation`; worktrees live under `~/.purpleidiot/agent-workspaces` by default.

The Command Centre seeds these five specialist role records as offline:
1. Quantum Device Physics
2. Physical CAD & Layout
3. Simulation & Engineering Analysis
4. PDK, DRC/LVS & Foundry Integration
5. Tapeout & Manufacturing

A worker process registers its role as idle when its configured runtime starts. Creating a task places it in the persistent queue. Tasks requiring approval remain unclaimable until the product director approves them in the Command Centre.

## Mobile access

Do not expose the service over plain HTTP. For access from a phone on a trusted private network, configure a TLS certificate and key, then explicitly opt in:

```bash
purple-idiot-agents --repository . --host 0.0.0.0 --allow-remote \
  --ssl-certfile /path/to/cert.pem --ssl-keyfile /path/to/key.pem
```

Restrict the port with the host firewall and use a trusted private network. Do not port-forward this service to the public internet. The API requires a bearer token and rejects cross-origin API requests. The mobile browser is a control/monitoring surface; execution stays on the host PC.

## Connecting specialist coding workers

The current runtime adapter deliberately does not select an LLM provider or create five model clients. It accepts a host-supplied Purple Idiot `Agent` through an `AgentWorkerBackend` factory. This is a placeholder integration path, not yet a managed Codex app-server session. AWC-9 replaces this host-created-Agent boundary with supervised local Codex sessions while keeping the five engineering roles provider-neutral.

A host process can create one `WorkerRuntime` per specialist. Each process opens the same SQLite database, receives its own `WorkerSpec`, and uses the same repository/workspace roots:

```python
from idiot.ai import Agent
from idiot.agent_workstation import (
    AgentWorkerBackend, GitWorktreeManager, LocalCommandRunner,
    WorkerRuntime, WorkstationStore, build_workspace_tools,
)

store = WorkstationStore("~/.purpleidiot/agent-workstation/workstation.sqlite3")
worktrees = GitWorktreeManager(".", "~/.purpleidiot/agent-workspaces")
runner = LocalCommandRunner("~/.purpleidiot/agent-workspaces")

def make_agent(task, workspace_path, worker_id):
    # Supply the AIService configured for this worker/provider.
    ai_service = create_your_ai_service(worker_id)
    tools = build_workspace_tools(
        workspace_path, runner, worker_id=worker_id, task_id=task.task_id,
        capabilities=worker_capabilities[worker_id], store=store,
    )
    return Agent(
        name=worker_id,
        ai_service=ai_service,
        tools=tools,
        instructions="Work only inside the assigned task worktree.",
    )

runtime = WorkerRuntime(
    worker_spec, store, worktrees, AgentWorkerBackend(make_agent)
)
runtime.run_forever()
```

Run five independent host processes with the five role specifications. Configure each worker with only its required capabilities. The built-in file tools are scoped to that worker's task worktree. The run-check tool accepts only fixed allowlisted profiles; it does not expose a shell.

## Security boundaries

- A task's execution approval is required before the scheduler will assign it.
- Each assignment receives a separate Git worktree and a constrained `agent/<worker>/<task>` branch.
- The workstation does not merge or push to `main`.
- File tools reject paths outside the assigned worktree and block access to Git metadata.
- The process supervisor uses fixed command profiles, argument arrays, timeouts and bounded output. It is a policy boundary, **not** a complete OS sandbox.
- For code that is not trusted, run the workstation/worker process under a dedicated least-privilege OS account or a container/OS sandbox.
- Audit events are JSONL with a SHA-256 hash chain. This makes edits detectable, not impossible; protect and back up the host and audit file.
- Telemetry records resource/process metadata, not prompts, model outputs, environment variables or file contents.

## Current implementation boundary

The controller, persistent queue, approval gate, Git worktree manager, task-scoped file tools, optional `Agent` adapter, allowlisted command runner, FastAPI API, responsive Command Centre and separate telemetry dashboard are implemented on this feature branch. The five role definitions are pre-seeded; the actual worker processes become active only after the host supplies provider configuration and launches one runtime per role.
