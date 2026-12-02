"""Explicit proposal, review, and commit workflow for agent memory.

This adapter composes existing memory retrieval, extraction, review, and durable
review-queue APIs. It never extracts or writes memory as a side effect of
Agent.run(); host applications must call propose(), decide(), and commit()
explicitly.
"""

from .memory_review import MemoryReviewService
from .memory_vector_index import MemoryVectorIndex


class AgentMemory:
    """Scoped agent-memory facade with explicit, review-gated writes.

    The supplied MemoryVectorIndex and review store must be bound to the same
    trusted owner/workspace. The host application remains responsible for
    authentication, authorization, source selection, reviewer identity, and
    sensitivity policy.
    """

    def __init__(
        self,
        memory_index,
        extraction_service,
        review_store,
        *,
        review_service=None,
    ):
        if not isinstance(memory_index, MemoryVectorIndex):
            raise TypeError("memory_index must be a MemoryVectorIndex")
        if not callable(getattr(extraction_service, "extract", None)):
            raise TypeError("extraction_service must implement extract()")
        if review_service is None:
            review_service = MemoryReviewService(
                intelligence=getattr(extraction_service, "intelligence", None)
            )
        if not isinstance(review_service, MemoryReviewService):
            raise TypeError("review_service must be a MemoryReviewService")
        for method in ("enqueue", "get", "decide", "commit"):
            if not callable(getattr(review_store, method, None)):
                raise TypeError("review_store must implement {}".format(method))

        memory = memory_index.memory_service
        if (
            getattr(review_store, "owner_id", None) != memory.owner_id
            or getattr(review_store, "namespace", None) != memory.namespace
        ):
            raise ValueError(
                "review store scope must match the memory index owner and namespace"
            )

        self.memory_index = memory_index
        self.memory_service = memory
        self.extraction_service = extraction_service
        self.review_service = review_service
        self.review_store = review_store

    def hybrid_search(self, query, *, kind=None, limit=10, rrf_k=60):
        """Delegate agent retrieval to the bound memory index."""
        return self.memory_index.hybrid_search(
            query, kind=kind, limit=limit, rrf_k=rrf_k
        )

    def propose(self, source_text, *, source_ref):
        """Extract and enqueue review proposals from explicitly supplied text.

        No conversation history is read implicitly. The caller chooses the
        exact source text and provenance reference. Candidates remain pending
        and are not written to the authoritative memory store.
        """
        if not isinstance(source_text, str) or not source_text.strip():
            raise ValueError("source_text must be a non-empty string")
        if not isinstance(source_ref, str) or not source_ref.strip():
            raise ValueError("source_ref must be a non-empty string")

        existing = self.memory_service.list(limit=1000000)
        extraction = self.extraction_service.extract(
            source_text, source_ref=source_ref, existing=existing
        )
        items = self.review_service.prepare(extraction)
        return tuple(self.review_store.enqueue(item) for item in items)

    def get_review(self, review_id):
        """Return a review record from this adapter's bound scope."""
        return self.review_store.get(review_id)

    def decide(
        self,
        review_id,
        *,
        action,
        reviewer,
        reason=None,
        override_review=False,
    ):
        """Record one explicit host-authorized review decision."""
        record = self.review_store.get(review_id)
        if record is None:
            raise KeyError("review item was not found in this scope")
        decision = self.review_service.decide(
            record.item,
            action=action,
            reviewer=reviewer,
            reason=reason,
            override_review=override_review,
        )
        return self.review_store.decide(review_id, decision)

    def commit(self, review_id, *, allow_personal=False, allow_sensitive=False):
        """Commit an approved review and synchronize its auxiliary vector.

        If vector synchronization fails, the authoritative memory and review
        remain committed. Retrying this method safely retries index.sync().
        """
        saved = self.review_store.commit(
            review_id,
            self.review_service,
            self.memory_service,
            allow_personal=allow_personal,
            allow_sensitive=allow_sensitive,
        )
        self.memory_index.sync(saved.id)
        return saved
