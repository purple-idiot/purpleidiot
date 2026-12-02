import unittest

from idiot.creative import (
    CreativeService,
    SceneBeat,
    Shot,
    StoryboardPanel,
    validate_scene_breakdown,
)


class SceneBreakdownValidationTests(unittest.TestCase):
    def setUp(self):
        self.service = CreativeService()
        self.project = self.service.create_project("Shot Validation")
        self.mira = self.service.add_character(self.project, "Mira")

    def _add_valid_scene(self):
        beat = SceneBeat(
            description="Mira discovers the hidden transmitter.",
            character_ids=(self.mira.character_id,),
        )
        panel = StoryboardPanel("Mira framed by the transmitter.")
        shot = Shot(
            "close_up",
            "A close-up as Mira recognizes the device.",
            beat_id=beat.beat_id,
            storyboard_panels=(panel,),
        )
        scene = self.service.add_scene(
            self.project,
            "INT. SIGNAL ROOM - NIGHT",
            "Mira studies the transmitter.",
            beats=(beat,),
            shots=(shot,),
        )
        return scene, beat, shot, panel

    def test_valid_scene_breakdown_has_no_issues(self):
        self._add_valid_scene()
        self.assertEqual(self.service.validate_scene_breakdown(self.project), ())

    def test_dangling_beat_character_and_shot_beat_are_reported(self):
        scene, beat, shot, panel = self._add_valid_scene()
        object.__setattr__(beat, "character_ids", ("missing-character",))
        object.__setattr__(shot, "beat_id", "missing-beat")

        issues = self.service.validate_scene_breakdown(self.project)
        codes = {issue.code for issue in issues}
        self.assertIn("dangling_beat_character", codes)
        self.assertIn("dangling_shot_beat", codes)
        self.assertTrue(all(issue.scene_id == scene.scene_id for issue in issues))

    def test_duplicate_ids_and_malformed_nested_records_are_reported(self):
        scene, beat, shot, panel = self._add_valid_scene()
        duplicate_beat = SceneBeat(
            description="Duplicate beat",
            beat_id=beat.beat_id,
        )
        object.__setattr__(scene, "beats", (beat, duplicate_beat, object()))

        duplicate_panel = StoryboardPanel(
            "Duplicate panel",
            panel_id=panel.panel_id,
        )
        second_shot = Shot(
            "wide",
            "A wide shot.",
            storyboard_panels=(duplicate_panel,),
        )
        object.__setattr__(scene, "shots", (shot, second_shot, object()))

        issues = self.service.validate_scene_breakdown(self.project)
        codes = {issue.code for issue in issues}
        self.assertIn("duplicate_scene_beat_id", codes)
        self.assertIn("invalid_scene_beat", codes)
        self.assertIn("duplicate_storyboard_panel_id", codes)
        self.assertIn("invalid_shot_record", codes)

    def test_invalid_shot_and_panel_fields_are_reported(self):
        scene, beat, shot, panel = self._add_valid_scene()
        object.__setattr__(shot, "shot_type", "unknown")
        object.__setattr__(panel, "visual_description", " ")
        issues = self.service.validate_scene_breakdown(self.project)
        self.assertIn(
            "invalid_shot_record",
            {issue.code for issue in issues},
        )
        self.assertIn(
            "invalid_storyboard_panel",
            {issue.code for issue in issues},
        )

    def test_validation_is_deterministic_and_does_not_mutate_data(self):
        scene, beat, shot, panel = self._add_valid_scene()
        object.__setattr__(shot, "beat_id", "missing-beat")
        before_beats = tuple(scene.beats)
        before_shots = tuple(scene.shots)
        first = self.service.validate_scene_breakdown(self.project)
        second = self.service.validate_scene_breakdown(self.project)
        self.assertEqual(first, second)
        self.assertEqual(tuple(scene.beats), before_beats)
        self.assertEqual(tuple(scene.shots), before_shots)

    def test_validator_requires_a_creative_project(self):
        with self.assertRaises(TypeError):
            validate_scene_breakdown("not a project")


if __name__ == "__main__":
    unittest.main()
