"""Filesystem-backed Creative project workspaces.

A workspace keeps the existing CreativeProject JSON format intact while adding
a small manifest that describes the project directory layout.
"""

import json
import os
import tempfile
from pathlib import Path, PurePosixPath, PureWindowsPath

from .models import CreativeProject
from .serialization import project_from_json, project_to_json


_WORKSPACE_SCHEMA_VERSION = 1
_MANIFEST_FILENAME = "workspace.json"
_PROJECT_FILENAME = "project.json"

DEFAULT_DEPARTMENTS = (
    "assets",
    "boards",
    "exports",
)

FILM_DEPARTMENTS = (
    "assets",
    "audio",
    "backgrounds",
    "characters",
    "certification",
    "exports",
    "logo",
    "lyrics",
    "music",
    "postproduction",
    "prerelease",
    "release",
    "scenes",
    "screenplay",
    "titles",
    "video",
)


def _normalize_departments(departments):
    if isinstance(departments, (str, bytes)):
        raise TypeError("departments must be an iterable of relative directory names")
    try:
        values = tuple(departments)
    except TypeError as exc:
        raise TypeError("departments must be an iterable of relative directory names") from exc

    normalized = []
    reserved_roots = (_MANIFEST_FILENAME, _PROJECT_FILENAME)
    for value in values:
        if not isinstance(value, str) or not value.strip():
            raise ValueError("department names must be non-empty strings")
        raw = value.strip()
        posix_path = PurePosixPath(raw)
        windows_path = PureWindowsPath(raw)
        if (
            raw in (".", "..")
            or posix_path.is_absolute()
            or windows_path.is_absolute()
            or windows_path.drive
            or "\\" in raw
            or any(part in ("", ".", "..") for part in posix_path.parts)
        ):
            raise ValueError("department names must be safe relative paths")
        name = posix_path.as_posix()
        # Reject both exact metadata filenames and descendants such as
        # "project.json/cache", which would make the metadata file path a
        # directory and cause persistence to fail after creating folders.
        if posix_path.parts[0] in reserved_roots:
            raise ValueError("department name is reserved")
        if name not in normalized:
            normalized.append(name)
    return tuple(normalized)


def _department_path(root, department):
    """Return a department path only when symlinks keep it inside the workspace."""
    root = Path(root).resolve()
    candidate = root / Path(department)
    resolved = candidate.resolve()
    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise ValueError("workspace department path escapes workspace root") from exc
    return candidate

def _validate_manifest(manifest, project_id):
    """Validate the existing workspace contract before allowing a save."""
    if not isinstance(manifest, dict):
        raise ValueError("existing workspace manifest is invalid")
    if type(manifest.get("workspace_schema_version")) is not int:
        raise ValueError("invalid Creative workspace schema version")
    if manifest.get("workspace_schema_version") != _WORKSPACE_SCHEMA_VERSION:
        raise ValueError("unsupported Creative workspace schema version")
    if manifest.get("project_file") != _PROJECT_FILENAME:
        raise ValueError("workspace manifest project_file is unsupported")
    if manifest.get("project_id") != project_id:
        raise ValueError("workspace manifest project_id does not match the current Creative project")
    departments = manifest.get("departments")
    if not isinstance(departments, list):
        raise ValueError("workspace manifest departments must be an array")
    return _normalize_departments(departments)


def _write_workspace_documents(workspace):
    manifest = {
        "workspace_schema_version": _WORKSPACE_SCHEMA_VERSION,
        "project_id": workspace.project.project_id,
        "project_file": _PROJECT_FILENAME,
        "departments": list(workspace.departments),
    }
    _atomic_write(workspace.project_file, project_to_json(workspace.project) + "\n")
    _atomic_write(
        workspace.manifest_file,
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
    )


def _atomic_write(path, content):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = tempfile.NamedTemporaryFile(
        mode="w",
        encoding="utf-8",
        newline="\n",
        dir=str(path.parent),
        prefix="." + path.name + ".",
        suffix=".tmp",
        delete=False,
    )
    temporary_path = Path(handle.name)
    try:
        with handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(str(temporary_path), str(path))
    except Exception:
        try:
            temporary_path.unlink()
        except OSError:
            pass
        raise


class CreativeWorkspace:
    """A persistent directory around an existing CreativeProject.

    The domain project's serialized document remains in project.json.
    workspace.json records the workspace schema and department folders.
    Media binaries are stored as files and referenced by the project's asset
    records; they are never embedded in either JSON document.
    """

    def __init__(self, project, root_path, departments=DEFAULT_DEPARTMENTS):
        if not isinstance(project, CreativeProject):
            raise TypeError("project must be a CreativeProject instance")
        if not isinstance(root_path, (str, os.PathLike)):
            raise TypeError("root_path must be a filesystem path")
        self.project = project
        self.root_path = Path(root_path).expanduser().resolve()
        self.departments = _normalize_departments(departments)

    @property
    def project_file(self):
        return self.root_path / _PROJECT_FILENAME

    @property
    def manifest_file(self):
        return self.root_path / _MANIFEST_FILENAME

    @classmethod
    def create(cls, project, root_path, *, departments=DEFAULT_DEPARTMENTS):
        workspace = cls(project, root_path, departments)
        root = workspace.root_path
        if root.exists():
            if not root.is_dir():
                raise NotADirectoryError(str(root))
            if any(root.iterdir()):
                raise FileExistsError("workspace directory must be empty before creation")
        root.mkdir(parents=True, exist_ok=True)

        for department in workspace.departments:
            _department_path(root, department).mkdir(parents=True, exist_ok=True)

        # Creation has already verified an empty destination and created the
        # declared department directories. Persist directly rather than calling
        # save(), whose first-save guard correctly rejects unrelated contents.
        _write_workspace_documents(workspace)
        return workspace

    @classmethod
    def open(cls, root_path):
        if not isinstance(root_path, (str, os.PathLike)):
            raise TypeError("root_path must be a filesystem path")
        root = Path(root_path).expanduser().resolve()
        project_file = root / _PROJECT_FILENAME
        manifest_file = root / _MANIFEST_FILENAME
        if not project_file.is_file() or not manifest_file.is_file():
            raise FileNotFoundError("directory is not a Creative workspace")

        try:
            manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise ValueError("invalid Creative workspace manifest") from exc

        project = project_from_json(project_file.read_text(encoding="utf-8"))
        departments = _validate_manifest(manifest, project.project_id)

        workspace = cls(project, root, departments)
        for department in workspace.departments:
            if not _department_path(root, department).is_dir():
                raise ValueError("workspace department directory is missing: " + department)
        return workspace

    def save(self):
        """Atomically persist the project document and workspace manifest."""
        if self.root_path.exists() and not self.root_path.is_dir():
            raise NotADirectoryError(str(self.root_path))
        self.root_path.mkdir(parents=True, exist_ok=True)

        if self.project_file.exists() or self.manifest_file.exists():
            if not self.project_file.is_file() or not self.manifest_file.is_file():
                raise FileExistsError("workspace contains an incomplete project record")
            try:
                existing_manifest = json.loads(
                    self.manifest_file.read_text(encoding="utf-8")
                )
            except (OSError, ValueError) as exc:
                raise ValueError("existing workspace manifest is invalid") from exc
            _validate_manifest(existing_manifest, self.project.project_id)
        elif any(self.root_path.iterdir()):
            raise FileExistsError("workspace directory must be empty before first save")

        for department in self.departments:
            _department_path(self.root_path, department).mkdir(parents=True, exist_ok=True)

        manifest = {
            "workspace_schema_version": _WORKSPACE_SCHEMA_VERSION,
            "project_id": self.project.project_id,
            "project_file": _PROJECT_FILENAME,
            "departments": list(self.departments),
        }
        _atomic_write(self.project_file, project_to_json(self.project) + "\n")
        _atomic_write(
            self.manifest_file,
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        )
        return self

    def reload(self):
        """Reload project data from disk into this workspace instance."""
        restored = self.open(self.root_path)
        self.project = restored.project
        self.departments = restored.departments
        return self
