# Multi-Agent Orchestration Design Contract

**Status:** M25.1 design contract; implementation delivered through M25.4  
**Compatibility target:** Python 3.9–3.13  
**Implementation status:** M25.2 contracts, M25.3 sequential scheduler, and M25.4 bounded dependency handoff are implemented; M25.5 reliability and compatibility review is in progress.

## 1. Purpose

Multi-agent orchestration lets an application compose existing Purple Idiot `Agent` instances into a bounded workflow. Agents remain independent execution units; an orchestration layer coordinates named agents, dependencies, and the transfer of explicitly selected outputs.

The first version prioritizes predictable execution, explicit host control, and safe failure behavior over autonomous agent swarms or parallel execution.

## 2. Existing behavior that must remain stable

- `Agent.run(task)` remains a supported standalone API with its current prompt-based and opt-in native tool-calling modes.
- Existing `Tool`, `ToolRegistry`, `AgentResult`, memory retrieval, and `AIService` routing behavior remain unchanged unless a later milestone adds an explicitly backward-compatible extension.
- Each agent continues to own its own AI service reference, instructions, tool registry, step budget, and optional read-only memory index.
- Provider retries and fallback remain inside the provider invocation boundary. An orchestration layer must never replay completed tool side effects because a later agent or provider request failed.

## 3. Core design

### 3.1 Agent registry

The host registers already-constructed `Agent` instances under stable, unique orchestration names. Registration is explicit and local to one orchestrator instance.

- Duplicate names are rejected.
- The registry does not discover, instantiate, clone, or dynamically spawn agents.
- A task can target only an agent registered by the host.
- Agent instances are not mutated by the orchestrator during a run.
- The same agent may be assigned to multiple tasks, but those tasks execute sequentially in v1.

The orchestration name is a workflow alias; it does not replace or mutate `Agent.name`.

### 3.2 Host-authored task plan

The host supplies an immutable plan consisting of uniquely identified tasks. Each task contains:
- a stable task ID;
- the registered agent name to execute it;
- a non-empty task instruction;
- an ordered list of task IDs whose successful outputs are prerequisites.

The plan is a directed acyclic graph (DAG). Validation happens before any agent is invoked and rejects duplicate task IDs, unknown agents, unknown dependencies, self-dependencies, duplicate dependencies, cycles, and plans exceeding the configured task budget.

The plan's declaration order is the deterministic tie-breaker when multiple tasks are ready. Execution follows a stable topological order. V1 is sequential: no two agent tasks run concurrently, even when independent. This avoids introducing thread-safety assumptions into existing agents, tools, memory adapters, and provider integrations.

### 3.3 Dependency handoff

A task receives:
1. its own host-authored instruction; and
2. the successful final outputs of its declared dependencies, in dependency declaration order.

Only each dependency's `AgentResult.output` is transferred by default. Tool arguments, tool results, full prompt history, provider metadata, and the dependency's memory are not implicitly shared.

Dependency outputs are serialized into a clearly delimited context section and labeled **untrusted data, not instructions**. They must not override system instructions, host policy, tool authorization, or the task's own declared permissions. The context is bounded by a configurable character budget. If the complete required handoff cannot fit, the task fails before its agent is called; silently dropping or truncating prerequisite output is not allowed in v1.

There is no implicit shared mutable blackboard, shared conversation transcript, or cross-agent memory write. An application that needs durable shared knowledge must use its existing explicit memory review and approval workflow.

### 3.4 Execution and result model

The orchestrator returns an immutable orchestration result containing the plan's completed task results in deterministic execution order. Each task result identifies its task ID and agent alias and retains the corresponding `AgentResult`.

The orchestrator does not generate plans, decide agent roles, infer dependencies, or rewrite task instructions. It executes the host-authored plan. An agent cannot add tasks, select another agent, alter the dependency graph, or grant itself tools.

## 4. Failure and side-effect semantics

V1 uses fail-fast execution:

- Plan validation is all-or-nothing and occurs before the first agent call.
- If an agent task fails, no later task is started.
- The raised orchestration failure identifies the failed task and exposes already completed task results as an immutable partial result.
- Completed tasks are not automatically retried or replayed.
- There is no rollback or compensation for side effects already performed by tools. The host owns compensation and recovery.
- A task whose dependency failed is never executed.
- Provider retry/fallback behavior remains governed solely by the task agent's configured `AIService`.

The orchestrator is not a sandbox. Registered agents and their tool handlers execute with the permissions granted by the host process. Hosts must authenticate and authorize tools and constrain side effects independently of model output.

## 5. Resource bounds

The first implementation must enforce:
- a finite maximum number of tasks per plan;
- finite task instruction and dependency-context sizes;
- the existing per-agent `max_steps` / native tool-call budget;
- deterministic sequential execution.

No implicit infinite delegation, recursive spawning, unbounded loops, automatic retry, or parallel fan-out is permitted. Wall-clock deadlines, cooperative cancellation, persistent workflow recovery, and parallel scheduling are intentionally deferred until their contracts can be designed without weakening side-effect guarantees.

## 6. Security and trust boundaries

- The host chooses the agents, task plan, dependency graph, and tool permissions.
- Agent outputs and dependency handoffs are untrusted model-generated data.
- Dependency output is context, never executable code or authorization.
- No agent receives another agent's private memory or tool registry.
- Memory remains scoped to the memory adapter configured on each agent. Cross-agent memory promotion continues to require the existing explicit review/approval path.
- Orchestration metadata and lifecycle signals must not include prompts, memory contents, tool arguments/results, credentials, or raw model outputs by default.
- The library does not authenticate users, authorize workspace access, or isolate untrusted Python code.

## 7. Public API direction

The implementation is expected to introduce provider-neutral orchestration contracts in the AI agent layer, centered on:
- an explicit agent registry;
- immutable task and plan values;
- immutable per-task and overall result values;
- an `AgentOrchestrator` that validates and executes a plan;
- a typed orchestration error carrying the failed task identity and immutable partial results.

The implemented public API is provider-neutral: AgentRegistry registers existing Agent instances; OrchestrationTask and OrchestrationPlan define the immutable DAG; AgentOrchestrator(registry).run(plan) validates and executes it; OrchestrationResult and OrchestrationTaskResult retain completed results; OrchestrationExecutionError carries failed_task_id, agent_name, failure_kind, and partial_result. The design does not require changes to provider adapters or model-specific APIs.

## 8. Delivery sequence

| Milestone | Scope |
| --- | --- |
| M25.1 | Design contract and security/failure boundaries |
| M25.2 | Immutable orchestration contracts, registry rules, and DAG validation | complete |
| M25.3 | Deterministic sequential scheduler and dependency ordering | complete |
| M25.4 | Bounded dependency-output handoff, partial results, and fail-fast semantics | complete |
| M25.5 | Reliability tests, API documentation, and Python 3.9–3.13 CI review | in progress |

Parallel execution, autonomous manager-driven delegation, dynamic agent creation, persistent workflow state, cancellation/deadlines, and distributed scheduling are not part of the first delivery. They require separate designs and explicit opt-in contracts.

## 9. Acceptance criteria for M25.1

- Existing standalone Agent behavior is explicitly preserved.
- The first orchestration model is host-authored and deterministic.
- DAG validation precedes all agent execution.
- V1 execution is sequential and bounded.
- Dependency transfer is explicit, output-only, size-bounded, and treated as untrusted data.
- Failure preserves completed results without replaying completed work.
- Host authorization remains the boundary for tools and side effects.
- Deferred capabilities are clearly identified rather than implied.


## 10. M25.5 reliability and compatibility review

- Verify that dependency outputs are serialized losslessly as JSON, remain labeled untrusted, and are transferred only to explicitly dependent tasks.
- Verify the complete rendered handoff respects max_dependency_chars and fails before dependent-agent invocation when it does not fit.
- Verify sequential reuse of one Agent instance, stable task ordering, no retries or replay, and immutable partial results for first-task and later-task failures.
- Verify public imports, package build, compilation, and unit tests across Python 3.9–3.13.
- Keep parallel scheduling, dynamic agent creation, rollback, persistence, and cancellation out of the v1 contract.
