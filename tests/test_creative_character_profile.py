import unittest

from idiot.creative import Character, CreativeProject, CreativeService
from idiot.creative.serialization import project_from_dict, project_to_dict


class CharacterProfileTests(unittest.TestCase):
    def test_character_stores_canonical_profile_fields(self):
        character = Character(
            name="Mira",
            description="Lead engineer",
            appearance="Short dark hair, practical clothing",
            personality="Observant and decisive",
            background="Former railway systems engineer",
            role="Protagonist",
            behaviour="Studies a room before speaking",
        )
        self.assertEqual(character.appearance, "Short dark hair, practical clothing")
        self.assertEqual(character.personality, "Observant and decisive")
        self.assertEqual(character.background, "Former railway systems engineer")
        self.assertEqual(character.role, "Protagonist")
        self.assertEqual(character.behaviour, "Studies a room before speaking")

    def test_profile_round_trips_through_schema_v9(self):
        project = CreativeProject(title="Gaalam", format="film")
        character = project.add_character(Character(
            name="Mira",
            appearance="Short dark hair",
            personality="Observant",
            background="Engineer",
            role="Protagonist",
            behaviour="Speaks carefully",
        ))
        document = project_to_dict(project)
        self.assertEqual(document["schema_version"], 9)
        restored = project_from_dict(document)
        self.assertEqual(restored.characters[0], character)

    def test_schema_v8_character_documents_remain_readable(self):
        project = CreativeProject(title="Legacy")
        project.add_character(Character(name="Arun", description="Detective"))
        document = project_to_dict(project)
        document["schema_version"] = 8
        for item in document["project"]["characters"]:
            for key in ("appearance", "personality", "background", "role", "behaviour"):
                item.pop(key, None)
        restored = project_from_dict(document)
        self.assertEqual(restored.characters[0].name, "Arun")
        self.assertEqual(restored.characters[0].appearance, "")
        self.assertEqual(restored.characters[0].behaviour, "")

    def test_service_accepts_character_profile_fields(self):
        project = CreativeProject(title="Service")
        character = CreativeService().add_character(
            project,
            "Mira",
            appearance="Tall silhouette",
            personality="Calm",
            background="Engineer",
            role="Lead",
            behaviour="Methodical",
        )
        self.assertEqual(character.role, "Lead")
        self.assertEqual(character.behaviour, "Methodical")

    def test_profile_fields_must_be_strings(self):
        with self.assertRaisesRegex(TypeError, "appearance"):
            Character(name="Invalid", appearance=None)


if __name__ == "__main__":
    unittest.main()
