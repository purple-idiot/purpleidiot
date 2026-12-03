import unittest
from dataclasses import FrozenInstanceError

from idiot.creative import (
    CharacterProposalSummary,
    CharacterSessionSnapshot,
    RuntimeCapability,
)


class CharacterRuntimeContractTests(unittest.TestCase):
    def make_snapshot(self, **overrides):
        values = {
            "project_id": "project-1",
            "character_id": "character-1",
            "character_name": "Mira",
            "profile": {"appearance": "Field jacket", "personality": "Observant"},
            "revision": 2,
            "versions": (1, 2),
            "proposals": (
                CharacterProposalSummary(
                    proposal_id="proposal-1",
                    character_id="character-1",
                    base_revision=2,
                    status="pending",
                    changed_fields=("appearance",),
                ),
            ),
            "capabilities": (
                RuntimeCapability("profile_proposals", True),
                RuntimeCapability("image_generation", False, "No image provider is configured"),
            ),
        }
        values.update(overrides)
        return CharacterSessionSnapshot(**values)

    def test_snapshot_copies_and_freezes_profile(self):
        profile = {"appearance": "Field jacket"}
        snapshot = self.make_snapshot(profile=profile)
        profile["appearance"] = "Mutated externally"
        self.assertEqual(snapshot.profile["appearance"], "Field jacket")
        with self.assertRaises(TypeError):
            snapshot.profile["appearance"] = "Host mutation"

    def test_snapshot_fields_are_frozen(self):
        snapshot = self.make_snapshot()
        with self.assertRaises(FrozenInstanceError):
            snapshot.revision = 3

    def test_snapshot_contains_typed_proposal_and_capability_summaries(self):
        snapshot = self.make_snapshot()
        self.assertEqual(snapshot.proposals[0].changed_fields, ("appearance",))
        self.assertTrue(snapshot.capabilities[0].available)
        self.assertFalse(snapshot.capabilities[1].available)

    def test_invalid_revision_and_mutable_profile_values_are_rejected(self):
        with self.assertRaises(ValueError):
            self.make_snapshot(revision=True)
        with self.assertRaises(TypeError):
            self.make_snapshot(profile={"appearance": None})

    def test_invalid_proposal_and_capability_contracts_are_rejected(self):
        with self.assertRaises(ValueError):
            CharacterProposalSummary(
                proposal_id="p", character_id="c", base_revision=True,
                status="pending", changed_fields=("appearance",),
            )
        with self.assertRaises(ValueError):
            RuntimeCapability("image_generation", True, "provider missing")


if __name__ == "__main__":
    unittest.main()
