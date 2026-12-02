import json
import unittest

from idiot.creative import (
    CreativeService,
    SceneBeat,
    Shot,
    ShotType,
    StoryboardPanel,
    project_from_dict,
    project_from_json,
    project_to_dict,
)


class SceneBreakdownModelTests(unittest.TestCase):
    def setUp(self):
        self.service = CreativeService()
        self.project = self.service.create_project("Night Signal")
        self.mira = self.service.add_character(self.project, "Mira")

    def test_scene_beat_shot_and_storyboard_panel_models(self):
        beat = SceneBeat(
            description="Mira discovers the signal is coming from inside the station.",
            purpose="Reveal the central mystery.",
            character_ids=(self.mira.character_id,),
        )
        panel = StoryboardPanel(
            visual_description="Mira in silhouette, framed by the blinking signal monitor.",
            notes="Keep the monitor as the brightest point.",
        )
        shot = Shot(
            shot_type="close_up",
            description="A tight shot on Mira as she recognizes the signal.",
            framing="Tight close-up",
            camera_angle="Eye level",
            camera_movement="Slow push-in",
            beat_id=beat.beat_id,
            storyboard_panels=(panel,),
        )
        scene = self.service.add_scene(
            self.project,
            "INT. SIGNAL ROOM - NIGHT",
            "Mira studies the signal.",
            beats=(beat,),
            shots=(shot,),
        )
        self.assertEqual(scene.beats, (beat,))
        self.assertEqual(scene.shots, (shot,))
        self.assertIs(shot.shot_type, ShotType.CLOSE_UP)
        self.assertEqual(shot.storyboard_panels[0], panel)

    def test_invalid_model_fields_and_shot_types_are_rejected(self):
        with self.assertRaises(ValueError):
            SceneBeat(description=" ")
        with self.assertRaises(ValueError):
            Shot(shot_type="unknown", description="A shot.")
        with self.assertRaises(ValueError):
            StoryboardPanel(visual_description="")
        with self.assertRaises(ValueError):
            Shot(shot_type="wide", description="")
        with self.assertRaises(TypeError):
            SceneBeat(description="A beat.", character_ids=(42,))

    def test_scene_rejects_duplicate_beat_shot_and_panel_ids(self):
        beat_a = SceneBeat(description="Beat A", beat_id="same-beat")
        beat_b = SceneBeat(description="Beat B", beat_id="same-beat")
        with self.assertRaisesRegex(ValueError, "beat IDs"):
            self.service.add_scene(
                self.project,
                "INT. ROOM - DAY",
                "Legacy content.",
                beats=(beat_a, beat_b),
            )

        panel_a = StoryboardPanel("Panel A", panel_id="same-panel")
        panel_b = StoryboardPanel("Panel B", panel_id="same-panel")
        with self.assertRaisesRegex(ValueError, "panel IDs"):
            Shot("wide", "A wide shot.", storyboard_panels=(panel_a, panel_b))

        panel_c = StoryboardPanel("Panel C", panel_id="shared-panel")
        panel_d = StoryboardPanel("Panel D", panel_id="shared-panel")
        shot_a = Shot("wide", "A wide shot.", storyboard_panels=(panel_c,))
        shot_b = Shot("close_up", "A close-up.", storyboard_panels=(panel_d,))
        with self.assertRaisesRegex(ValueError, "panel IDs"):
            self.service.add_scene(
                self.project,
                "INT. ROOM - DAY",
                "Legacy content.",
                shots=(shot_a, shot_b),
            )

    def test_project_validates_beat_characters_and_shot_beat_references(self):
        beat = SceneBeat(
            description="Mira finds a clue.",
            character_ids=("missing-character",),
        )
        with self.assertRaisesRegex(ValueError, "beat characters"):
            self.service.add_scene(
                self.project,
                "INT. ROOM - DAY",
                "Legacy content.",
                beats=(beat,),
            )

        valid_beat = SceneBeat(description="Mira finds a clue.")
        shot = Shot(
            shot_type="insert",
            description="An insert of the clue.",
            beat_id="missing-beat",
        )
        with self.assertRaisesRegex(ValueError, "same scene"):
            self.service.add_scene(
                self.project,
                "INT. ROOM - DAY",
                "Legacy content.",
                beats=(valid_beat,),
                shots=(shot,),
            )

    def test_schema_v5_round_trip_preserves_breakdown_and_storyboard_data(self):
        beat = SceneBeat(
            description="Mira notices a second signal.",
            purpose="Escalate the mystery.",
            character_ids=(self.mira.character_id,),
        )
        panel = StoryboardPanel(
            visual_description="A second light begins blinking behind Mira.",
            notes="Use shallow depth of field.",
        )
        shot = Shot(
            shot_type=ShotType.OVER_THE_SHOULDER,
            description="Over Mira's shoulder toward the second monitor.",
            framing="Medium over-the-shoulder",
            camera_angle="Slight high angle",
            camera_movement="Static",
            beat_id=beat.beat_id,
            storyboard_panels=(panel,),
        )
        scene = self.service.add_scene(
            self.project,
            "INT. SIGNAL ROOM - NIGHT",
            "Mira sees the second signal.",
            beats=(beat,),
            shots=(shot,),
        )
        document = self.service.save_project(self.project)
        data = json.loads(document)
        self.assertEqual(data["schema_version"], 5)
        self.assertEqual(len(data["project"]["scenes"][0]["beats"]), 1)
        self.assertEqual(len(data["project"]["scenes"][0]["shots"][0]["storyboard_panels"]), 1)

        restored = self.service.load_project(document)
        self.assertEqual(project_to_dict(restored), project_to_dict(self.project))
        self.assertEqual(restored.scenes[0].beats, (beat,))
        self.assertEqual(restored.scenes[0].shots, (shot,))
        self.assertEqual(restored.scenes[0].content, scene.content)

    def test_version_1_through_4_imports_default_breakdown_to_empty(self):
        base = {
            "project_id": "legacy",
            "title": "Legacy",
            "format": "screenplay",
            "characters": [],
            "locations": [],
            "scenes": [],
        }
        documents = (
            {"schema_version": 1, "project": dict(base)},
            {"schema_version": 2, "project": dict(base)},
            {"schema_version": 3, "project": dict(base, relationships=[])},
            {
                "schema_version": 4,
                "project": dict(base, relationships=[], continuity_facts=[]),
            },
        )
        for data in documents:
            with self.subTest(version=data["schema_version"]):
                project = project_from_dict(data)
                self.assertEqual(project.scenes, [])
                self.assertEqual(project_to_dict(project)["schema_version"], 5)

    def test_version_5_requires_breakdown_arrays_and_rejects_unknown_types(self):
        missing = {
            "schema_version": 5,
            "project": {
                "project_id": "v5",
                "title": "Missing Breakdown",
                "format": "screenplay",
                "characters": [],
                "relationships": [],
                "continuity_facts": [],
                "locations": [],
                "scenes": [{
                    "scene_id": "scene-1",
                    "heading": "INT. ROOM - DAY",
                    "content": "Legacy content.",
                    "elements": [],
                }],
            },
        }
        with self.assertRaisesRegex(ValueError, "beats and shots arrays"):
            project_from_dict(missing)

        unknown_shot = {
            "schema_version": 5,
            "project": {
                "project_id": "v5",
                "title": "Unknown Shot",
                "format": "screenplay",
                "characters": [],
                "relationships": [],
                "continuity_facts": [],
                "locations": [],
                "scenes": [{
                    "scene_id": "scene-1",
                    "heading": "INT. ROOM - DAY",
                    "content": "Legacy content.",
                    "elements": [],
                    "beats": [],
                    "shots": [{
                        "shot_id": "shot-1",
                        "shot_type": "drone-follow",
                        "description": "A shot.",
                        "storyboard_panels": [],
                    }],
                }],
            },
        }
        with self.assertRaisesRegex(ValueError, "shot type"):
            project_from_json(json.dumps(unknown_shot))


if __name__ == "__main__":
    unittest.main()
