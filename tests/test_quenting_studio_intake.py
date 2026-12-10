import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from idiot.studio.server import create_app


class QuentingStudioIntakeApiTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary_directory.name) / "studio"
        self.client = TestClient(create_app(self.root))
        created = self.client.post("/api/quenting/projects", json={
            "name": "Two-qubit transmon reference",
            "workspace_type": "layout",
        })
        self.assertEqual(created.status_code, 200, created.text)
        self.project_id = created.json()["project_id"]
        activated = self.client.post(
            "/api/quenting/projects/{}/activate".format(self.project_id)
        )
        self.assertEqual(activated.status_code, 200, activated.text)

    def tearDown(self):
        self.client.close()
        self.temporary_directory.cleanup()

    def test_project_scoped_intake_to_approved_requirements_and_restart(self):
        profiles = self.client.get("/api/quenting/reference-design-profiles")
        self.assertEqual(profiles.status_code, 200)
        self.assertEqual(
            profiles.json()["profiles"][0]["profile_id"],
            "two_qubit_transmon_reference",
        )

        created = self.client.post(
            "/api/quenting/projects/{}/engineering-cases".format(self.project_id),
            json={"objective": "Design a two-qubit superconducting transmon chip."},
        )
        self.assertEqual(created.status_code, 200, created.text)
        case_snapshot = created.json()
        self.assertEqual(len(case_snapshot["discovery_questions"]), 5)
        original_case_artifact_id = case_snapshot["artifact_id"]

        answered = self.client.post(
            "/api/quenting/projects/{}/engineering-cases/{}/answers".format(
                self.project_id, original_case_artifact_id
            ),
            json={
                "question_id": "users_and_context",
                "answer": "Laboratory researchers and quantum engineers.",
            },
        )
        self.assertEqual(answered.status_code, 200, answered.text)
        case_snapshot = answered.json()
        self.assertEqual(case_snapshot["revision"], 2)
        self.assertEqual(
            case_snapshot["parent_artifact_id"], original_case_artifact_id
        )
        self.assertEqual(len(case_snapshot["document"]["discovery_answers"]), 1)

        created_proposal = self.client.post(
            "/api/quenting/projects/{}/engineering-cases/{}/proposals".format(
                self.project_id, case_snapshot["artifact_id"]
            ),
            json={"profile_id": "two_qubit_transmon_reference"},
        )
        self.assertEqual(created_proposal.status_code, 200, created_proposal.text)
        proposal = created_proposal.json()
        self.assertEqual(proposal["document"]["status"], "draft")
        self.assertEqual(
            [item["decision"] for item in proposal["document"]["requirements"]],
            ["pending"] * 5,
        )

        named = self.client.patch(
            "/api/quenting/projects/{}/engineering-proposals/{}/name".format(
                self.project_id, proposal["artifact_id"]
            ),
            json={"name": "Northstar Q2"},
        )
        self.assertEqual(named.status_code, 200, named.text)
        proposal = named.json()
        self.assertEqual(proposal["document"]["design_name"], "Northstar Q2")

        for requirement in proposal["document"]["requirements"]:
            decided = self.client.post(
                "/api/quenting/projects/{}/engineering-proposals/{}/decisions".format(
                    self.project_id, proposal["artifact_id"]
                ),
                json={
                    "requirement_id": requirement["requirement_id"],
                    "decision": "accepted",
                    "actor": "product_director",
                },
            )
            self.assertEqual(decided.status_code, 200, decided.text)
            proposal = decided.json()

        self.assertEqual(proposal["document"]["status"], "approved")
        self.assertEqual(
            len(proposal["approved_specification"]["accepted_requirements"]), 5
        )
        self.assertEqual(
            len(proposal["approved_specification"]["specification_digest"]), 64
        )

        missing_mode = self.client.post(
            "/api/quenting/projects/{}/engineering-proposals/{}/chip-specification".format(
                self.project_id, proposal["artifact_id"]
            ),
            json={},
        )
        self.assertEqual(missing_mode.status_code, 400)

        unsupported_mode = self.client.post(
            "/api/quenting/projects/{}/engineering-proposals/{}/chip-specification".format(
                self.project_id, proposal["artifact_id"]
            ),
            json={"parameter_source": "user_supplied"},
        )
        self.assertEqual(unsupported_mode.status_code, 400)

        generated_specification = self.client.post(
            "/api/quenting/projects/{}/engineering-proposals/{}/chip-specification".format(
                self.project_id, proposal["artifact_id"]
            ),
            json={"parameter_source": "synthetic_reference"},
        )
        self.assertEqual(
            generated_specification.status_code, 200, generated_specification.text
        )
        chip_specification = generated_specification.json()
        repeated_generation = self.client.post(
            "/api/quenting/projects/{}/engineering-proposals/{}/chip-specification".format(
                self.project_id, proposal["artifact_id"]
            ),
            json={"parameter_source": "synthetic_reference"},
        )
        self.assertEqual(repeated_generation.status_code, 200)
        self.assertEqual(
            repeated_generation.json()["artifact_id"],
            chip_specification["artifact_id"],
        )
        self.assertEqual(chip_specification["record_type"], "chip_specification")
        self.assertEqual(chip_specification["document"]["name"], "Northstar Q2")
        self.assertEqual(chip_specification["parameter_source"], "synthetic_reference")
        self.assertEqual(
            chip_specification["parent_artifact_id"], proposal["artifact_id"]
        )
        self.assertEqual(
            chip_specification["document"]["process_assumptions"]["pdk_status"],
            "not_selected",
        )

        listed_specs = self.client.get(
            "/api/quenting/projects/{}/chip-specifications".format(self.project_id)
        )
        self.assertEqual(listed_specs.status_code, 200)
        self.assertEqual(len(listed_specs.json()["chip_specifications"]), 1)
        self.assertEqual(
            listed_specs.json()["chip_specifications"][0]["specification_digest"],
            chip_specification["specification_digest"],
        )

        generated_layout = self.client.post(
            "/api/quenting/projects/{}/chip-specifications/{}/physical-layout".format(
                self.project_id, chip_specification["artifact_id"]
            )
        )
        self.assertEqual(generated_layout.status_code, 200, generated_layout.text)
        layout = generated_layout.json()
        self.assertEqual(layout["record_type"], "physical_layout")
        self.assertTrue(layout["validation_report"]["passed"])
        self.assertTrue(layout["svg"].startswith("<svg"))
        self.assertIn(
            "No process design rules or PDK layer map were evaluated.",
            layout["validation_report"]["warnings"],
        )
        repeated_layout = self.client.post(
            "/api/quenting/projects/{}/chip-specifications/{}/physical-layout".format(
                self.project_id, chip_specification["artifact_id"]
            )
        )
        self.assertEqual(repeated_layout.status_code, 200)
        self.assertEqual(repeated_layout.json()["artifact_id"], layout["artifact_id"])

        listed_layouts = self.client.get(
            "/api/quenting/projects/{}/physical-layouts".format(self.project_id)
        )
        self.assertEqual(listed_layouts.status_code, 200)
        self.assertEqual(len(listed_layouts.json()["physical_layouts"]), 1)
        self.assertEqual(
            listed_layouts.json()["physical_layouts"][0]["layout_digest"],
            layout["layout_digest"],
        )

        listed_cases = self.client.get(
            "/api/quenting/projects/{}/engineering-cases".format(self.project_id)
        )
        self.assertEqual(listed_cases.status_code, 200)
        self.assertEqual(len(listed_cases.json()["cases"]), 1)
        self.assertEqual(listed_cases.json()["cases"][0]["revision"], 2)

        listed_proposals = self.client.get(
            "/api/quenting/projects/{}/engineering-proposals".format(self.project_id)
        )
        self.assertEqual(listed_proposals.status_code, 200)
        self.assertEqual(len(listed_proposals.json()["proposals"]), 1)
        self.assertEqual(
            listed_proposals.json()["proposals"][0]["document"]["status"],
            "approved",
        )

        artifacts = self.client.get(
            "/api/quenting/projects/{}/results".format(self.project_id)
        ).json()["artifacts"]
        self.assertTrue(any(item["artifact_type"] == "engineering_case" for item in artifacts))
        self.assertTrue(any(item["artifact_type"] == "design_proposal" for item in artifacts))
        self.assertTrue(all(item["classification"] == "engineering_record"
                            for item in artifacts))

        self.client.close()
        self.client = TestClient(create_app(self.root))
        reopened = self.client.get(
            "/api/quenting/projects/{}/engineering-proposals".format(self.project_id)
        )
        self.assertEqual(reopened.status_code, 200)
        self.assertEqual(
            reopened.json()["proposals"][0]["approved_specification"]["design_name"],
            "Northstar Q2",
        )

        reopened_specs = self.client.get(
            "/api/quenting/projects/{}/chip-specifications".format(self.project_id)
        )
        self.assertEqual(reopened_specs.status_code, 200)
        self.assertEqual(
            reopened_specs.json()["chip_specifications"][0]["specification_digest"],
            chip_specification["specification_digest"],
        )

        reopened_layouts = self.client.get(
            "/api/quenting/projects/{}/physical-layouts".format(self.project_id)
        )
        self.assertEqual(reopened_layouts.status_code, 200)
        self.assertEqual(
            reopened_layouts.json()["physical_layouts"][0]["layout_digest"],
            layout["layout_digest"],
        )

    def test_design_intake_page_and_script_are_served(self):
        page = self.client.get("/quenting/design-intake")
        self.assertEqual(page.status_code, 200)
        self.assertIn("Design intake", page.text)
        self.assertIn("No default", page.text)
        self.assertIn("illustrative values only", page.text)
        self.assertIn("approve-synthetic-values", page.text)
        self.assertIn("physical-layout-frame", page.text)
        self.assertIn("Compile structural layout", script.text)

        script = self.client.get("/static/quenting-design-intake.js")
        self.assertEqual(script.status_code, 200)
        self.assertIn("Yes — accept", script.text)
        self.assertIn("No — reject", script.text)

    def test_cross_project_artifact_use_and_unknown_profile_are_rejected(self):
        case_snapshot = self.client.post(
            "/api/quenting/projects/{}/engineering-cases".format(self.project_id),
            json={"objective": "Design a quantum chip."},
        ).json()
        other_project = self.client.post(
            "/api/quenting/projects", json={"name": "Other project"}
        ).json()

        cross_project = self.client.post(
            "/api/quenting/projects/{}/engineering-cases/{}/proposals".format(
                other_project["project_id"], case_snapshot["artifact_id"]
            ),
            json={"profile_id": "two_qubit_transmon_reference"},
        )
        self.assertEqual(cross_project.status_code, 400)
        self.assertIn("does not belong", cross_project.json()["detail"]["message"])

        unknown_profile = self.client.post(
            "/api/quenting/projects/{}/engineering-cases/{}/proposals".format(
                self.project_id, case_snapshot["artifact_id"]
            ),
            json={"profile_id": "unknown"},
        )
        self.assertEqual(unknown_profile.status_code, 400)

    def test_stale_proposal_snapshot_cannot_create_a_divergent_revision(self):
        case_snapshot = self.client.post(
            "/api/quenting/projects/{}/engineering-cases".format(self.project_id),
            json={"objective": "Design a quantum chip."},
        ).json()
        proposal = self.client.post(
            "/api/quenting/projects/{}/engineering-cases/{}/proposals".format(
                self.project_id, case_snapshot["artifact_id"]
            ),
            json={"profile_id": "two_qubit_transmon_reference"},
        ).json()
        named = self.client.patch(
            "/api/quenting/projects/{}/engineering-proposals/{}/name".format(
                self.project_id, proposal["artifact_id"]
            ),
            json={"name": "Northstar Q2"},
        )
        self.assertEqual(named.status_code, 200, named.text)

        stale_decision = self.client.post(
            "/api/quenting/projects/{}/engineering-proposals/{}/decisions".format(
                self.project_id, proposal["artifact_id"]
            ),
            json={
                "requirement_id": "transmon_qubit_pair",
                "decision": "accepted",
            },
        )
        self.assertEqual(stale_decision.status_code, 400)
        self.assertIn("stale engineering artifact", stale_decision.json()["detail"]["message"])

    def test_invalid_decision_is_rejected(self):
        case_snapshot = self.client.post(
            "/api/quenting/projects/{}/engineering-cases".format(self.project_id),
            json={"objective": "Design a quantum chip."},
        ).json()
        proposal = self.client.post(
            "/api/quenting/projects/{}/engineering-cases/{}/proposals".format(
                self.project_id, case_snapshot["artifact_id"]
            ),
            json={"profile_id": "two_qubit_transmon_reference"},
        ).json()

        response = self.client.post(
            "/api/quenting/projects/{}/engineering-proposals/{}/decisions".format(
                self.project_id, proposal["artifact_id"]
            ),
            json={"requirement_id": "transmon_qubit_pair", "decision": "maybe"},
        )
        self.assertEqual(response.status_code, 400)


if __name__ == "__main__":
    unittest.main()
