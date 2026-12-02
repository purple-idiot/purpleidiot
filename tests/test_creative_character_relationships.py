import json
import unittest

from idiot.creative import (
    CharacterRelationship,
    CreativeService,
    RelationshipDirectionality,
    RelationshipType,
    project_from_dict,
    project_from_json,
    project_to_dict,
)


class CharacterRelationshipTests(unittest.TestCase):
    def setUp(self):
        self.service = CreativeService()
        self.project = self.service.create_project("Relationship Graph")
        self.mira = self.service.add_character(self.project, "Mira")
        self.arun = self.service.add_character(self.project, "Arun")

    def test_service_adds_directed_relationship_with_normalized_type(self):
        relationship = self.service.add_relationship(
            self.project,
            self.mira.character_id,
            self.arun.character_id,
            "family",
            "older sister",
            description="Mira is Arun's older sister.",
        )
        self.assertIs(relationship.relationship_type, RelationshipType.FAMILY)
        self.assertIs(
            relationship.directionality,
            RelationshipDirectionality.DIRECTED,
        )
        self.assertEqual(relationship.source_character_id, self.mira.character_id)
        self.assertEqual(relationship.target_character_id, self.arun.character_id)
        self.assertEqual(self.project.relationships, [relationship])

    def test_mutual_relationship_is_one_symmetric_edge(self):
        relationship = self.service.add_relationship(
            self.project,
            self.mira.character_id,
            self.arun.character_id,
            "friendship",
            "childhood friends",
            directionality="mutual",
        )
        self.assertIs(relationship.directionality, RelationshipDirectionality.MUTUAL)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.service.add_relationship(
                self.project,
                self.arun.character_id,
                self.mira.character_id,
                "friendship",
                "childhood friends",
                directionality="mutual",
            )
        self.assertEqual(len(self.project.relationships), 1)

    def test_directed_reverse_edges_are_distinct(self):
        self.service.add_relationship(
            self.project,
            self.mira.character_id,
            self.arun.character_id,
            "professional",
            "mentor",
        )
        reverse = self.service.add_relationship(
            self.project,
            self.arun.character_id,
            self.mira.character_id,
            "professional",
            "mentor",
        )
        self.assertEqual(len(self.project.relationships), 2)
        self.assertEqual(reverse.source_character_id, self.arun.character_id)

    def test_different_labels_can_describe_multiple_relationships(self):
        self.service.add_relationship(
            self.project,
            self.mira.character_id,
            self.arun.character_id,
            "family",
            "older sister",
        )
        self.service.add_relationship(
            self.project,
            self.mira.character_id,
            self.arun.character_id,
            "professional",
            "team lead",
        )
        self.assertEqual(len(self.project.relationships), 2)

    def test_invalid_relationships_are_rejected(self):
        invalid = (
            {"relationship_type": "unknown", "label": "friend"},
            {"relationship_type": "family", "label": " "},
            {"relationship_type": "family", "label": "friend", "directionality": "both"},
        )
        for kwargs in invalid:
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(ValueError):
                    CharacterRelationship(
                        source_character_id=self.mira.character_id,
                        target_character_id=self.arun.character_id,
                        **kwargs,
                    )
        with self.assertRaisesRegex(ValueError, "itself"):
            CharacterRelationship(
                source_character_id=self.mira.character_id,
                target_character_id=self.mira.character_id,
                relationship_type="family",
                label="self",
            )

    def test_relationships_must_reference_characters_in_the_project(self):
        other = self.service.create_project("Other")
        with self.assertRaisesRegex(ValueError, "belong to this project"):
            other.add_relationship(CharacterRelationship(
                source_character_id=self.mira.character_id,
                target_character_id=self.arun.character_id,
                relationship_type="friendship",
                label="friends",
            ))

    def test_duplicate_relationship_ids_are_rejected(self):
        relationship = CharacterRelationship(
            source_character_id=self.mira.character_id,
            target_character_id=self.arun.character_id,
            relationship_type="friendship",
            label="friends",
            relationship_id="relationship-1",
        )
        self.project.add_relationship(relationship)
        second = CharacterRelationship(
            source_character_id=self.arun.character_id,
            target_character_id=self.mira.character_id,
            relationship_type="friendship",
            label="different directed edge",
            relationship_id="relationship-1",
        )
        with self.assertRaisesRegex(ValueError, "already part"):
            self.project.add_relationship(second)

    def test_current_schema_round_trip_preserves_relationships(self):
        relationship = self.service.add_relationship(
            self.project,
            self.mira.character_id,
            self.arun.character_id,
            "romantic",
            "partners",
            description="They are married.",
            directionality="mutual",
        )
        document = self.service.save_project(self.project)
        data = json.loads(document)
        self.assertEqual(data["schema_version"], 6)
        self.assertEqual(len(data["project"]["relationships"]), 1)

        restored = self.service.load_project(document)
        self.assertEqual(project_to_dict(restored), project_to_dict(self.project))
        self.assertEqual(restored.relationships[0], relationship)

    def test_version_1_and_2_documents_import_with_empty_relationships(self):
        version_1 = {
            "schema_version": 1,
            "project": {
                "project_id": "project-v1",
                "title": "Legacy V1",
                "format": "screenplay",
                "characters": [],
                "locations": [],
                "scenes": [],
            },
        }
        version_2 = {
            "schema_version": 2,
            "project": {
                "project_id": "project-v2",
                "title": "Legacy V2",
                "format": "screenplay",
                "characters": [],
                "locations": [],
                "scenes": [{
                    "scene_id": "scene-v2",
                    "heading": "INT. ROOM - DAY",
                    "content": "Old scene.",
                    "elements": [],
                }],
            },
        }
        for data in (version_1, version_2):
            with self.subTest(version=data["schema_version"]):
                restored = project_from_dict(data)
                self.assertEqual(restored.relationships, [])
                self.assertEqual(project_to_dict(restored)["schema_version"], 6)

    def test_version_3_requires_relationships_array_and_rejects_dangling_edges(self):
        missing = {
            "schema_version": 3,
            "project": {
                "project_id": "project-v3",
                "title": "Missing Relationships",
                "format": "screenplay",
                "characters": [],
                "locations": [],
                "scenes": [],
            },
        }
        with self.assertRaisesRegex(ValueError, "relationships array"):
            project_from_dict(missing)

        dangling = {
            "schema_version": 3,
            "project": {
                "project_id": "project-v3",
                "title": "Dangling Relationship",
                "format": "screenplay",
                "characters": [],
                "locations": [],
                "scenes": [],
                "relationships": [{
                    "relationship_id": "rel-1",
                    "source_character_id": "missing-a",
                    "target_character_id": "missing-b",
                    "relationship_type": "friendship",
                    "label": "friends",
                    "directionality": "mutual",
                }],
            },
        }
        with self.assertRaisesRegex(ValueError, "belong to this project"):
            project_from_json(json.dumps(dangling))


if __name__ == "__main__":
    unittest.main()
