import json
import tempfile
import unittest
from pathlib import Path

from idiot.creative import (
    Character,
    CreativeProject,
    CreativeWorkspace,
    FILM_DEPARTMENTS,
)


class CreativeWorkspaceTests(unittest.TestCase):
    def test_create_workspace_builds_departments_and_persists_project(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "Gaalam"
            project = CreativeProject(title="Gaalam", format="film")

            workspace = CreativeWorkspace.create(
                project,
                root,
                departments=FILM_DEPARTMENTS,
            )

            self.assertTrue(workspace.project_file.is_file())
            self.assertTrue(workspace.manifest_file.is_file())
            for department in FILM_DEPARTMENTS:
                self.assertTrue((root / department).is_dir())

            manifest = json.loads(workspace.manifest_file.read_text(encoding="utf-8"))
            self.assertEqual(manifest["project_id"], project.project_id)
            self.assertEqual(manifest["departments"], list(FILM_DEPARTMENTS))

    def test_open_and_reload_preserve_existing_creative_project_data(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "Round Trip"
            project = CreativeProject(title="Round Trip", format="film")
            character = project.add_character(
                Character(name="Mira", description="Engineer")
            )
            workspace = CreativeWorkspace.create(
                project,
                root,
                departments=FILM_DEPARTMENTS,
            )

            opened = CreativeWorkspace.open(root)
            self.assertEqual(opened.project.project_id, project.project_id)
            self.assertEqual(
                opened.project.characters[0].character_id,
                character.character_id,
            )

            opened.project.title = "Round Trip Updated"
            opened.save()
            workspace.reload()
            self.assertEqual(workspace.project.title, "Round Trip Updated")

    def test_create_refuses_to_use_non_empty_directory(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "Existing"
            root.mkdir()
            marker = root / "keep.txt"
            marker.write_text("do not overwrite", encoding="utf-8")

            with self.assertRaises(FileExistsError):
                CreativeWorkspace.create(CreativeProject(title="Existing"), root)

            self.assertEqual(marker.read_text(encoding="utf-8"), "do not overwrite")

    def test_department_paths_must_not_escape_workspace(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "Unsafe"
            for invalid in ("../outside", ".", "/absolute", "project.json", "project.json/cache", "workspace.json/cache"):
                with self.subTest(invalid=invalid):
                    with self.assertRaises(ValueError):
                        CreativeWorkspace.create(
                            CreativeProject(title="Unsafe"),
                            root,
                            departments=(invalid,),
                        )

    def test_open_rejects_department_symlink_that_escapes_workspace(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            root = base / "Workspace"
            outside = base / "Outside"
            outside.mkdir()
            CreativeWorkspace.create(CreativeProject(title="Symlink"), root)
            (root / "assets").rmdir()
            try:
                (root / "assets").symlink_to(outside, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("directory symlinks are unavailable on this platform")

            with self.assertRaisesRegex(ValueError, "escapes workspace root"):
                CreativeWorkspace.open(root)

    def test_save_rejects_incompatible_existing_manifest_without_overwriting_project(self):
        invalid_manifests = (
            ("workspace_schema_version", 999),
            ("project_file", "other.json"),
        )
        for field, value in invalid_manifests:
            with self.subTest(field=field), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary) / "Workspace"
                workspace = CreativeWorkspace.create(
                    CreativeProject(title="Original"),
                    root,
                )
                original_project = workspace.project_file.read_text(encoding="utf-8")
                manifest = json.loads(workspace.manifest_file.read_text(encoding="utf-8"))
                manifest[field] = value
                workspace.manifest_file.write_text(json.dumps(manifest), encoding="utf-8")
                workspace.project.title = "Must Not Be Written"

                with self.assertRaises(ValueError):
                    workspace.save()

                self.assertEqual(
                    workspace.project_file.read_text(encoding="utf-8"),
                    original_project,
                )

    def test_open_rejects_manifest_for_a_different_project(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "Mismatch"
            CreativeWorkspace.create(CreativeProject(title="Mismatch"), root)

            manifest = json.loads((root / "workspace.json").read_text(encoding="utf-8"))
            manifest["project_id"] = "another-project"
            (root / "workspace.json").write_text(
                json.dumps(manifest),
                encoding="utf-8",
            )

            with self.assertRaisesRegex(ValueError, "project_id"):
                CreativeWorkspace.open(root)


if __name__ == "__main__":
    unittest.main()
