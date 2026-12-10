import base64
import hashlib
import io
import json
import tempfile
import zipfile
import unittest
from unittest.mock import patch
from pathlib import Path
from types import SimpleNamespace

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

        synthetic_pdk = self.client.post(
            "/api/quenting/projects/{}/pdk-manifests/synthetic-reference".format(
                self.project_id
            )
        )
        self.assertEqual(synthetic_pdk.status_code, 200, synthetic_pdk.text)
        pdk_manifest = synthetic_pdk.json()
        self.assertEqual(pdk_manifest["record_type"], "pdk_manifest")
        self.assertIn("not supplied or authenticated by a foundry",
                      pdk_manifest["document"]["source_provenance"])

        repeated_pdk = self.client.post(
            "/api/quenting/projects/{}/pdk-manifests/synthetic-reference".format(
                self.project_id
            )
        )
        self.assertEqual(repeated_pdk.status_code, 200)
        self.assertEqual(repeated_pdk.json()["artifact_id"], pdk_manifest["artifact_id"])

        layer_bindings = [
            {"layer_role": "metal", "layer_name": "metal", "purpose": "metal"},
            {"layer_role": "junction", "layer_name": "junction", "purpose": "junction"},
        ]
        missing_binding = self.client.post(
            "/api/quenting/projects/{}/physical-layouts/{}/gdsii-exports".format(
                self.project_id, layout["artifact_id"]
            ),
            json={
                "pdk_manifest_artifact_id": pdk_manifest["artifact_id"],
                "layer_bindings": [
                    {"layer_role": "metal", "layer_name": "metal", "purpose": "metal"}
                ],
                "cell_name": "NORTHSTAR_Q2",
            },
        )
        self.assertEqual(missing_binding.status_code, 400)

        gdsii_response = self.client.post(
            "/api/quenting/projects/{}/physical-layouts/{}/gdsii-exports".format(
                self.project_id, layout["artifact_id"]
            ),
            json={
                "pdk_manifest_artifact_id": pdk_manifest["artifact_id"],
                "layer_bindings": layer_bindings,
                "cell_name": "NORTHSTAR_Q2",
            },
        )
        self.assertEqual(gdsii_response.status_code, 200, gdsii_response.text)
        gdsii_export = gdsii_response.json()
        self.assertEqual(gdsii_export["record_type"], "gdsii_export")
        self.assertTrue(gdsii_export["validation_report"]["passed"])
        self.assertGreater(gdsii_export["byte_count"], 0)
        self.assertEqual(
            gdsii_export["parent_artifact_id"], layout["artifact_id"]
        )

        repeated_gdsii = self.client.post(
            "/api/quenting/projects/{}/physical-layouts/{}/gdsii-exports".format(
                self.project_id, layout["artifact_id"]
            ),
            json={
                "pdk_manifest_artifact_id": pdk_manifest["artifact_id"],
                "layer_bindings": layer_bindings,
                "cell_name": "NORTHSTAR_Q2",
            },
        )
        self.assertEqual(repeated_gdsii.status_code, 200)
        self.assertEqual(repeated_gdsii.json()["artifact_id"], gdsii_export["artifact_id"])

        klayout_readback = self.client.post(
            "/api/quenting/projects/{}/gdsii-exports/{}/klayout-readback".format(
                self.project_id, gdsii_export["artifact_id"]
            )
        )
        self.assertEqual(klayout_readback.status_code, 200)
        self.assertIn(klayout_readback.json()["status"], ("passed", "not_available", "failed"))
        if klayout_readback.json()["status"] != "not_available":
            readbacks = self.client.get(
                "/api/quenting/projects/{}/klayout-readbacks".format(self.project_id)
            )
            self.assertEqual(readbacks.status_code, 200)
            self.assertEqual(len(readbacks.json()["klayout_readbacks"]), 1)

        drc_url = "/api/quenting/projects/{}/gdsii-exports/{}/drc".format(
            self.project_id, gdsii_export["artifact_id"]
        )
        with patch.dict("os.environ", {}, clear=True):
            unconfigured_drc = self.client.post(drc_url)
        self.assertEqual(unconfigured_drc.status_code, 200)
        self.assertEqual(unconfigured_drc.json()["status"], "not_configured")

        with patch.dict("os.environ", {
            "QUENTING_KLAYOUT_EXECUTABLE": "klayout",
            "QUENTING_DRC_DECK_PATH": "/host/trusted/process.drc",
            "QUENTING_DRC_OUTPUT_ROOT": "/tmp/quenting-drc",
            "QUENTING_DRC_PDK_DIGEST": "0" * 64,
        }, clear=True):
            mismatched_drc = self.client.post(drc_url)
        self.assertEqual(mismatched_drc.status_code, 200)
        self.assertEqual(mismatched_drc.json()["status"], "blocked")
        self.assertIn("not approved", mismatched_drc.json()["message"])

        drc_runs = self.client.get(
            "/api/quenting/projects/{}/drc-runs".format(self.project_id)
        )
        self.assertEqual(drc_runs.status_code, 200)
        self.assertEqual(drc_runs.json()["drc_runs"], [])

        fake_drc_result = SimpleNamespace(
            status="succeeded",
            summary="KLayout DRC deck completed; inspect report.",
            error_code=None,
            request_digest="a" * 64,
            adapter_id="klayout.batch",
            adapter_version="0.1.0",
            tool_name="KLayout batch",
            tool_version="host-configured",
            provider_metadata={
                "exit_code": 0,
                "drc_deck_sha256": "b" * 64,
                "pdk_digest": pdk_manifest["pdk_manifest_digest"],
                "layout_digest": layout["layout_digest"],
                "gdsii_byte_digest": gdsii_export["document"]["byte_digest"],
                "report_artifacts": [{
                    "artifact_id": "klayout-report-test",
                    "media_type": "application/vnd.klayout.report",
                    "sha256": "c" * 64,
                    "size_bytes": 11,
                    "content_base64": "dGVzdC1yZXBvcnQ=",
                }],
            },
        )
        with patch.dict("os.environ", {
            "QUENTING_KLAYOUT_EXECUTABLE": "klayout",
            "QUENTING_DRC_DECK_PATH": "/host/trusted/process.drc",
            "QUENTING_DRC_OUTPUT_ROOT": "/tmp/quenting-drc",
            "QUENTING_DRC_PDK_DIGEST": pdk_manifest["pdk_manifest_digest"],
        }, clear=True):
            with patch(
                "idiot.quenting.klayout_drc.run_klayout_drc",
                return_value=fake_drc_result,
            ):
                saved_drc = self.client.post(drc_url)
        self.assertEqual(saved_drc.status_code, 200, saved_drc.text)
        drc_artifact = saved_drc.json()
        self.assertEqual(drc_artifact["record_type"], "drc_run")
        self.assertEqual(drc_artifact["drc_status"], "succeeded")
        self.assertEqual(
            drc_artifact["parent_artifact_id"], gdsii_export["artifact_id"]
        )
        self.assertEqual(
            drc_artifact["report_artifacts"][0]["content_base64"],
            "dGVzdC1yZXBvcnQ=",
        )
        drc_runs = self.client.get(
            "/api/quenting/projects/{}/drc-runs".format(self.project_id)
        )
        self.assertEqual(len(drc_runs.json()["drc_runs"]), 1)
        listed_drc = drc_runs.json()["drc_runs"][0]
        self.assertNotIn("content_base64", listed_drc["report_artifacts"][0])
        drc_detail = self.client.get(
            "/api/quenting/projects/{}/drc-runs/{}".format(
                self.project_id, drc_artifact["artifact_id"]
            )
        )
        self.assertEqual(drc_detail.status_code, 200)
        self.assertEqual(
            drc_detail.json()["report_artifacts"][0]["content_base64"],
            "dGVzdC1yZXBvcnQ=",
        )

        listed_gdsii = self.client.get(
            "/api/quenting/projects/{}/gdsii-exports".format(self.project_id)
        )
        self.assertEqual(listed_gdsii.status_code, 200)
        self.assertEqual(len(listed_gdsii.json()["gdsii_exports"]), 1)

        physics_analysis = self.client.post(
            "/api/quenting/projects/{}/chip-specifications/{}/ideal-transmon-analysis".format(
                self.project_id, chip_specification["artifact_id"]
            )
        )
        self.assertEqual(physics_analysis.status_code, 200, physics_analysis.text)
        physics_report = physics_analysis.json()
        self.assertEqual(physics_report["record_type"], "physics_analysis")
        self.assertEqual(physics_report["document"]["solver_status"], "converged")
        self.assertEqual(len(physics_report["document"]["results"]), 2)
        self.assertEqual(
            physics_report["parent_artifact_id"], chip_specification["artifact_id"]
        )
        repeated_physics = self.client.post(
            "/api/quenting/projects/{}/chip-specifications/{}/ideal-transmon-analysis".format(
                self.project_id, chip_specification["artifact_id"]
            )
        )
        self.assertEqual(repeated_physics.status_code, 200)
        self.assertEqual(
            repeated_physics.json()["artifact_id"], physics_report["artifact_id"]
        )
        listed_physics = self.client.get(
            "/api/quenting/projects/{}/physics-analyses".format(self.project_id)
        )
        self.assertEqual(listed_physics.status_code, 200)
        self.assertEqual(len(listed_physics.json()["physics_analyses"]), 1)

        physics_optimization = self.client.post(
            "/api/quenting/projects/{}/chip-specifications/{}/ideal-transmon-optimization".format(
                self.project_id, chip_specification["artifact_id"]
            )
        )
        self.assertEqual(physics_optimization.status_code, 200, physics_optimization.text)
        optimization_report = physics_optimization.json()
        self.assertEqual(
            optimization_report["record_type"], "physics_optimization"
        )
        self.assertEqual(
            optimization_report["document"]["optimization_status"], "converged"
        )
        self.assertEqual(len(optimization_report["document"]["results"]), 2)
        repeated_optimization = self.client.post(
            "/api/quenting/projects/{}/chip-specifications/{}/ideal-transmon-optimization".format(
                self.project_id, chip_specification["artifact_id"]
            )
        )
        self.assertEqual(repeated_optimization.status_code, 200)
        self.assertEqual(
            repeated_optimization.json()["artifact_id"],
            optimization_report["artifact_id"],
        )
        listed_optimizations = self.client.get(
            "/api/quenting/projects/{}/physics-optimizations".format(self.project_id)
        )
        self.assertEqual(listed_optimizations.status_code, 200)
        self.assertEqual(
            len(listed_optimizations.json()["physics_optimizations"]), 1
        )

        package_response = self.client.post(
            "/api/quenting/projects/{}/gdsii-exports/{}/pre-foundry-package".format(
                self.project_id, gdsii_export["artifact_id"]
            )
        )
        self.assertEqual(package_response.status_code, 200, package_response.text)
        package = package_response.json()
        self.assertEqual(package["record_type"], "pre_foundry_package")
        self.assertEqual(package["release_decision"], "blocked")
        self.assertIn("lvs", package["release_gate_report"]["missing_evidence_kinds"])
        self.assertIn("foundry_signoff", package["release_gate_report"]["missing_evidence_kinds"])
        self.assertEqual(package["parent_artifact_id"], gdsii_export["artifact_id"])
        self.assertNotIn("package_zip_base64", package)
        with zipfile.ZipFile(io.BytesIO(b"")) as archive:
            names = set(archive.namelist())
            self.assertIn("manifest.json", names)
            self.assertIn("requirements/approved_proposal.json", names)
            self.assertIn("design/chip_specification.json", names)
            self.assertIn("physical/layout.svg", names)
            self.assertIn("process/pdk_manifest.json", names)
            self.assertIn("manufacturing/design.gds", names)
            self.assertTrue(any(name.startswith("verification/drc_") and name.endswith(".lyrdb") for name in names))
            packaged_manifest = json.loads(archive.read("manifest.json"))
            self.assertEqual(packaged_manifest["release_decision"], "blocked")
            self.assertEqual(
                packaged_manifest["release_gate"]["missing_evidence_kinds"],
                package["release_gate_report"]["missing_evidence_kinds"],
            )
        repeated_package = self.client.post(
            "/api/quenting/projects/{}/gdsii-exports/{}/pre-foundry-package".format(
                self.project_id, gdsii_export["artifact_id"]
            )
        )
        self.assertEqual(repeated_package.status_code, 200)
        self.assertEqual(repeated_package.json()["artifact_id"], package["artifact_id"])
        self.assertEqual(repeated_package.json()["package_sha256"], package["package_sha256"])
        listed_packages = self.client.get(
            "/api/quenting/projects/{}/pre-foundry-packages".format(self.project_id)
        )
        self.assertEqual(listed_packages.status_code, 200)
        self.assertEqual(len(listed_packages.json()["pre_foundry_packages"]), 1)

        package_download = self.client.get(
            "/api/quenting/projects/{}/pre-foundry-packages/{}".format(
                self.project_id, package["artifact_id"]
            )
        )
        self.assertEqual(package_download.status_code, 200)
        archive_bytes = base64.b64decode(
            package_download.json()["package_zip_base64"], validate=True
        )
        self.assertEqual(
            hashlib.sha256(archive_bytes).hexdigest(), package["package_sha256"]
        )
        with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
            names = set(archive.namelist())
            self.assertIn("manifest.json", names)
            self.assertIn("requirements/approved_proposal.json", names)
            self.assertIn("design/chip_specification.json", names)
            self.assertIn("physical/layout.svg", names)
            self.assertIn("process/pdk_manifest.json", names)
            self.assertIn("manufacturing/design.gds", names)
            self.assertTrue(any(name.startswith("verification/drc_") and name.endswith(".lyrdb") for name in names))
            packaged_manifest = json.loads(archive.read("manifest.json"))
            self.assertEqual(packaged_manifest["release_decision"], "blocked")
            self.assertEqual(
                packaged_manifest["release_gate"]["missing_evidence_kinds"],
                package["release_gate_report"]["missing_evidence_kinds"],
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

        reopened_gdsii = self.client.get(
            "/api/quenting/projects/{}/gdsii-exports".format(self.project_id)
        )
        self.assertEqual(reopened_gdsii.status_code, 200)
        self.assertEqual(
            reopened_gdsii.json()["gdsii_exports"][0]["document"]["byte_digest"],
            gdsii_export["document"]["byte_digest"],
        )

        reopened_physics = self.client.get(
            "/api/quenting/projects/{}/physics-analyses".format(self.project_id)
        )
        self.assertEqual(reopened_physics.status_code, 200)
        self.assertEqual(
            reopened_physics.json()["physics_analyses"][0]["analysis_digest"],
            physics_report["analysis_digest"],
        )

        reopened_optimizations = self.client.get(
            "/api/quenting/projects/{}/physics-optimizations".format(self.project_id)
        )
        self.assertEqual(reopened_optimizations.status_code, 200)
        self.assertEqual(
            reopened_optimizations.json()["physics_optimizations"][0]["optimization_digest"],
            optimization_report["optimization_digest"],
        )

    def test_design_intake_page_and_script_are_served(self):
        page = self.client.get("/quenting/design-intake")
        self.assertEqual(page.status_code, 200)
        self.assertIn("Design intake", page.text)
        self.assertIn("No default", page.text)
        self.assertIn("illustrative values only", page.text)
        self.assertIn("approve-synthetic-values", page.text)
        self.assertIn("physical-layout-frame", page.text)

        script = self.client.get("/static/quenting-design-intake.js")
        self.assertEqual(script.status_code, 200)
        self.assertIn("Compile structural layout", script.text)
        self.assertIn("Download GDSII", script.text)
        self.assertIn("Create synthetic reference layer map", page.text)
        self.assertIn("KLayout read-back", script.text)
        self.assertIn("Run configured DRC", script.text)
        self.assertIn("Download DRC report", script.text)
        self.assertIn("Build pre-foundry handoff", script.text)
        self.assertIn("Download engineering handoff ZIP", script.text)
        self.assertIn("Run ideal transmon spectrum model", script.text)
        self.assertIn("physics-analysis-history-panel", page.text)
        self.assertIn("physics-optimization-history-panel", page.text)
        self.assertIn("Optimize EJ / EC to match targets", script.text)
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
