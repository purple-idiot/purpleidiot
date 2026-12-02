import json
import unittest

from idiot.creative import (
    CreativeService,
    ScreenplayElement,
    ScreenplayElementType,
    project_from_dict,
    project_from_json,
    project_to_dict,
)


class StructuredScreenplayElementTests(unittest.TestCase):
    def test_all_supported_element_kinds_are_normalized(self):
        for kind in (
            "action",
            "character",
            "dialogue",
            "parenthetical",
            "transition",
        ):
            with self.subTest(kind=kind):
                element = ScreenplayElement(kind=kind, text="Some text")
                self.assertIs(element.kind, ScreenplayElementType(kind))
                self.assertEqual(element.text, "Some text")

    def test_character_cue_can_resolve_name_from_project_character(self):
        service = CreativeService()
        project = service.create_project("Cue Resolution")
        character = service.add_character(project, "Mira")
        cue = ScreenplayElement(
            kind=ScreenplayElementType.CHARACTER,
            character_id=character.character_id,
        )
        scene = service.add_scene(
            project,
            "INT. SIGNAL ROOM - NIGHT",
            "Legacy scene text remains available.",
            elements=(cue,),
        )
        self.assertEqual(scene.elements, (cue,))
        self.assertEqual(scene.elements[0].character_id, character.character_id)

    def test_invalid_element_fields_are_rejected(self):
        invalid = (
            {"kind": "unknown", "text": "Text"},
            {"kind": "action", "text": "  "},
            {"kind": "dialogue", "text": "Hello", "character_id": "character-1"},
            {"kind": "character", "text": "", "character_id": ""},
        )
        for kwargs in invalid:
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(ValueError):
                    ScreenplayElement(**kwargs)
        with self.assertRaises(TypeError):
            ScreenplayElement(kind="action", text=42)

    def test_scene_elements_are_immutable_and_validated(self):
        element = ScreenplayElement("action", "A train arrives.")
        elements = [element]
        service = CreativeService()
        project = service.create_project("Immutable Elements")
        scene = service.add_scene(
            project,
            "EXT. PLATFORM - DAY",
            "Legacy scene content.",
            elements=elements,
        )
        elements.append(ScreenplayElement("action", "A whistle sounds."))
        self.assertEqual(scene.elements, (element,))
        with self.assertRaises((AttributeError, TypeError)):
            scene.elements[0].text = "changed"
        with self.assertRaises(TypeError):
            service.add_scene(
                project,
                "INT. CAB - DAY",
                "Legacy content.",
                elements=("not an element",),
            )

    def test_project_rejects_character_cue_from_another_project(self):
        service = CreativeService()
        first = service.create_project("First")
        second = service.create_project("Second")
        character = service.add_character(first, "Mira")
        cue = ScreenplayElement("character", character_id=character.character_id)
        with self.assertRaisesRegex(ValueError, "project character"):
            service.add_scene(
                second,
                "INT. ROOM - DAY",
                "Legacy content.",
                elements=(cue,),
            )

    def test_current_schema_round_trip_preserves_screenplay_elements(self):
        service = CreativeService()
        project = service.create_project("Structured Scene")
        character = service.add_character(project, "Mira")
        elements = (
            ScreenplayElement("action", "A train approaches."),
            ScreenplayElement("character", character_id=character.character_id),
            ScreenplayElement("parenthetical", "(quietly)"),
            ScreenplayElement("dialogue", "We are late."),
            ScreenplayElement("transition", "CUT TO:"),
        )
        scene = service.add_scene(
            project,
            "EXT. PLATFORM - NIGHT",
            "Legacy content stays preserved.",
            character_ids=(character.character_id,),
            elements=elements,
        )
        document = service.save_project(project)
        data = json.loads(document)
        self.assertEqual(data["schema_version"], 4)
        self.assertEqual(len(data["project"]["scenes"][0]["elements"]), 5)

        restored = service.load_project(document)
        self.assertEqual(project_to_dict(restored), project_to_dict(project))
        self.assertEqual(restored.scenes[0].scene_id, scene.scene_id)
        self.assertEqual(restored.scenes[0].elements, elements)
        self.assertEqual(restored.scenes[0].content, "Legacy content stays preserved.")

    def test_version_1_project_remains_loadable_without_rewriting_scene_content(self):
        version_1 = {
            "schema_version": 1,
            "project": {
                "project_id": "project-1",
                "title": "Legacy Project",
                "format": "screenplay",
                "characters": [],
                "locations": [],
                "scenes": [{
                    "scene_id": "scene-1",
                    "heading": "INT. ROOM - DAY",
                    "content": "An old free-form scene.",
                    "location_id": None,
                    "character_ids": [],
                    "metadata": {"source": "legacy"},
                }],
            },
        }
        project = project_from_dict(version_1)
        self.assertEqual(project.scenes[0].content, "An old free-form scene.")
        self.assertEqual(project.scenes[0].elements, ())
        self.assertEqual(project_to_dict(project)["schema_version"], 4)

    def test_version_2_requires_elements_array(self):
        version_2 = {
            "schema_version": 2,
            "project": {
                "project_id": "project-1",
                "title": "Incomplete",
                "format": "screenplay",
                "characters": [],
                "locations": [],
                "scenes": [{
                    "scene_id": "scene-1",
                    "heading": "INT. ROOM - DAY",
                    "content": "Legacy text.",
                }],
            },
        }
        with self.assertRaisesRegex(ValueError, "elements array"):
            project_from_dict(version_2)

    def test_unknown_schema_versions_and_element_kinds_fail_closed(self):
        with self.assertRaises(ValueError):
            project_from_json(json.dumps({"schema_version": 99, "project": {}}))
        version_2 = {
            "schema_version": 2,
            "project": {
                "project_id": "project-1",
                "title": "Unknown Element",
                "format": "screenplay",
                "characters": [],
                "locations": [],
                "scenes": [{
                    "scene_id": "scene-1",
                    "heading": "INT. ROOM - DAY",
                    "content": "Legacy text.",
                    "elements": [{"kind": "camera-angle", "text": "WIDE"}],
                }],
            },
        }
        with self.assertRaisesRegex(ValueError, "element kind"):
            project_from_dict(version_2)

    def test_fountain_export_formats_typed_elements_and_preserves_legacy_scenes(self):
        service = CreativeService()
        project = service.create_project("Night Signal")
        mira = service.add_character(project, "Mira")
        service.add_scene(
            project,
            "EXT. PLATFORM - NIGHT",
            "Legacy text is preserved in the project.",
            elements=(
                ScreenplayElement("action", "A train approaches through the fog."),
                ScreenplayElement("character", character_id=mira.character_id),
                ScreenplayElement("parenthetical", "quietly"),
                ScreenplayElement("dialogue", "We are late."),
                ScreenplayElement("transition", "cut to:"),
            ),
        )
        service.add_scene(
            project,
            "INT. TRAIN - NIGHT",
            "The doors close.",
        )

        screenplay = service.export_screenplay(project)
        self.assertEqual(
            screenplay,
            "NIGHT SIGNAL\n\n"
            "EXT. PLATFORM - NIGHT\n\n"
            "A train approaches through the fog.\n\n"
            "MIRA\n"
            "(quietly)\n"
            "We are late.\n\n"
            "> CUT TO:\n\n"
            "INT. TRAIN - NIGHT\n"
            "The doors close.\n",
        )

    def test_legacy_fountain_export_remains_unchanged(self):
        service = CreativeService()
        project = service.create_project("Night Signal")
        service.add_scene(
            project,
            "INT. SIGNAL ROOM - NIGHT",
            "A light flickers.",
        )
        self.assertEqual(
            service.export_screenplay(project),
            "NIGHT SIGNAL\n\nINT. SIGNAL ROOM - NIGHT\nA light flickers.\n",
        )

    def test_multiline_action_and_dialogue_preserve_authored_line_breaks(self):
        service = CreativeService()
        project = service.create_project("Line Breaks")
        service.add_scene(
            project,
            "INT. SIGNAL ROOM - NIGHT",
            "Legacy content.",
            elements=(
                ScreenplayElement("action", "The monitor flickers.\nA warning appears."),
                ScreenplayElement("character", "MIRA"),
                ScreenplayElement("dialogue", "We have a problem.\nA serious one."),
                ScreenplayElement("transition", "BURN TO WHITE."),
            ),
        )
        self.assertEqual(
            service.export_screenplay(project),
            "LINE BREAKS\n\n"
            "INT. SIGNAL ROOM - NIGHT\n\n"
            "The monitor flickers.\n"
            "A warning appears.\n\n"
            "MIRA\n"
            "We have a problem.\n"
            "A serious one.\n\n"
            "> BURN TO WHITE.\n",
        )

    def test_character_cue_uses_authored_name_when_no_project_reference_exists(self):
        service = CreativeService()
        project = service.create_project("Unregistered Character")
        service.add_scene(
            project,
            "INT. ROOM - DAY",
            "Legacy content.",
            elements=(
                ScreenplayElement("character", "MYSTERIOUS VOICE"),
                ScreenplayElement("dialogue", "Who is there?"),
            ),
        )
        screenplay = service.export_screenplay(project)
        self.assertIn("MYSTERIOUS VOICE\nWho is there?", screenplay)

    def test_schema_version_requires_an_integer_not_boolean_or_float(self):
        for schema_version in (True, 1.0, 2.0):
            with self.subTest(schema_version=schema_version):
                with self.assertRaises(ValueError):
                    project_from_dict({
                        "schema_version": schema_version,
                        "project": {},
                    })


if __name__ == "__main__":
    unittest.main()
