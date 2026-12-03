import json
import unittest

from idiot.creative import (
    CreativeService,
    ScreenplayElement,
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
        self.assertEqual(data["schema_version"], 9)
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
                self.assertEqual(project_to_dict(project)["schema_version"], 9)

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

    def test_declared_beat_shot_and_panel_order_survives_json_round_trip(self):
        beat_second = SceneBeat(description="Second authored beat.")
        beat_first = SceneBeat(description="First authored beat.")
        panel_b = StoryboardPanel("Second panel.")
        panel_a = StoryboardPanel("First panel.")
        shot_second = Shot(
            "close_up",
            "Second authored shot.",
            beat_id=beat_second.beat_id,
            storyboard_panels=(panel_b, panel_a),
        )
        shot_first = Shot(
            "wide",
            "First authored shot.",
            beat_id=beat_first.beat_id,
        )
        scene = self.service.add_scene(
            self.project,
            "INT. CONTROL ROOM - NIGHT",
            "Mira studies the display.",
            beats=(beat_second, beat_first),
            shots=(shot_second, shot_first),
        )
        restored = self.service.load_project(self.service.save_project(self.project))
        restored_scene = restored.scenes[0]
        self.assertEqual(
            [beat.beat_id for beat in restored_scene.beats],
            [beat_second.beat_id, beat_first.beat_id],
        )
        self.assertEqual(
            [shot.shot_id for shot in restored_scene.shots],
            [shot_second.shot_id, shot_first.shot_id],
        )
        self.assertEqual(
            [panel.panel_id for panel in restored_scene.shots[0].storyboard_panels],
            [panel_b.panel_id, panel_a.panel_id],
        )
        self.assertEqual(scene.beats, restored_scene.beats)

    def test_fountain_export_does_not_append_production_breakdown_data(self):
        beat = SceneBeat(description="A beat that belongs only to production planning.")
        panel = StoryboardPanel("A storyboard frame description.")
        shot = Shot(
            "wide",
            "A production-only wide shot description.",
            beat_id=beat.beat_id,
            storyboard_panels=(panel,),
        )
        self.service.add_scene(
            self.project,
            "INT. SIGNAL ROOM - NIGHT",
            "Mira studies the signal.",
            beats=(beat,),
            shots=(shot,),
        )
        screenplay = self.service.export_screenplay(self.project)
        self.assertEqual(
            screenplay,
            "NIGHT SIGNAL\n\nINT. SIGNAL ROOM - NIGHT\nMira studies the signal.\n",
        )
        self.assertNotIn("production-only", screenplay)
        self.assertNotIn("storyboard frame", screenplay)
        self.assertNotIn("production planning", screenplay)

    def test_schema_v5_round_trip_preserves_screenplay_relationship_continuity_and_breakdown(self):
        arun = self.service.add_character(self.project, "Arun")
        relationship = self.service.add_relationship(
            self.project,
            self.mira.character_id,
            arun.character_id,
            "friendship",
            "childhood friends",
            directionality="mutual",
        )
        beat = SceneBeat(
            description="Mira realizes Arun has known about the signal.",
            character_ids=(self.mira.character_id, arun.character_id),
        )
        panel = StoryboardPanel(
            "Mira turns toward Arun as the monitor flashes behind him."
        )
        shot = Shot(
            "over_the_shoulder",
            "Frame Arun over Mira's shoulder.",
            beat_id=beat.beat_id,
            storyboard_panels=(panel,),
        )
        scene = self.service.add_scene(
            self.project,
            "INT. SIGNAL ROOM - NIGHT",
            "Mira turns to Arun.",
            character_ids=(self.mira.character_id, arun.character_id),
            elements=(
                ScreenplayElement(
                    "character",
                    character_id=self.mira.character_id,
                ),
                ScreenplayElement("dialogue", "You knew."),
            ),
            beats=(beat,),
            shots=(shot,),
        )
        fact = self.service.add_continuity_fact(
            self.project,
            self.mira.character_id,
            scene.scene_id,
            "knows.signal_source",
            "true",
            40,
        )

        restored = self.service.load_project(self.service.save_project(self.project))
        self.assertEqual(project_to_dict(restored), project_to_dict(self.project))
        self.assertEqual(restored.relationships[0], relationship)
        self.assertEqual(restored.continuity_facts[0], fact)
        self.assertEqual(restored.scenes[0].elements, scene.elements)
        self.assertEqual(restored.scenes[0].beats, (beat,))
        self.assertEqual(restored.scenes[0].shots, (shot,))


if __name__ == "__main__":
    unittest.main()
