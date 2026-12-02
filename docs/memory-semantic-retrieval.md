# M21 Semantic Memory Retrieval — Design Contract

Status: M21.1–M21.4 merged; M21.5 API and documentation review in progress.

## 1. Goal and compatibility

Add opt-in semantic retrieval for memory records while preserving the existing
`MemoryService.search(query, kind=None, limit=10)` behavior exactly. The existing
search remains deterministic, lexical substring matching and requires no embedding
provider. Semantic retrieval is an additional capability, not a replacement.

The implementation must remain dependency-free at runtime. Embeddings are supplied
only through the existing explicitly configured `EmbeddingService`.

## 2. Ownership and component boundaries

Introduce a memory-specific vector adapter that composes the existing
`VectorStore` protocol. It must not modify the core SQLite memory schema or make
`MemoryStore` depend on vector implementations.

The adapter receives a trusted `MemoryService` (the authoritative source of truth),
an `EmbeddingService`, and a vector store. It derives its isolation scope from both
`MemoryService.owner_id` and `MemoryService.namespace`. The derived scope must be
collision-resistant and must not expose either value in physical vector IDs.

The existing `NamespacedVectorStore` may be used internally, but a namespace alone
is insufficient: owner and namespace together define the memory security boundary.

## 3. Index record contract

Each active `MemoryEntry` is represented by exactly one vector record in M21.
Chunking is deliberately out of scope.

- Logical identity is the memory entry ID; physical identity is adapter-owned and
  deterministic within the derived owner+namespace scope.
- Vector text is the exact memory content used to produce the embedding.
- Metadata contains only the minimum fields needed for filtering and validation:
  memory ID, kind, created timestamp, and expiry timestamp (nullable).
- Owner and namespace are enforced by the adapter's physical scope, not caller-
  supplied metadata filters.
- Re-indexing the same memory ID replaces its prior vector record.
- An embedding model/provider change is not silently mixed with an existing vector
  collection. Dimension/model compatibility must be validated; a rebuild or
  separately scoped index is required when the embedding space changes.

## 4. Consistency and lifecycle

The memory store remains authoritative. Vector records are an auxiliary retrieval
index and may be stale after a process crash or external memory-store mutation.

Every semantic candidate must therefore be resolved against the authoritative
`MemoryService.get(memory_id)` before it is returned. Missing or expired entries
are discarded and their stale vector IDs are opportunistically deleted. The
returned content and metadata come from the current `MemoryEntry`, never from the
vector record.

Memory writes, replacements, forget, clear, and expiry purge must be reflected in
the index by explicit adapter operations. M21.2 will define the synchronization
boundary and failure behavior. No claim of cross-store atomicity is permitted:
memory persistence and vector indexing are separate stores. Index failures must
not silently roll back or corrupt the authoritative memory record; they must be
surfaced so callers can retry/rebuild.

A rebuild operation must be idempotently derive the index from the active memory
records in the bound service scope. It must not inspect or mutate other scopes.

## 5. Retrieval contract

M21 adds a separate semantic/hybrid retrieval entry point; it does not alter
`MemoryService.search`.

- Semantic retrieval embeds the query once and performs vector similarity search.
- Optional `kind` filtering is applied without weakening owner/namespace isolation.
- Candidates are revalidated against the memory store before returning.
- Empty memory returns an empty result without requiring a configured provider.
- A non-empty semantic query without a configured embedding provider raises the
  existing `ProviderNotConfiguredError`; it must not silently downgrade to lexical
  search.
- Hybrid retrieval combines lexical and semantic ranked lists using reciprocal-rank
  fusion (RRF), avoiding incomparable raw score scales. Ties are deterministic:
  fused score descending, then memory ID ascending.
- The existing lexical search remains available independently and unchanged.

The final public result type and exact method signature will be fixed in M21.3
after synchronization semantics are implemented and tested.

## 6. Failure and safety rules

- Dimension mismatch and provider contract violations fail explicitly.
- A vector record from another owner/namespace must never be returned.
- Stale, deleted, or expired memories must never be returned, even if their vectors
  remain in the index.
- Indexing is not a second source of truth and must not resurrect deleted memory.
- No autonomous memory creation, modification, or deletion occurs during retrieval;
  cleanup is limited to removing stale auxiliary vector records.
- No network provider is selected implicitly.

## 7. M21 acceptance tests

1. A paraphrased query retrieves a relevant memory through embeddings.
2. Exact lexical matches remain discoverable through the existing search API.
3. Hybrid retrieval merges lexical and semantic rankings deterministically.
4. Owner and namespace isolation hold when the backing vector store is shared.
5. Deleted, expired, replaced, and cleared memories are not returned.
6. A stale vector is cleaned up or ignored after authoritative lookup fails.
7. Missing embedding provider raises the documented configuration error for
   non-empty semantic retrieval.
8. Dimension/model incompatibility fails explicitly rather than mixing spaces.
9. SQLite vector persistence survives restart and returns only current memories.
10. Empty stores return empty results without unnecessary embedding calls.
11. Rebuild is idempotent and restricted to the bound service scope.
12. Existing `MemoryService.search` tests and behavior remain unchanged.

## 8. Delivery sequence

- M21.1 (this document): agree component boundaries, identity, consistency, and
  retrieval contracts.
- M21.2: implement the memory-vector adapter and explicit synchronization/rebuild.
- M21.3: implement semantic and hybrid retrieval with stable result contracts.
- M21.4: complete isolation, lifecycle, failure, and persistence tests.
- M21.5: document public API and verify CI across Python 3.9–3.13.


## 9. M21.2 implementation boundary

The initial `MemoryVectorIndex` adapter is implemented as an explicit
synchronization layer. It accepts a trusted `MemoryService`, an explicitly
configured `EmbeddingService`, and a `VectorStore`. It does not change the
behavior or signature of `MemoryService.search`.

The adapter provides:
- `sync(memory_id)` to upsert the current active entry, or remove its vector
  when the authoritative entry is missing or expired.
- `remember(content, **kwargs)` to persist first and then index. If indexing
  fails, the memory remains persisted and the exception is surfaced; callers
  can retry with `sync` or `rebuild`.
- `forget`, `clear`, and `purge_expired` to perform the authoritative
  memory operation and then remove vectors for the affected known entries.
- `rebuild()` to idempotently upsert all active entries in the bound scope.

Physical vector IDs and an internal metadata marker use a SHA-256 digest of
the trusted owner, namespace, and configured embedding identity. Raw owner and
namespace values are never written to vector IDs or index metadata. The
backing store is expected to support atomic batch upsert and delete operations.

The current `VectorStore` protocol has no scoped enumeration operation.
Consequently, rebuild upserts the authoritative active set but does not attempt
to discover and globally delete orphaned vector records. Such records remain
non-authoritative and must be rejected by semantic retrieval through a fresh
`MemoryService.get(memory_id)` check in M21.3. Likewise, synchronization is
explicit: direct writes made through `MemoryService` must be followed by
`MemoryVectorIndex.sync`, or repaired by `rebuild`.

## 10. M21.3 public retrieval API

`MemoryVectorIndex.semantic_search(query, kind=None, limit=10)` returns
`MemoryRetrievalResult` objects ordered by cosine similarity. Each result
contains the authoritative `MemoryEntry`, the similarity `score`, and the
same value as `semantic_score`.

`MemoryVectorIndex.hybrid_search(query, kind=None, limit=10, rrf_k=60)`
combines the existing lexical ranking with semantic ranking using reciprocal
rank fusion. The result exposes its fused `score`, optional `semantic_score`,
and one-based `lexical_rank` and `semantic_rank` values. Results are ordered
by fused score descending and then memory ID ascending.

Both methods preserve the lexical `MemoryService.search` API. Semantic
candidates are checked against the current memory entry, including owner,
namespace, kind, creation timestamp, and content. Missing or superseded
vectors are discarded and opportunistically deleted. The embedding provider
may be configured after constructing an empty index; an empty scope returns
without invoking it, while a non-empty semantic search without a configured
provider raises `ProviderNotConfiguredError`. Provider changes require a
new index so vectors from different embedding spaces cannot be mixed.

## 11. M21.4 reliability validation

M21.4 adds restart coverage using independent persistent SQLite memory and vector stores, retry/recovery after a transient vector upsert failure, idempotent rebuild repair, expiry cleanup, bound-scope clear behavior, and fail-closed validation when an embedding response returns a different number of vectors than requested. The authoritative memory store remains the source of truth; a failed vector write is repaired through explicit `sync` or `rebuild`.

## 12. M21.5 API and documentation review

The public API is exported from `idiot.ai`: `MemoryVectorIndex` and `MemoryRetrievalResult`. The public API guide documents provider setup, trusted owner/workspace scoping, explicit synchronization, recovery after indexing failures, semantic and hybrid retrieval, ranking fields, provider/model changes, and the exact-search limitations of the SQLite vector backend. Existing lexical `MemoryService.search()` remains unchanged and is documented separately from semantic retrieval.

