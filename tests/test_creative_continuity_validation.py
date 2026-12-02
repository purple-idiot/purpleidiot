import unittest

from idiot.creative import (
    CharacterContinuityFact,
    CharacterRelationship,
    ContinuityIssue,
    CreativeService,
    RelationshipDirectionality,
    validate_continuity,
)


class ContinuityValidationTests(unittest.TestCase):
    def setUp(self):
        self.service = CreativeService()
        self.project = self.service.create_project("Continuity Review")
        self.mira = self.service.add_character(self.project, "Mira")
        self.arun = self.service.add_character(self.project, "Arun")
        self.scene_one = self.service.add_scene(
            self.project,
            "INT. SIGNAL ROOM - NIGHT",
            "Mira enters.",
        )
        self.scene_two = self.service.add_scene(
            self.project,
            "EXT. PLATFORM - DAWN",
            "Arun waits.",
        )

    def test_conflicting_values_at_same_story_order_are_reported(self):
        first = self.service.add_continuity_fact(
            self.project,
            self.mira.character_id,
            self.scene_one.scene_id,
            "injury.left_hand",
            "bandaged",
            20,
        )
        second = self.service.add_continuity_fact(
            self.project,
            self.mira.character_id,
            self.scene_two.scene_id,
            "injury.left_hand",
            "uninjured",
            20,
        )
        issues = self.service.validate_continuity(self.project)
        self.assertEqual(len(issues), 1)
        self.assertIsInstance(issues[0], ContinuityIssue)
        self.assertEqual(issues[0].code, "conflicting_continuity_values")
        self.assertEqual(issues[0].character_id, self.mira.character_id)
        self.assertEqual(issues[0].fact_ids, tuple(sorted((first.fact_id, second.fact_id))))
        self.assertEqual(
            issues[0].scene_ids,
            tuple(sorted((self.scene_one.scene_id, self.scene_two.scene_id))),
        )

    def test_later_story_order_state_changes_are_not_reported_as_conflicts(self):
        self.service.add_continuity_fact(
            self.project,
            self.mira.character_id,
            self.scene_one.scene_id,
            "injury.left_hand",
            "bandaged",
            10,
        )
        self.service.add_continuity_fact(
            self.project,
            self.mira.character_id,
            self.scene_two.scene_id,
            "injury.left_hand",
            "healed",
            30,
        )
        self.assertEqual(self.service.validate_continuity(self.project), ())

    def test_relationship_and_fact_integrity_issues_are_reported(self):
        relationship = CharacterRelationship(
            source_character_id=self.mira.character_id,
            target_character_id=self.arun.character_id,
            relationship_type="friendship",
            label="friends",
            directionality="mutual",
        )
        self.project.relationships.append(relationship)
        duplicate_edge = CharacterRelationship(
            source_character_id=self.arun.character_id,
            target_character_id=self.mira.character_id,
            relationship_type="friendship",
            label="friends",
            directionality="mutual",
        )
        self.project.relationships.append(duplicate_edge)
        invalid_relationship = CharacterRelationship(
            source_character_id=self.mira.character_id,
            target_character_id=self.arun.character_id,
            relationship_type="friendship",
            label="rivals",
        )
        object.__setattr__(invalid_relationship, "directionality", "both")
        self.project.relationships.append(invalid_relationship)

        fact = CharacterContinuityFact(
            character_id=self.mira.character_id,
            scene_id=self.scene_one.scene_id,
            key="state",
            value="one",
            story_order=1,
            fact_id="duplicate-fact",
        )
        duplicate_fact = CharacterContinuityFact(
            character_id=self.mira.character_id,
            scene_id=self.scene_two.scene_id,
            key="state",
            value="two",
            story_order=2,
            fact_id="duplicate-fact",
        )
        self.project.continuity_facts.extend((fact, duplicate_fact))
        dangling = CharacterContinuityFact(
            character_id="missing-character",
            scene_id="missing-scene",
            key="state",
            value="unknown",
            story_order=3,
        )
        self.project.continuity_facts.append(dangling)
        self.project.relationships.append(object())
        self.project.continuity_facts.append(object())

        issues = self.service.validate_continuity(self.project)
        codes = {issue.code for issue in issues}
        self.assertIn("invalid_relationship_record", codes)
        self.assertIn("duplicate_relationship_edge", codes)
        self.assertIn("dangling_continuity_character", codes)
        self.assertIn("dangling_continuity_scene", codes)
        self.assertIn("duplicate_continuity_fact_id", codes)
        self.assertIn("invalid_continuity_fact_record", codes)

    def test_self_relationship_and_dangling_relationship_are_reported(self):
        self_link = CharacterRelationship(
            source_character_id=self.mira.character_id,
            target_character_id=self.arun.character_id,
            relationship_type="friendship",
            label="friends",
        )
        object.__setattr__(self_link, "target_character_id", self.mira.character_id)
        dangling = CharacterRelationship(
            source_character_id=self.mira.character_id,
            target_character_id=self.arun.character_id,
            relationship_type="friendship",
            label="colleagues",
        )
        object.__setattr__(dangling, "target_character_id", "missing-character")
        self.project.relationships.extend((self_link, dangling))

        codes = {issue.code for issue in validate_continuity(self.project)}
        self.assertIn("self_relationship", codes)
        self.assertIn("dangling_relationship_character", codes)

    def test_validation_is_deterministic_and_does_not_mutate_project(self):
        self.service.add_continuity_fact(
            self.project,
            self.mira.character_id,
            self.scene_one.scene_id,
            "knows.secret",
            "false",
            4,
        )
        self.service.add_continuity_fact(
            self.project,
            self.mira.character_id,
            self.scene_two.scene_id,
            "knows.secret",
            "true",
            4,
        )
        relationships_before = tuple(self.project.relationships)
        facts_before = tuple(self.project.continuity_facts)
        first = self.service.validate_continuity(self.project)
        second = self.service.validate_continuity(self.project)
        self.assertEqual(first, second)
        self.assertEqual(tuple(self.project.relationships), relationships_before)
        self.assertEqual(tuple(self.project.continuity_facts), facts_before)

    def test_validator_requires_a_creative_project(self):
        with self.assertRaises(TypeError):
            validate_continuity("not a project")

    def test_duplicate_relationship_ids_and_malformed_fact_values_are_reported(self):
        first = CharacterRelationship(
            source_character_id=self.mira.character_id,
            target_character_id=self.arun.character_id,
            relationship_type="friendship",
            label="friends",
            relationship_id="same-relationship-id",
        )
        second = CharacterRelationship(
            source_character_id=self.arun.character_id,
            target_character_id=self.mira.character_id,
            relationship_type="professional",
            label="colleagues",
            relationship_id="same-relationship-id",
        )
        self.project.relationships.extend((first, second))

        malformed_fact = CharacterContinuityFact(
            character_id=self.mira.character_id,
            scene_id=self.scene_one.scene_id,
            key="state",
            value="present",
            story_order=5,
        )
        object.__setattr__(malformed_fact, "story_order", True)
        self.project.continuity_facts.append(malformed_fact)

        issues = self.service.validate_continuity(self.project)
        codes = {issue.code for issue in issues}
        self.assertIn("duplicate_relationship_id", codes)
        self.assertIn("invalid_continuity_fact_record", codes)

    def test_project_constructor_validates_supplied_relationships_and_facts(self):
        relationship = CharacterRelationship(
            source_character_id=self.mira.character_id,
            target_character_id=self.arun.character_id,
            relationship_type="family",
            label="siblings",
            directionality="mutual",
        )
        fact = CharacterContinuityFact(
            character_id=self.mira.character_id,
            scene_id=self.scene_one.scene_id,
            key="has_key",
            value="true",
            story_order=10,
        )
        from idiot.creative import CreativeProject

        project = CreativeProject(
            title="Constructed Project",
            characters=[self.mira, self.arun],
            scenes=[self.scene_one],
            relationships=[relationship],
            continuity_facts=[fact],
        )
        self.assertEqual(project.relationships, [relationship])
        self.assertEqual(project.continuity_facts, [fact])

        dangling = CharacterRelationship(
            source_character_id="missing-character",
            target_character_id=self.arun.character_id,
            relationship_type="friendship",
            label="friends",
        )
        with self.assertRaisesRegex(ValueError, "belong to this project"):
            CreativeProject(
                title="Invalid Project",
                characters=[self.arun],
                relationships=[dangling],
            )


if __name__ == "__main__":
    unittest.main()
