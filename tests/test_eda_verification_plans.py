import unittest

from idiot.eda import (
    ArtifactRef, RevisionNodeRef, VerificationCheckRef,
    VerificationInputRequirement, VerificationTestProfile, VerificationPlan,
)

SHA = "a" * 64


class VerificationPlanTests(unittest.TestCase):
    def setUp(self):
        self.revision = RevisionNodeRef(
            project_id="project-1", domain="tacto.product",
            object_kind="design", object_id="board-1", revision="rev-7",
            content_digest=SHA,
        )
        self.check = VerificationCheckRef(
            check_id="erc-main", domain="tacto.product", method="test",
            title="Electrical rule check", source_ref="tacto:checks:erc",
            tool_ref="kicad", tool_version="9.0",
        )
        self.requirements = (
            VerificationInputRequirement("schematic", ("application/x-kicad-schematic",), 1, 1),
            VerificationInputRequirement("board", ("application/x-kicad-pcb",), 1, 1),
        )
        self.profile = VerificationTestProfile(
            check_ref=self.check, provider_id="kicad", adapter_id="kicad-ipc",
            adapter_version="2.1.0", tool_name="KiCad", tool_version="9.0",
            operation="design_inspection", input_requirements=self.requirements,
            configuration={"severity": "error", "strict": True},
        )

    def artifact(self, artifact_id, media_type, role="input"):
        return ArtifactRef(artifact_id, role, media_type, "workspace://" + artifact_id, SHA, 32)

    def test_profile_identity_is_deterministic_and_content_addressed(self):
        same = VerificationTestProfile(
            self.check, "kicad", "kicad-ipc", "2.1.0", "KiCad", "9.0",
            "design_inspection", self.requirements,
            {"strict": True, "severity": "error"},
        )
        self.assertEqual(self.profile.profile_id, same.profile_id)
        changed = VerificationTestProfile(
            self.check, "kicad", "kicad-ipc", "2.2.0", "KiCad", "9.0",
            "design_inspection", self.requirements,
            {"severity": "error", "strict": True},
        )
        self.assertNotEqual(self.profile.profile_id, changed.profile_id)
        changed_inputs = VerificationTestProfile(
            self.check, "kicad", "kicad-ipc", "2.1.0", "KiCad", "9.0",
            "design_inspection", (
                self.requirements[0],
                VerificationInputRequirement(
                    "board", ("application/x-kicad-pcb", "application/octet-stream"), 1, 1,
                ),
            ), {"severity": "error", "strict": True},
        )
        self.assertNotEqual(self.profile.profile_id, changed_inputs.profile_id)
        changed_config = VerificationTestProfile(
            self.check, "kicad", "kicad-ipc", "2.1.0", "KiCad", "9.0",
            "design_inspection", self.requirements,
            {"severity": "warning", "strict": True},
        )
        self.assertNotEqual(self.profile.profile_id, changed_config.profile_id)

    def test_provider_adapter_operation_and_tool_pin_are_explicit(self):
        with self.assertRaisesRegex(ValueError, "adapter_id"):
            VerificationTestProfile(
                self.check, "kicad", "unknown-adapter", "1", "KiCad", "9.0",
                "design_inspection", self.requirements,
            )
        with self.assertRaisesRegex(ValueError, "operation"):
            VerificationTestProfile(
                self.check, "kicad", "kicad-ipc", "1", "KiCad", "9.0",
                "fabricate", self.requirements,
            )
        with self.assertRaisesRegex(ValueError, "tool_name"):
            VerificationTestProfile(
                self.check, "kicad", "kicad-ipc", "1", "Other Tool", "9.0",
                "design_inspection", self.requirements,
            )
        with self.assertRaisesRegex(ValueError, "tool_version"):
            VerificationTestProfile(
                self.check, "kicad", "kicad-ipc", "1", "KiCad", "10.0",
                "design_inspection", self.requirements,
            )

    def test_named_input_bindings_validate_role_type_count_and_identity(self):
        schematic = self.artifact("sch", "application/x-kicad-schematic")
        board = self.artifact("pcb", "application/x-kicad-pcb")
        self.assertTrue(self.profile.validate_input_bindings({"schematic": schematic, "board": board}))
        with self.assertRaisesRegex(ValueError, "at least 1"):
            self.profile.validate_input_bindings({"board": board})
        with self.assertRaisesRegex(ValueError, "does not accept media type"):
            self.profile.validate_input_bindings({
                "schematic": self.artifact("sch2", "text/plain"), "board": board,
            })
        with self.assertRaisesRegex(ValueError, "non-input"):
            self.profile.validate_input_bindings({
                "schematic": self.artifact("report", "application/x-kicad-schematic", "report"),
                "board": board,
            })
        with self.assertRaisesRegex(ValueError, "reused"):
            self.profile.validate_input_bindings({"schematic": board, "board": board})
        with self.assertRaisesRegex(ValueError, "unknown input"):
            self.profile.validate_input_bindings({
                "schematic": schematic, "board": board, "extra": (),
            })

    def test_plan_binds_profiles_to_exact_domain_revision(self):
        plan = VerificationPlan("plan-1", "tacto.product", self.revision, (self.profile,))
        self.assertEqual(plan.as_dict()["profiles"][0]["profile_id"], self.profile.profile_id)
        self.assertEqual(len(plan.digest()), 64)
        with self.assertRaisesRegex(ValueError, "domain"):
            VerificationPlan("plan-2", "quenting.quantum", self.revision, (self.profile,))

    def test_profile_rejects_duplicate_input_keys_and_empty_input_contract(self):
        with self.assertRaisesRegex(ValueError, "unique"):
            VerificationTestProfile(
                self.check, "kicad", "kicad-ipc", "2.1.0", "KiCad", "9.0",
                "design_inspection", (
                    VerificationInputRequirement("same", ("application/json",)),
                    VerificationInputRequirement("same", ("text/plain",)),
                ),
            )
        with self.assertRaisesRegex(ValueError, "at least one"):
            VerificationTestProfile(
                self.check, "kicad", "kicad-ipc", "2.1.0", "KiCad", "9.0",
                "design_inspection", (),
            )


if __name__ == "__main__":
    unittest.main()
