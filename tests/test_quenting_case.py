import unittest

from idiot import quenting


class EngineeringCaseTests(unittest.TestCase):
    def test_public_factory_creates_empty_draft_case(self):
        item = quenting.case()

        self.assertIsInstance(item, quenting.Case)
        self.assertEqual(item.status, "draft")
        self.assertEqual(item.objective, "")
        self.assertEqual(item.requirements, [])
        self.assertEqual(item.constraints, [])
        self.assertEqual(item.acceptance_criteria, [])

    def test_each_case_has_independent_identity_and_collections(self):
        first = quenting.case()
        second = quenting.case()

        self.assertNotEqual(first.case_id, second.case_id)
        first.requirements.append({"id": "REQ-001", "target": "example"})
        self.assertEqual(second.requirements, [])

    def test_case_serialization_preserves_only_declared_content(self):
        item = quenting.case()
        item.objective = "Two-qubit processor"
        item.requirements.append({"id": "REQ-001", "target": "2 qubits"})

        payload = item.as_dict()

        self.assertEqual(payload["objective"], "Two-qubit processor")
        self.assertEqual(payload["requirements"], [
            {"id": "REQ-001", "target": "2 qubits"}
        ])
        self.assertEqual(payload["status"], "draft")
        self.assertEqual(payload["constraints"], [])
        self.assertEqual(payload["acceptance_criteria"], [])


if __name__ == "__main__":
    unittest.main()
