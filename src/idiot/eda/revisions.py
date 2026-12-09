"""Immutable revision identity and explicit change-impact graph contracts.

The graph records declared dependency relationships only. A graph traversal returns
impact candidates; it does not decide whether an artifact is stale, a requirement
is met, or a design is technically valid. Hosts own durable persistence and domain
applications own the meaning and confirmation of change effects.
"""
from dataclasses import dataclass, field
from typing import Tuple

from .contracts import _canonical_digest, _json_mapping, _text


REVISION_GRAPH_SCHEMA_VERSION = "1.0"
_IMPACT_RELATIONSHIPS = frozenset((
    "depends_on", "derived_from", "implements", "generated_from",
    "verifies", "references", "constrains",
))
_SHA256 = frozenset("0123456789abcdef")


def _optional_digest(value, label):
    if value == "":
        return ""
    if (
        not isinstance(value, str)
        or len(value) != 64
        or any(character not in _SHA256 for character in value)
    ):
        raise ValueError("{} must be empty or a lowercase SHA-256 digest".format(label))
    return value


@dataclass(frozen=True)
class RevisionNodeRef:
    """Opaque identity for one object at one immutable revision."""

    project_id: str
    domain: str
    object_kind: str
    object_id: str
    revision: str
    content_digest: str = ""
    schema_version: str = REVISION_GRAPH_SCHEMA_VERSION

    def __post_init__(self):
        for name in ("project_id", "domain", "object_kind", "object_id", "revision"):
            object.__setattr__(self, name, _text(getattr(self, name), name))
        if self.schema_version != REVISION_GRAPH_SCHEMA_VERSION:
            raise ValueError("unsupported revision graph schema version")
        object.__setattr__(
            self, "content_digest", _optional_digest(self.content_digest, "content_digest")
        )

    def as_dict(self):
        return {
            "schema_version": self.schema_version,
            "project_id": self.project_id,
            "domain": self.domain,
            "object_kind": self.object_kind,
            "object_id": self.object_id,
            "revision": self.revision,
            "content_digest": self.content_digest,
        }

    def digest(self):
        return _canonical_digest(self.as_dict())

    @property
    def identity(self):
        return (
            self.project_id, self.domain, self.object_kind,
            self.object_id, self.revision,
        )


@dataclass(frozen=True)
class RevisionImpactEdge:
    """Declared dependency: target is potentially affected when source changes."""

    edge_id: str
    source: RevisionNodeRef
    target: RevisionNodeRef
    relationship: str
    recorded_at: str
    rationale: str = ""
    metadata: dict = field(default_factory=dict)
    schema_version: str = REVISION_GRAPH_SCHEMA_VERSION

    def __post_init__(self):
        object.__setattr__(self, "edge_id", _text(self.edge_id, "edge_id"))
        object.__setattr__(self, "recorded_at", _text(self.recorded_at, "recorded_at"))
        if not isinstance(self.source, RevisionNodeRef):
            raise TypeError("source must be a RevisionNodeRef")
        if not isinstance(self.target, RevisionNodeRef):
            raise TypeError("target must be a RevisionNodeRef")
        if self.source.identity == self.target.identity:
            raise ValueError("impact edge cannot reference the same revision at both ends")
        if self.source.project_id != self.target.project_id:
            raise ValueError("impact edge endpoints must belong to the same project")
        if self.source.domain != self.target.domain:
            raise ValueError("impact edge endpoints must belong to the same domain")
        if self.schema_version != REVISION_GRAPH_SCHEMA_VERSION:
            raise ValueError("unsupported revision graph schema version")
        if self.relationship not in _IMPACT_RELATIONSHIPS:
            raise ValueError("unsupported impact relationship")
        rationale = self.rationale.strip() if isinstance(self.rationale, str) else None
        if rationale is None:
            raise TypeError("rationale must be a string")
        object.__setattr__(self, "rationale", rationale)
        object.__setattr__(self, "metadata", _json_mapping(self.metadata, "metadata"))

    def as_dict(self):
        return {
            "schema_version": self.schema_version,
            "edge_id": self.edge_id,
            "source": self.source.as_dict(),
            "target": self.target.as_dict(),
            "relationship": self.relationship,
            "recorded_at": self.recorded_at,
            "rationale": self.rationale,
            "metadata": self.metadata,
        }

    def digest(self):
        return _canonical_digest(self.as_dict())


@dataclass(frozen=True)
class ImpactPath:
    """One reachable impact candidate and the declared edge path to it."""

    node: RevisionNodeRef
    edge_ids: Tuple[str, ...]
    depth: int

    def __post_init__(self):
        if not isinstance(self.node, RevisionNodeRef):
            raise TypeError("node must be a RevisionNodeRef")
        edge_ids = tuple(_text(item, "edge_id") for item in self.edge_ids)
        if not edge_ids:
            raise ValueError("impact path must contain at least one edge")
        if isinstance(self.depth, bool) or not isinstance(self.depth, int) or self.depth < 1:
            raise ValueError("depth must be a positive integer")
        if self.depth != len(edge_ids):
            raise ValueError("depth must equal the number of path edges")
        object.__setattr__(self, "edge_ids", edge_ids)

    def as_dict(self):
        return {
            "node": self.node.as_dict(),
            "edge_ids": list(self.edge_ids),
            "depth": self.depth,
        }


class RevisionImpactGraph:
    """Append-only in-memory graph; production persistence belongs to hosts."""

    def __init__(self):
        self._nodes = {}
        self._edges = {}
        self._outgoing = {}

    def register_node(self, node):
        if not isinstance(node, RevisionNodeRef):
            raise TypeError("node must be a RevisionNodeRef")
        if node.identity in self._nodes:
            raise ValueError("revision node identity is already registered")
        self._nodes[node.identity] = node
        self._outgoing[node.identity] = []
        return node

    def get_node(self, node):
        if not isinstance(node, RevisionNodeRef):
            raise TypeError("node must be a RevisionNodeRef")
        return self._nodes[node.identity]

    def add_edge(self, edge):
        if not isinstance(edge, RevisionImpactEdge):
            raise TypeError("edge must be a RevisionImpactEdge")
        if edge.edge_id in self._edges:
            raise ValueError("edge_id is already registered")
        source = self.get_node(edge.source)
        target = self.get_node(edge.target)
        if source != edge.source or target != edge.target:
            raise ValueError("edge endpoints must match registered immutable node references")
        self._edges[edge.edge_id] = edge
        self._outgoing[edge.source.identity].append(edge.edge_id)
        return edge

    def get_edge(self, edge_id):
        edge_id = _text(edge_id, "edge_id")
        return self._edges[edge_id]

    def list_edges_from(self, node):
        registered = self.get_node(node)
        return tuple(self._edges[edge_id] for edge_id in self._outgoing[registered.identity])

    def impact_closure(self, changed_node):
        """Return transitive downstream impact candidates in breadth-first order."""
        start = self.get_node(changed_node)
        queue = [(start.identity, ())]
        visited = {start.identity}
        results = []
        cursor = 0
        while cursor < len(queue):
            identity, path = queue[cursor]
            cursor += 1
            for edge_id in self._outgoing[identity]:
                edge = self._edges[edge_id]
                target_identity = edge.target.identity
                if target_identity in visited:
                    continue
                visited.add(target_identity)
                next_path = path + (edge_id,)
                results.append(ImpactPath(
                    node=self._nodes[target_identity],
                    edge_ids=next_path,
                    depth=len(next_path),
                ))
                queue.append((target_identity, next_path))
        return tuple(results)


__all__ = [
    "REVISION_GRAPH_SCHEMA_VERSION",
    "RevisionNodeRef",
    "RevisionImpactEdge",
    "ImpactPath",
    "RevisionImpactGraph",
]
