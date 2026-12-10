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

    def test_factory_accepts_natural_language_objective(self):
        objective = "I want to design a phone that has gaming and AI capabilities."

        item = quenting.case(objective)

        self.assertEqual(item.objective, objective)
        self.assertEqual(item.status, "draft")
        self.assertEqual(item.requirements, [])

    def test_discovery_starts_with_objective_when_none_is_provided(self):
        item = quenting.case()

        questions = item.discovery_questions()

        self.assertEqual(len(questions), 1)
        self.assertEqual(questions[0]["id"], "objective")

    def test_discovery_returns_device_agnostic_prompts_after_objective(self):
        item = quenting.case("Design a phone with gaming and AI capabilities.")

        questions = item.discovery_questions()

        self.assertEqual(
            [question["id"] for question in questions],
            [
                "users_and_context",
                "capabilities",
                "measurable_outcomes",
                "constraints",
                "verification",
            ],
        )
        self.assertEqual(item.requirements, [])
        self.assertEqual(item.constraints, [])
        self.assertEqual(item.acceptance_criteria, [])

    def test_factory_rejects_non_string_objectives(self):
        with self.assertRaises(TypeError):
            quenting.case({"objective": "not a string"})

    def test_each_case_has_independent_identity_and_collections(self):
        first = quenting.case()
        second = quenting.case()

        self.assertNotEqual(first.case_id, second.case_id)
        first.requirements.append({"id": "REQ-001", "target": "example"})
        self.assertEqual(second.requirements, [])

    def test_case_serialization_preserves_only_declared_content(self):
        item = quenting.case("Two-qubit processor")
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
