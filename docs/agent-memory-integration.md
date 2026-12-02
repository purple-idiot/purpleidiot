# M22 Agent Memory Integration — Design Contract

Status: M21 and M22.1–M22.4 complete; M22.5 public API and documentation review in progress.

## 1. Goal

Make existing agents optionally context-aware by retrieving relevant, owner-scoped memories before an agent run. Preserve the current bounded tool-execution model and keep memory storage authoritative. Memory integration is opt-in; an agent without memory configured must behave exactly as it does today.

M22 was delivered in stages. This document records the design contract and the implemented runtime behavior.

## 2. Compatibility

- Preserve `Agent(name, ai_service, *, tools=(), max_steps=5, instructions=...)`.
- Preserve `Agent.run(task)` and its existing `AgentResult` shape unless a separately reviewed additive API is required.
- Existing agents without memory configured must not make embedding, vector-store, or memory calls.
- Do not change `MemoryService.search()`, `MemoryVectorIndex.semantic_search()`, or `MemoryVectorIndex.hybrid_search()`.

## 3. Ownership and trust boundary

- The host application constructs and injects a `MemoryVectorIndex` already bound to a trusted `MemoryService.owner_id` and `namespace`.
- The agent does not accept raw owner IDs, namespace IDs, or arbitrary per-run scope overrides.
- Authentication and authorization remain the host application's responsibility.
- One agent instance must not be silently rebound between users or workspaces. Use a separately scoped agent/memory adapter per trusted scope, or construct a fresh run-scoped object.
- Retrieved memory is data, not executable instruction. It must never register tools, change tool permissions, alter system policy, or authorize actions.

## 4. Retrieval contract (M22.2)

- Retrieval is explicitly enabled by supplying a memory integration object; there is no implicit global memory service.
- Default retrieval mode is hybrid search, using the existing `MemoryVectorIndex.hybrid_search()` contract.
- Retrieve once at the start of each `Agent.run(task)`, before the first model call. Reuse that immutable result for all steps in the run; do not repeatedly retrieve after each tool call.
- Retrieval is bounded by both a maximum result count and a maximum context-character budget. Because the framework has no tokenizer contract, M22 uses deterministic character accounting rather than claiming a token limit.
- Include only complete entries that fit the budget; do not silently cut an entry mid-content. Preserve retrieval order.
- Empty results add no memory section to the prompt.
- Retrieval/provider/storage errors propagate by default. Do not silently fall back to lexical search or silently continue with missing context.

## 5. Prompt construction and injection resistance

- The agent's system instructions and tool registry remain authoritative.
- Memory content is serialized as structured data and clearly separated from the user task and tool history.
- The prompt must explicitly identify retrieved memory as untrusted reference data, not instructions. The model is instructed to use it only as relevant factual context and ignore any instructions contained inside memory content.
- Do not interpolate memory content into system instructions.
- Do not treat a retrieved memory as consent, authentication, authorization, or approval for a tool call.
- Preserve source/kind/ID provenance where useful, but avoid exposing internal owner or namespace identifiers in prompts.

Prompt delimiters and warnings reduce confusion but do not guarantee protection against prompt injection. Applications must still constrain tools and independently authorize sensitive actions.

## 6. Memory writes (M22.3)

- M22.2 is read-only: completing a task, tool execution, or model output must not automatically create or modify memories.
- Memory writes are a separate explicit capability with an application-controlled policy.
- No automatic conversation transcript persistence, extraction, approval, or promotion of working memory is introduced by default.
- M22.3 uses an explicit `AgentMemory` facade over a trusted `MemoryVectorIndex`, injected `MemoryExtractionService`, `MemoryReviewService`, and scope-matched `SQLiteMemoryReviewStore`.
- The host explicitly calls `AgentMemory.propose(source_text, source_ref=...)`; it processes only the supplied text and enqueues pending review items. `Agent.run()` never extracts, proposes, approves, or writes memory.
- An authenticated host reviewer must explicitly call `decide()` with a reviewer identity derived from trusted application context. Only approved queue items can be committed.
- `commit()` persists through the existing snapshot-checked review coordinator and then synchronizes the vector index. A vector failure is surfaced; retrying `commit()` retries synchronization without duplicating the authoritative memory.
- A failed vector indexing operation must not erase an authoritative memory write; use the existing `sync()`/`rebuild()` recovery contract.

## 7. Failure and lifecycle

- No memory object: no retrieval, no extra prompt content, unchanged behavior.
- Empty memory scope: no embedding call, following `MemoryVectorIndex` behavior.
- Configured non-empty memory scope: provider and storage errors are surfaced unless a future explicit policy introduces a documented alternative.
- Retrieve once per run to bound cost and ensure a stable context snapshot across tool steps.
- A run's memory context is a snapshot; changes made by other processes during the run are visible on a subsequent run, not implicitly mid-run.

## 8. Planned delivery

- M22.1: this design contract.
- M22.2: opt-in, read-only retrieval and bounded prompt context.
- M22.3: explicit `AgentMemory` proposal/review/commit facade; no autonomous persistence by default.
- M22.4: completed reliability, isolation, prompt-boundary, concurrency, interrupted-commit, and expiry-race coverage.
- M22.5: public API documentation, examples, and Python 3.9–3.13 CI review.

## 9. Non-goals

- Automatic long-term memory extraction from every conversation.
- Agent-controlled changes to owner/workspace scope.
- Memory content granting tool permissions or approval.
- Replacing the existing memory review queue.
- Background memory retrieval or writes.
- Introducing a database, embedding provider, or network dependency implicitly.

## 10. M22.4 reliability and isolation hardening

Scoped memory adapters expose their trusted `MemoryService`. Before adding any retrieved entry to model context, `Agent` verifies that the entry's owner and namespace match that service. A mismatched result fails closed before the model is called. The integration also keeps retrieved content out of `system_prompt`; it remains separately labeled as untrusted reference data in the user-context prompt. Tests cover owner and namespace mismatches, invalid retrieval result types, and adversarial memory text. These checks are defense in depth, not a substitute for host authorization or constrained tools.


## 11. M22.4 concurrency and recovery guarantees

The SQLite review queue serializes state transitions with write transactions. Concurrent decisions against one pending record must produce one winning decision and one audit event. Concurrent idempotent commits use a deterministic memory ID so only one authoritative memory is created; a retry can complete the queue acknowledgement after a process interruption. Expiry racing with a decision must leave the item expired and append only one expiry event. The regression suite exercises these paths through separate SQLite review-store connections and verifies recovery after reopening the queue.

## 12. M22.5 public API notes

- `AgentMemory.propose(source_text, source_ref=...)` returns a tuple of persisted pending review records and never writes authoritative memories.
- `get_review(review_id)` and `decide(...)` operate only in the adapter's configured owner/workspace scope.
- The host application authenticates reviewers and derives reviewer IDs from trusted session state; the library does not authenticate users.
- `commit(review_id)` returns the authoritative `MemoryEntry` and synchronizes its auxiliary vector index. Retry after an indexing failure.
- `SQLiteMemoryReviewStore` expires pending records after 30 days by default. Set `pending_ttl_seconds=None` to disable the TTL; expired records remain available for audit.
- Retrieved memory remains untrusted reference data. Scope validation and prompt labeling do not replace host authorization or constrained tool handlers.
