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

    def test_discovery_answers_are_captured_without_creating_requirements(self):
        item = quenting.case()

        item.answer_discovery_question(
            "objective",
            "Design a two-qubit superconducting transmon chip.",
        )
        item.answer_discovery_question(
            "users_and_context",
            "Research and engineering teams.",
        )
        item.answer_discovery_question(
            "users_and_context",
            "Laboratory researchers and chip designers.",
        )

        self.assertEqual(
            item.objective,
            "Design a two-qubit superconducting transmon chip.",
        )
        self.assertEqual(len(item.discovery_answers), 3)
        self.assertLess(
            item.discovery_answers[1]["revision"],
            item.discovery_answers[2]["revision"],
        )
        self.assertEqual(item.requirements, [])
        self.assertEqual(item.constraints, [])
        self.assertEqual(item.acceptance_criteria, [])

    def test_unknown_or_empty_discovery_answers_are_rejected(self):
        item = quenting.case("Design a quantum chip.")

        with self.assertRaises(KeyError):
            item.answer_discovery_question("not-a-question", "Answer")

        with self.assertRaises(ValueError):
            item.answer_discovery_question("capabilities", "   ")

        with self.assertRaises(ValueError):
            item.answer_discovery_question("capabilities", "Answer", actor=" ")

    def test_case_serialization_includes_discovery_answer_history(self):
        item = quenting.case("Design a quantum chip.")
        item.answer_discovery_question("capabilities", "Two-qubit control.")

        payload = item.as_dict()

        self.assertEqual(payload["revision"], 2)
        self.assertEqual(
            payload["discovery_answers"][0]["answer"], "Two-qubit control."
        )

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
