import hashlib
import unittest

from idiot.eda import (
    DesignRef, ImpactPath, RevisionImpactEdge, RevisionImpactGraph,
    RevisionNodeRef,
)


class RevisionImpactGraphTests(unittest.TestCase):
    def node(self, kind, object_id, revision, domain="tacto.product", project="project-1"):
        return RevisionNodeRef(
            project_id=project,
            domain=domain,
            object_kind=kind,
            object_id=object_id,
            revision=revision,
            content_digest=hashlib.sha256(
                (kind + object_id + revision).encode("utf-8")
            ).hexdigest(),
        )

    def edge(self, edge_id, source, target, relationship="depends_on"):
        return RevisionImpactEdge(
            edge_id=edge_id,
            source=source,
            target=target,
            relationship=relationship,
            recorded_at="2026-12-09T00:00:00Z",
            rationale="Declared dependency for change-impact analysis",
        )

    def test_node_digest_binds_exact_revision_and_content(self):
        first = self.node("design", "board", "rev-1")
        second = self.node("design", "board", "rev-2")
        self.assertNotEqual(first.digest(), second.digest())
        self.assertEqual(first.identity[-1], "rev-1")

    def test_transitive_impact_is_breadth_first_and_path_bound(self):
        requirement = self.node("requirement", "req-1", "r1")
        design = self.node("design_object", "pcb", "d4")
        artifact = self.node("artifact", "gerber", "a8")
        job = self.node("job", "job-3", "j1")
        graph = RevisionImpactGraph()
        for node in (requirement, design, artifact, job):
            graph.register_node(node)
        graph.add_edge(self.edge("e1", requirement, design, "implements"))
        graph.add_edge(self.edge("e2", design, artifact, "generated_from"))
        graph.add_edge(self.edge("e3", artifact, job, "references"))

        impacts = graph.impact_closure(requirement)
        self.assertEqual([item.node for item in impacts], [design, artifact, job])
        self.assertEqual([item.depth for item in impacts], [1, 2, 3])
        self.assertEqual(impacts[-1].edge_ids, ("e1", "e2", "e3"))
        self.assertEqual(len(impacts[-1].as_dict()["edge_ids"]), 3)

    def test_cycles_do_not_loop_or_duplicate_impacts(self):
        a = self.node("design", "a", "1")
        b = self.node("design", "b", "1")
        c = self.node("artifact", "c", "1")
        graph = RevisionImpactGraph()
        for node in (a, b, c):
            graph.register_node(node)
        graph.add_edge(self.edge("ab", a, b))
        graph.add_edge(self.edge("bc", b, c))
        graph.add_edge(self.edge("ca", c, a))
        self.assertEqual([x.node for x in graph.impact_closure(a)], [b, c])

    def test_rejects_cross_project_and_cross_domain_edges(self):
        a = self.node("design", "a", "1")
        other_project = self.node("artifact", "b", "1", project="project-2")
        other_domain = self.node("artifact", "c", "1", domain="quenting.quantum")
        with self.assertRaisesRegex(ValueError, "same project"):
            self.edge("bad-project", a, other_project)
        with self.assertRaisesRegex(ValueError, "same domain"):
            self.edge("bad-domain", a, other_domain)

    def test_graph_requires_registered_exact_endpoints_and_unique_ids(self):
        a = self.node("design", "a", "1")
        b = self.node("artifact", "b", "1")
        graph = RevisionImpactGraph()
        graph.register_node(a)
        graph.register_node(b)
        graph.add_edge(self.edge("e1", a, b))
        with self.assertRaisesRegex(ValueError, "already registered"):
            graph.add_edge(self.edge("e1", a, b))
        changed_digest = RevisionNodeRef(
            project_id=b.project_id, domain=b.domain, object_kind=b.object_kind,
            object_id=b.object_id, revision=b.revision,
            content_digest="f" * 64,
        )
        with self.assertRaisesRegex(ValueError, "already registered"):
            graph.register_node(changed_digest)
        unregistered = self.node("artifact", "not-registered", "1")
        with self.assertRaises(KeyError):
            graph.add_edge(self.edge("e2", a, unregistered))

    def test_rejects_invalid_relationship_digest_and_schema(self):
        a = self.node("design", "a", "1")
        b = self.node("artifact", "b", "1")
        with self.assertRaisesRegex(ValueError, "relationship"):
            self.edge("bad", a, b, "approves")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            RevisionNodeRef("p", "d", "kind", "id", "r1", "bad")
        with self.assertRaisesRegex(ValueError, "schema"):
            RevisionNodeRef("p", "d", "kind", "id", "r1", schema_version="2.0")
        with self.assertRaisesRegex(ValueError, "same revision"):
            self.edge("self", a, a)


if __name__ == "__main__":
    unittest.main()
