"""Root-level catalogue of developer-created Creative films.

The catalogue maps designer-facing film names to project directories. It does
not create projects; it only registers and resolves existing project folders.
"""

import json
import os
import tempfile
import threading
from pathlib import Path, PurePosixPath, PureWindowsPath


_CATALOG_FILENAME = "film.json"
_CATALOG_SCHEMA = {"films": {}}


class FilmNotFoundError(LookupError):
    """Raised when a film name is not registered in the root film catalogue."""


class FilmCatalog:
    """Read and update a root-level film.json name-to-folder catalogue.

    Example film.json::

        {
          "films": {
            "Gaalam": "Gaalam",
            "LTX Test": "LTX_Test"
          }
        }

    Film folders must already exist before they can be registered.
    """

    def __init__(self, root_path):
        if not isinstance(root_path, (str, os.PathLike)):
            raise TypeError("root_path must be a filesystem path")
        self.root_path = Path(root_path).expanduser().resolve()
        self.catalog_file = self.root_path / _CATALOG_FILENAME
        self._lock = threading.RLock()

    @staticmethod
    def _validate_name(name):
        if not isinstance(name, str):
            raise TypeError("film name must be a string")
        if not name.strip():
            raise ValueError("film name must not be empty")
        return name.strip()

    @staticmethod
    def _validate_folder(folder):
        if not isinstance(folder, (str, os.PathLike)):
            raise TypeError("film folder must be a relative path")
        raw = os.fspath(folder)
        if not isinstance(raw, str) or not raw.strip():
            raise ValueError("film folder must be a non-empty relative path")
        posix = PurePosixPath(raw)
        windows = PureWindowsPath(raw)
        if (
            posix.is_absolute()
            or windows.is_absolute()
            or windows.drive
            or "\\\\" in raw
            or any(part in ("", ".", "..") for part in posix.parts)
        ):
            raise ValueError("film folder must be a safe relative path")
        return posix.as_posix()

    def _read(self):
        if not self.catalog_file.exists():
            return {"films": {}}
        try:
            data = json.loads(self.catalog_file.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise ValueError("film.json is not valid JSON") from exc
        if not isinstance(data, dict) or set(data) != {"films"}:
            raise ValueError("film.json must contain only a 'films' object")
        films = data["films"]
        if not isinstance(films, dict):
            raise ValueError("film.json 'films' value must be an object")
        normalized = {}
        for name, folder in films.items():
            valid_name = self._validate_name(name)
            valid_folder = self._validate_folder(folder)
            if valid_name in normalized:
                raise ValueError("film.json contains duplicate film names")
            normalized[valid_name] = valid_folder
        return {"films": normalized}

    def _write(self, data):
        self.root_path.mkdir(parents=True, exist_ok=True)
        handle = tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="\\n",
            dir=str(self.root_path),
            prefix=".film.",
            suffix=".tmp",
            delete=False,
        )
        temporary = Path(handle.name)
        try:
            with handle:
                json.dump(data, handle, ensure_ascii=False, indent=2, sort_keys=True)
                handle.write("\\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(str(temporary), str(self.catalog_file))
        except Exception:
            try:
                temporary.unlink()
            except OSError:
                pass
            raise

    def register(self, name, folder):
        """Register an existing film folder under its designer-facing name."""
        name = self._validate_name(name)
        folder = self._validate_folder(folder)
        with self._lock:
            target = (self.root_path / folder).resolve()
            try:
                target.relative_to(self.root_path)
            except ValueError as exc:
                raise ValueError("film folder must remain inside the catalogue root") from exc
            if not target.is_dir():
                raise FileNotFoundError("film folder does not exist: " + folder)
            data = self._read()
            existing = data["films"].get(name)
            if existing is not None and existing != folder:
                raise ValueError("film name is already registered to another folder")
            for existing_name, existing_folder in data["films"].items():
                if existing_name != name and existing_folder == folder:
                    raise ValueError("film folder is already registered under another name")
            data["films"][name] = folder
            self._write(data)
        return target

    def unregister(self, name):
        """Remove a catalogue entry without deleting its film directory."""
        name = self._validate_name(name)
        with self._lock:
            data = self._read()
            if name not in data["films"]:
                raise FilmNotFoundError("film does not exist: " + name)
            folder = data["films"].pop(name)
            self._write(data)
        return self.root_path / folder

    def list_films(self):
        """Return registered film names in catalogue order."""
        with self._lock:
            return tuple(self._read()["films"].keys())

    def resolve(self, name):
        """Resolve a registered film name to its existing project directory."""
        name = self._validate_name(name)
        with self._lock:
            data = self._read()
            folder = data["films"].get(name)
            if folder is None:
                raise FilmNotFoundError("film does not exist: " + name)
            target = (self.root_path / folder).resolve()
            try:
                target.relative_to(self.root_path)
            except ValueError as exc:
                raise ValueError("registered film folder escapes catalogue root") from exc
            if not target.is_dir():
                raise FileNotFoundError("registered film folder is missing: " + folder)
            return target
