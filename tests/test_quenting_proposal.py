import unittest

from idiot import quenting


class EngineeringProposalTests(unittest.TestCase):
    def setUp(self):
        self.case = quenting.case(
            "Design a provider-neutral two-qubit superconducting quantum chip."
        )
        self.proposal = self.case.propose_reference_design(
            "two_qubit_transmon_reference"
        )

    def test_profile_selection_is_explicit_and_all_proposals_start_pending(self):
        self.assertEqual(
            self.proposal.profile_id, "two_qubit_transmon_reference"
        )
        self.assertEqual(self.proposal.status, "draft")
        self.assertFalse(self.proposal.ready_for_specification)
        self.assertEqual(len(self.proposal.unresolved_requirement_ids), 5)
        self.assertTrue(
            all(item["decision"] == "pending"
                for item in self.proposal.as_dict()["requirements"])
        )

    def test_case_requires_an_explicit_supported_profile(self):
        with self.assertRaises(ValueError):
            self.case.propose_reference_design("")

        with self.assertRaises(ValueError):
            self.case.propose_reference_design("unknown_profile")

        with self.assertRaises(ValueError):
            quenting.case().propose_reference_design(
                "two_qubit_transmon_reference"
            )

    def test_name_and_every_decision_are_required_before_approval(self):
        self.proposal.set_design_name("Northstar Q2")

        with self.assertRaises(ValueError):
            self.proposal.to_approved_specification()

        for requirement in self.proposal.requirements:
            self.proposal.accept(requirement.requirement_id)

        self.assertEqual(self.proposal.status, "approved")
        self.assertTrue(self.proposal.ready_for_specification)
        specification = self.proposal.to_approved_specification()
        self.assertEqual(specification["design_name"], "Northstar Q2")
        self.assertEqual(len(specification["accepted_requirements"]), 5)
        self.assertEqual(specification["rejected_requirements"], [])
        self.assertEqual(len(specification["specification_digest"]), 64)

    def test_rejecting_required_requirement_blocks_specification(self):
        self.proposal.set_design_name("Northstar Q2")
        for requirement in self.proposal.requirements:
            if requirement.requirement_id == "qubit_coupling_element":
                self.proposal.reject(
                    requirement.requirement_id,
                    rationale="Do not include this feature in this design.",
                )
            else:
                self.proposal.accept(requirement.requirement_id)

        self.assertEqual(self.proposal.status, "blocked")
        self.assertFalse(self.proposal.ready_for_specification)
        with self.assertRaises(ValueError):
            self.proposal.to_approved_specification()

    def test_decision_changes_append_history_instead_of_overwriting(self):
        requirement_id = "transmon_qubit_pair"
        first = self.proposal.accept(requirement_id, actor="reviewer")
        second = self.proposal.reject(
            requirement_id, actor="reviewer", rationale="Reconsidered."
        )

        self.assertNotEqual(first.decision_id, second.decision_id)
        self.assertEqual(self.proposal.decision_for(requirement_id), "rejected")
        history = [
            item for item in self.proposal.decisions
            if item.requirement_id == requirement_id
        ]
        self.assertEqual([item.decision for item in history], ["accepted", "rejected"])
        self.assertLess(history[0].revision, history[1].revision)

    def test_unknown_requirement_and_invalid_decision_inputs_fail_closed(self):
        with self.assertRaises(KeyError):
            self.proposal.accept("not-a-requirement")

        with self.assertRaises(TypeError):
            self.proposal._decide("transmon_qubit_pair", "accepted", "user", None)

        with self.assertRaises(ValueError):
            self.proposal.set_design_name("   ")

    def test_serialization_and_digest_change_with_decisions(self):
        before = self.proposal.digest()
        self.proposal.set_design_name("Northstar Q2")
        self.proposal.accept("transmon_qubit_pair")
        after = self.proposal.digest()

        self.assertNotEqual(before, after)
        document = self.proposal.as_dict()
        self.assertEqual(document["schema_version"], 1)
        self.assertEqual(document["status"], "awaiting_decisions")
        self.assertEqual(len(document["decisions"]), 1)

    def test_profile_catalog_is_discoverable_without_selecting_a_default(self):
        profiles = quenting.available_reference_design_profiles()

        self.assertEqual(len(profiles), 1)
        self.assertEqual(
            profiles[0]["profile_id"], "two_qubit_transmon_reference"
        )

    def test_proposal_round_trip_preserves_decision_history_and_digest(self):
        self.proposal.set_design_name("Northstar Q2")
        self.proposal.accept("transmon_qubit_pair", actor="product_director")
        self.proposal.reject(
            "qubit_coupling_element",
            actor="product_director",
            rationale="Reconsider the coupling architecture.",
        )

        restored = quenting.EngineeringProposal.from_dict(
            self.proposal.as_dict()
        )

        self.assertEqual(restored.as_dict(), self.proposal.as_dict())
        self.assertEqual(restored.digest(), self.proposal.digest())
        self.assertEqual(len(restored.decisions), 2)
        with self.assertRaises(AttributeError):
            restored.decisions.append("not allowed")

    def test_approved_specification_contains_only_accepted_requirements(self):
        optional = quenting.RequirementProposal(
            "optional_flux_bias_interface",
            "interfaces",
            "Optional flux-bias interface",
            "Include an optional flux-bias interface.",
            "This is a non-required extension for a future profile.",
            "test_fixture",
            "interface_review",
            False,
        )
        proposal = quenting.EngineeringProposal(
            proposal_id="proposal-test",
            case_id=self.case.case_id,
            objective=self.case.objective,
            profile_id=self.proposal.profile_id,
            profile_name=self.proposal.profile_name,
            requirements=self.proposal.requirements + (optional,),
        )
        proposal.set_design_name("Northstar Q2")
        for requirement in proposal.requirements:
            if requirement.requirement_id == "optional_flux_bias_interface":
                proposal.reject(requirement.requirement_id)
            else:
                proposal.accept(requirement.requirement_id)

        specification = proposal.to_approved_specification()
        self.assertEqual(len(specification["accepted_requirements"]), 5)
        self.assertEqual(len(specification["rejected_requirements"]), 1)
        self.assertEqual(
            specification["rejected_requirements"][0]["requirement_id"],
            "optional_flux_bias_interface",
        )



if __name__ == "__main__":
    unittest.main()
