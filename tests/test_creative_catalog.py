import json
import tempfile
import unittest
from pathlib import Path

from idiot.creative import FilmCatalog, FilmNotFoundError


class FilmCatalogTests(unittest.TestCase):
    def test_register_writes_root_catalog_and_resolves_existing_folder(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "Creative"
            (root / "Gaalam").mkdir(parents=True)
            catalog = FilmCatalog(root)

            resolved = catalog.register("Gaalam", "Gaalam")

            self.assertEqual(resolved, (root / "Gaalam").resolve())
            self.assertEqual(catalog.resolve("Gaalam"), resolved)
            self.assertEqual(catalog.list_films(), ("Gaalam",))
            data = json.loads((root / "film.json").read_text(encoding="utf-8"))
            self.assertEqual(data, {"films": {"Gaalam": "Gaalam"}})

    def test_register_does_not_create_a_missing_film_folder(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "Creative"
            catalog = FilmCatalog(root)

            with self.assertRaises(FileNotFoundError):
                catalog.register("Gaalam", "Gaalam")

            self.assertFalse((root / "Gaalam").exists())
            self.assertFalse((root / "film.json").exists())

    def test_resolve_unknown_film_raises_film_not_found(self):
        with tempfile.TemporaryDirectory() as temporary:
            catalog = FilmCatalog(temporary)

            with self.assertRaises(FilmNotFoundError):
                catalog.resolve("Unknown Film")

    def test_register_rejects_duplicate_names_and_folder_aliases(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "Gaalam").mkdir()
            (root / "Other").mkdir()
            catalog = FilmCatalog(root)
            catalog.register("Gaalam", "Gaalam")

            with self.assertRaisesRegex(ValueError, "already registered"):
                catalog.register("Gaalam", "Other")
            with self.assertRaisesRegex(ValueError, "another name"):
                catalog.register("Another Name", "Gaalam")

    def test_folder_paths_cannot_escape_catalogue_root(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            catalog = FilmCatalog(root)
            for folder in ("../outside", "/absolute", ".", "a/../b", r"a\\b"):
                with self.subTest(folder=folder):
                    with self.assertRaises(ValueError):
                        catalog.register("Unsafe", folder)

    def test_resolve_detects_missing_registered_directory(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "Gaalam").mkdir()
            catalog = FilmCatalog(root)
            catalog.register("Gaalam", "Gaalam")
            (root / "Gaalam").rmdir()

            with self.assertRaises(FileNotFoundError):
                catalog.resolve("Gaalam")

    def test_unregister_removes_entry_without_deleting_film_folder(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            folder = root / "Gaalam"
            folder.mkdir()
            catalog = FilmCatalog(root)
            catalog.register("Gaalam", "Gaalam")

            removed_path = catalog.unregister("Gaalam")

            self.assertEqual(removed_path, root / "Gaalam")
            self.assertTrue(folder.is_dir())
            self.assertEqual(catalog.list_films(), ())

    def test_rejects_malformed_catalogue_shape(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "film.json").write_text(
                json.dumps({"films": [], "other": "unexpected"}),
                encoding="utf-8",
            )
            catalog = FilmCatalog(root)

            with self.assertRaisesRegex(ValueError, "only a 'films' object"):
                catalog.list_films()


if __name__ == "__main__":
    unittest.main()
