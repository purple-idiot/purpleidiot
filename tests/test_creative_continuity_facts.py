import json
import unittest

from idiot.creative import (
    CharacterContinuityFact,
    CreativeService,
    project_from_dict,
    project_from_json,
    project_to_dict,
)


class CharacterContinuityFactTests(unittest.TestCase):
    def setUp(self):
        self.service = CreativeService()
        self.project = self.service.create_project("Continuity")
        self.mira = self.service.add_character(self.project, "Mira")
        self.first_scene = self.service.add_scene(
            self.project,
            "INT. SIGNAL ROOM - NIGHT",
            "Mira enters.",
        )
        self.second_scene = self.service.add_scene(
            self.project,
            "EXT. PLATFORM - DAWN",
            "Mira steps outside.",
        )

    def test_service_adds_scene_anchored_fact_with_explicit_story_order(self):
        fact = self.service.add_continuity_fact(
            self.project,
            self.mira.character_id,
            self.first_scene.scene_id,
            "injury.left_hand",
            "bandaged",
            20,
        )
        self.assertEqual(fact.character_id, self.mira.character_id)
        self.assertEqual(fact.scene_id, self.first_scene.scene_id)
        self.assertEqual(fact.key, "injury.left_hand")
        self.assertEqual(fact.value, "bandaged")
        self.assertEqual(fact.story_order, 20)
        self.assertEqual(self.project.continuity_facts, [fact])

    def test_story_order_is_explicit_and_independent_of_scene_list_order(self):
        later = self.service.add_continuity_fact(
            self.project,
            self.mira.character_id,
            self.first_scene.scene_id,
            "has_key",
            "false",
            200,
        )
        earlier = self.service.add_continuity_fact(
            self.project,
            self.mira.character_id,
            self.second_scene.scene_id,
            "has_key",
            "true",
            10,
        )
        self.assertEqual(self.project.scenes, [self.first_scene, self.second_scene])
        self.assertEqual([fact.story_order for fact in self.project.continuity_facts], [200, 10])
        self.assertEqual(later.value, "false")
        self.assertEqual(earlier.value, "true")

    def test_same_key_and_story_order_conflicts_are_retained_for_validation(self):
        first = self.service.add_continuity_fact(
            self.project,
            self.mira.character_id,
            self.first_scene.scene_id,
            "knows.secret",
            "false",
            30,
        )
        second = self.service.add_continuity_fact(
            self.project,
            self.mira.character_id,
            self.first_scene.scene_id,
            "knows.secret",
            "true",
            30,
        )
        self.assertEqual(self.project.continuity_facts, [first, second])

    def test_fact_requires_valid_text_and_non_negative_integer_order(self):
        invalid = (
            {"key": "", "value": "value", "story_order": 1},
            {"key": "key", "value": "", "story_order": 1},
            {"key": "key", "value": "value", "story_order": -1},
            {"key": "key", "value": "value", "story_order": True},
            {"key": "key", "value": "value", "story_order": 1.5},
        )
        for kwargs in invalid:
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(ValueError):
                    CharacterContinuityFact(
                        character_id=self.mira.character_id,
                        scene_id=self.first_scene.scene_id,
                        **kwargs,
                    )

    def test_facts_must_reference_characters_and_scenes_in_the_project(self):
        other = self.service.create_project("Other")
        other_character = self.service.add_character(other, "Arun")
        other_scene = self.service.add_scene(
            other,
            "INT. OFFICE - DAY",
            "Arun waits.",
        )
        with self.assertRaisesRegex(ValueError, "character must belong"):
            self.project.add_continuity_fact(CharacterContinuityFact(
                character_id=other_character.character_id,
                scene_id=self.first_scene.scene_id,
                key="state",
                value="unknown",
                story_order=1,
            ))
        with self.assertRaisesRegex(ValueError, "scene must belong"):
            self.project.add_continuity_fact(CharacterContinuityFact(
                character_id=self.mira.character_id,
                scene_id=other_scene.scene_id,
                key="state",
                value="unknown",
                story_order=1,
            ))

    def test_duplicate_fact_ids_are_rejected(self):
        fact = CharacterContinuityFact(
            character_id=self.mira.character_id,
            scene_id=self.first_scene.scene_id,
            key="state",
            value="one",
            story_order=1,
            fact_id="fact-1",
        )
        self.project.add_continuity_fact(fact)
        duplicate_id = CharacterContinuityFact(
            character_id=self.mira.character_id,
            scene_id=self.second_scene.scene_id,
            key="state",
            value="two",
            story_order=2,
            fact_id="fact-1",
        )
        with self.assertRaisesRegex(ValueError, "already part"):
            self.project.add_continuity_fact(duplicate_id)

    def test_schema_v4_round_trip_preserves_relationships_and_continuity_facts(self):
        fact = self.service.add_continuity_fact(
            self.project,
            self.mira.character_id,
            self.first_scene.scene_id,
            "injury.left_hand",
            "bandaged",
            5,
        )
        document = self.service.save_project(self.project)
        data = json.loads(document)
        self.assertEqual(data["schema_version"], 4)
        self.assertEqual(len(data["project"]["continuity_facts"]), 1)

        restored = self.service.load_project(document)
        self.assertEqual(project_to_dict(restored), project_to_dict(self.project))
        self.assertEqual(restored.continuity_facts[0], fact)

    def test_version_1_to_3_documents_import_with_empty_continuity_facts(self):
        version_1 = {
            "schema_version": 1,
            "project": {
                "project_id": "v1",
                "title": "Version One",
                "format": "screenplay",
                "characters": [],
                "locations": [],
                "scenes": [],
            },
        }
        version_2 = {
            "schema_version": 2,
            "project": {
                "project_id": "v2",
                "title": "Version Two",
                "format": "screenplay",
                "characters": [],
                "locations": [],
                "scenes": [],
            },
        }
        version_3 = {
            "schema_version": 3,
            "project": {
                "project_id": "v3",
                "title": "Version Three",
                "format": "screenplay",
                "characters": [],
                "relationships": [],
                "locations": [],
                "scenes": [],
            },
        }
        for data in (version_1, version_2, version_3):
            with self.subTest(version=data["schema_version"]):
                project = project_from_dict(data)
                self.assertEqual(project.continuity_facts, [])
                self.assertEqual(project_to_dict(project)["schema_version"], 4)

    def test_version_4_requires_continuity_array_and_rejects_dangling_facts(self):
        missing = {
            "schema_version": 4,
            "project": {
                "project_id": "v4",
                "title": "Missing Facts",
                "format": "screenplay",
                "characters": [],
                "relationships": [],
                "locations": [],
                "scenes": [],
            },
        }
        with self.assertRaisesRegex(ValueError, "continuity_facts array"):
            project_from_dict(missing)

        dangling = {
            "schema_version": 4,
            "project": {
                "project_id": "v4",
                "title": "Dangling Fact",
                "format": "screenplay",
                "characters": [],
                "relationships": [],
                "locations": [],
                "scenes": [],
                "continuity_facts": [{
                    "fact_id": "fact-1",
                    "character_id": "missing-character",
                    "scene_id": "missing-scene",
                    "key": "state",
                    "value": "unknown",
                    "story_order": 0,
                }],
            },
        }
        with self.assertRaisesRegex(ValueError, "character must belong"):
            project_from_json(json.dumps(dangling))


if __name__ == "__main__":
    unittest.main()
