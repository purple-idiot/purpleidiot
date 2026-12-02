import hashlib
import json
import mimetypes
import os
import re
import shutil
import stat
import tempfile
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import Optional, Tuple

from .models import CreativeProject, MediaAssetCategory
from .otio_adapter import OpenTimelineIOAdapter
from .storage import AssetStorage
from .timeline_validation import validate_timeline


_PACKAGE_FORMAT = "purple-idot-production-package"
_PACKAGE_SCHEMA_VERSION = 1
_CHUNK_SIZE = 1024 * 1024
_MAX_MANIFEST_BYTES = 10 * 1024 * 1024
_SHA256_PATTERN = re.compile(r"^[0-9a-f]{64}$")


class PackageIntegrityError(ValueError):
    """Raised when a production package is unsafe, incomplete, or corrupted."""


@dataclass(frozen=True)
class ProductionPackageAsset:
    asset_id: str
    display_name: str
    category: MediaAssetCategory
    mime_type: Optional[str]
    relative_path: str
    byte_size: int
    checksum_sha256: str


@dataclass(frozen=True)
class ProductionPackage:
    root_path: str
    project_id: str
    sequence_id: str
    timeline_path: str
    assets: Tuple[ProductionPackageAsset, ...]

    def asset_path(self, asset_id):
        for asset in self.assets:
            if asset.asset_id == asset_id:
                relative = _safe_relative_path(asset.relative_path)
                return os.path.join(self.root_path, *relative.parts)
        raise KeyError(asset_id)


def _valid_identifier(value, label):
    if not isinstance(value, str) or not value.strip():
        raise PackageIntegrityError("{} must be a non-empty string".format(label))
    return value


def _valid_size(value, label):
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise PackageIntegrityError("{} must be a non-negative integer".format(label))
    return value


def _valid_digest(value, label):
    if not isinstance(value, str) or not _SHA256_PATTERN.fullmatch(value):
        raise PackageIntegrityError("{} must be a lowercase SHA-256 digest".format(label))
    return value


def _safe_relative_path(value):
    if not isinstance(value, str) or not value.strip():
        raise PackageIntegrityError("package paths must be non-empty relative paths")
    if "\\" in value or value.startswith("/"):
        raise PackageIntegrityError("package paths must use relative POSIX separators")
    path = PurePosixPath(value)
    if not path.parts or path.is_absolute() or any(part in ("", ".", "..") for part in path.parts):
        raise PackageIntegrityError("package path contains an unsafe segment")
    if ":" in path.parts[0]:
        raise PackageIntegrityError("package path must not contain a drive or URI scheme")
    return path


def _confined_file(root, relative_path):
    relative = _safe_relative_path(relative_path)
    root_real = os.path.realpath(root)
    candidate = os.path.abspath(os.path.join(root_real, *relative.parts))
    if os.path.commonpath((root_real, candidate)) != root_real:
        raise PackageIntegrityError("package path escapes the package root")
    current = root_real
    for part in relative.parts:
        current = os.path.join(current, part)
        if os.path.islink(current):
            raise PackageIntegrityError("package paths must not traverse symbolic links")
    try:
        info = os.lstat(candidate)
    except OSError as exc:
        raise PackageIntegrityError("package file is missing or inaccessible") from exc
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise PackageIntegrityError("package entry must be a private regular file")
    return candidate


def _digest_file(path):
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
    try:
        descriptor = os.open(path, flags)
    except OSError as exc:
        raise PackageIntegrityError("package file could not be opened safely") from exc
    digest = hashlib.sha256()
    size = 0
    try:
        info = os.fstat(descriptor)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise PackageIntegrityError("package entry must be a private regular file")
        with os.fdopen(descriptor, "rb") as stream:
            while True:
                chunk = stream.read(_CHUNK_SIZE)
                if not chunk:
                    break
                digest.update(chunk)
                size += len(chunk)
    except Exception:
        try:
            os.close(descriptor)
        except OSError:
            pass
        raise
    return size, digest.hexdigest()


def _extension_for(asset):
    extension = os.path.splitext(asset.display_name)[1].lower()
    if extension and re.fullmatch(r"\.[a-z0-9]{1,8}", extension):
        return extension
    return mimetypes.guess_extension(asset.mime_type or "") or ".bin"


def _write_asset(store, storage_key, destination):
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    flags |= getattr(os, "O_BINARY", 0)
    flags |= getattr(os, "O_NOFOLLOW", 0)
    digest = hashlib.sha256()
    size = 0
    try:
        with store.open(storage_key) as source:
            descriptor = os.open(destination, flags, 0o600)
            with os.fdopen(descriptor, "wb") as target:
                while True:
                    chunk = source.read(_CHUNK_SIZE)
                    if chunk == b"":
                        break
                    if not isinstance(chunk, (bytes, bytearray, memoryview)):
                        raise TypeError("asset storage must return binary data")
                    data = bytes(chunk)
                    target.write(data)
                    digest.update(data)
                    size += len(data)
                target.flush()
                os.fsync(target.fileno())
    except Exception:
        try:
            os.unlink(destination)
        except OSError:
            pass
        raise
    return size, digest.hexdigest()


def create_production_package(
    project,
    sequence_id,
    storage_providers,
    destination,
    *,
    otio_adapter=None,
):
    """Create an atomic portable directory package from a project sequence snapshot."""
    if not isinstance(project, CreativeProject):
        raise TypeError("project must be a CreativeProject instance")
    _valid_identifier(sequence_id, "sequence_id")
    if not isinstance(storage_providers, dict):
        raise TypeError("storage_providers must map provider IDs to AssetStorage instances")
    if not isinstance(destination, (str, os.PathLike)) or not os.fspath(destination).strip():
        raise ValueError("destination must be a non-empty filesystem path")

    sequence = next(
        (item for item in project.sequences if item.sequence_id == sequence_id),
        None,
    )
    if sequence is None:
        raise PackageIntegrityError("requested sequence does not exist in the project")
    issues = validate_timeline(project)
    if issues:
        raise PackageIntegrityError(
            "project timeline validation failed: {}".format(issues[0].code)
        )

    asset_by_id = {asset.asset_id: asset for asset in project.assets}
    referenced_ids = sorted({
        clip.asset_id
        for track in sequence.tracks
        for clip in track.clips
    })
    missing_ids = [asset_id for asset_id in referenced_ids if asset_id not in asset_by_id]
    if missing_ids:
        raise PackageIntegrityError("sequence references an asset outside the project")

    requested_destination = os.path.abspath(os.path.expanduser(os.fspath(destination)))
    parent = os.path.realpath(os.path.dirname(requested_destination) or os.curdir)
    os.makedirs(parent, exist_ok=True)
    final_path = os.path.join(parent, os.path.basename(requested_destination))
    if os.path.lexists(final_path):
        raise FileExistsError("production package destination already exists")

    temporary_path = tempfile.mkdtemp(prefix=".purple-idot-package-", dir=parent)
    renamed = False
    try:
        media_directory = os.path.join(temporary_path, "media")
        os.mkdir(media_directory)
        package_assets = []
        asset_urls = {}

        for asset_id in referenced_ids:
            asset = asset_by_id[asset_id]
            if asset.storage_provider is None or asset.storage_key is None:
                raise PackageIntegrityError("referenced asset has no registered storage location")
            store = storage_providers.get(asset.storage_provider)
            if store is None or not isinstance(store, AssetStorage):
                raise PackageIntegrityError("referenced asset storage provider is unavailable")
            if store.provider_id != asset.storage_provider:
                raise PackageIntegrityError("storage provider ID does not match the asset record")

            filename = hashlib.sha256(asset_id.encode("utf-8")).hexdigest() + _extension_for(asset)
            relative_path = "media/" + filename
            target_path = os.path.join(media_directory, filename)
            actual_size, actual_digest = _write_asset(store, asset.storage_key, target_path)
            if asset.byte_size is not None and asset.byte_size != actual_size:
                raise PackageIntegrityError("stored asset size does not match project metadata")
            if asset.checksum_sha256 is not None and asset.checksum_sha256 != actual_digest:
                raise PackageIntegrityError("stored asset checksum does not match project metadata")

            package_assets.append(ProductionPackageAsset(
                asset_id=asset.asset_id,
                display_name=asset.display_name,
                category=asset.category,
                mime_type=asset.mime_type,
                relative_path=relative_path,
                byte_size=actual_size,
                checksum_sha256=actual_digest,
            ))
            asset_urls[asset_id] = relative_path

        timeline_relative_path = "timeline.otio"
        timeline_path = os.path.join(temporary_path, timeline_relative_path)
        adapter = otio_adapter or OpenTimelineIOAdapter()
        adapter.write_to_file(
            sequence,
            timeline_path,
            asset_urls=asset_urls,
            project_id=project.project_id,
        )
        timeline_size, timeline_digest = _digest_file(timeline_path)

        manifest = {
            "format": _PACKAGE_FORMAT,
            "schema_version": _PACKAGE_SCHEMA_VERSION,
            "project": {
                "project_id": project.project_id,
                "title": project.title,
            },
            "sequence": {
                "sequence_id": sequence.sequence_id,
                "name": sequence.name,
                "frame_rate_numerator": sequence.frame_rate_numerator,
                "frame_rate_denominator": sequence.frame_rate_denominator,
            },
            "timeline": {
                "relative_path": timeline_relative_path,
                "byte_size": timeline_size,
                "checksum_sha256": timeline_digest,
            },
            "assets": [
                {
                    "asset_id": asset.asset_id,
                    "display_name": asset.display_name,
                    "category": asset.category.value,
                    "mime_type": asset.mime_type,
                    "relative_path": asset.relative_path,
                    "byte_size": asset.byte_size,
                    "checksum_sha256": asset.checksum_sha256,
                }
                for asset in sorted(package_assets, key=lambda item: item.asset_id)
            ],
        }
        manifest_path = os.path.join(temporary_path, "manifest.json")
        with open(manifest_path, "x", encoding="utf-8") as stream:
            json.dump(manifest, stream, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())

        if os.path.lexists(final_path):
            raise FileExistsError("production package destination already exists")
        os.rename(temporary_path, final_path)
        renamed = True
        return verify_production_package(final_path)
    except Exception:
        if renamed and os.path.isdir(final_path):
            shutil.rmtree(final_path, ignore_errors=True)
        elif os.path.isdir(temporary_path):
            shutil.rmtree(temporary_path, ignore_errors=True)
        raise


def verify_production_package(package_directory):
    """Verify a package manifest, confined file paths, byte sizes, and SHA-256 digests."""
    if not isinstance(package_directory, (str, os.PathLike)) or not os.fspath(package_directory).strip():
        raise ValueError("package_directory must be a non-empty filesystem path")
    supplied_root = os.path.abspath(os.path.expanduser(os.fspath(package_directory)))
    try:
        root_info = os.lstat(supplied_root)
    except OSError as exc:
        raise PackageIntegrityError("production package root is inaccessible") from exc
    if not stat.S_ISDIR(root_info.st_mode):
        raise PackageIntegrityError("production package root must be a real directory")
    root = os.path.realpath(supplied_root)
    manifest_path = os.path.join(root, "manifest.json")
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
    try:
        descriptor = os.open(manifest_path, flags)
        with os.fdopen(descriptor, "rb") as stream:
            info = os.fstat(stream.fileno())
            if (
                not stat.S_ISREG(info.st_mode)
                or info.st_nlink != 1
                or info.st_size > _MAX_MANIFEST_BYTES
            ):
                raise PackageIntegrityError("production package manifest is not a valid regular file")
            raw_manifest = stream.read(_MAX_MANIFEST_BYTES + 1)
        if len(raw_manifest) > _MAX_MANIFEST_BYTES:
            raise PackageIntegrityError("production package manifest exceeds the size limit")
        manifest = json.loads(raw_manifest.decode("utf-8"))
    except PackageIntegrityError:
        raise
    except (OSError, UnicodeError, ValueError) as exc:
        raise PackageIntegrityError("production package manifest is invalid JSON") from exc
    if not isinstance(manifest, dict):
        raise PackageIntegrityError("production package manifest must be an object")
    if manifest.get("format") != _PACKAGE_FORMAT or manifest.get("schema_version") != _PACKAGE_SCHEMA_VERSION:
        raise PackageIntegrityError("unsupported production package format or schema version")

    project = manifest.get("project")
    sequence = manifest.get("sequence")
    if not isinstance(project, dict) or not isinstance(sequence, dict):
        raise PackageIntegrityError("production package project and sequence records are required")
    project_id = _valid_identifier(project.get("project_id"), "project_id")
    sequence_id = _valid_identifier(sequence.get("sequence_id"), "sequence_id")
    _valid_identifier(project.get("title"), "project title")
    _valid_identifier(sequence.get("name"), "sequence name")
    for key in ("frame_rate_numerator", "frame_rate_denominator"):
        value = sequence.get(key)
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            raise PackageIntegrityError("sequence frame rate must be a positive rational value")

    timeline = manifest.get("timeline")
    if not isinstance(timeline, dict):
        raise PackageIntegrityError("production package timeline record is required")
    timeline_relative = timeline.get("relative_path")
    timeline_relative_path = _safe_relative_path(timeline_relative)
    timeline_relative = timeline_relative_path.as_posix()
    timeline_file = _confined_file(root, timeline_relative)
    timeline_size = _valid_size(timeline.get("byte_size"), "timeline byte_size")
    timeline_digest = _valid_digest(timeline.get("checksum_sha256"), "timeline checksum")
    actual_timeline_size, actual_timeline_digest = _digest_file(timeline_file)
    if actual_timeline_size != timeline_size or actual_timeline_digest != timeline_digest:
        raise PackageIntegrityError("production package timeline checksum verification failed")

    raw_assets = manifest.get("assets")
    if not isinstance(raw_assets, list):
        raise PackageIntegrityError("production package assets must be an array")
    assets = []
    asset_ids = set()
    relative_paths = {timeline_relative}
    for raw_asset in raw_assets:
        if not isinstance(raw_asset, dict):
            raise PackageIntegrityError("production package asset records must be objects")
        asset_id = _valid_identifier(raw_asset.get("asset_id"), "asset_id")
        if asset_id in asset_ids:
            raise PackageIntegrityError("production package contains duplicate asset IDs")
        asset_ids.add(asset_id)
        display_name = _valid_identifier(raw_asset.get("display_name"), "asset display_name")
        try:
            category = MediaAssetCategory(raw_asset.get("category"))
        except (TypeError, ValueError) as exc:
            raise PackageIntegrityError("production package asset category is invalid") from exc
        mime_type = raw_asset.get("mime_type")
        if mime_type is not None and not isinstance(mime_type, str):
            raise PackageIntegrityError("asset MIME type must be a string or None")
        relative_path = raw_asset.get("relative_path")
        relative_path = _safe_relative_path(relative_path).as_posix()
        if relative_path in relative_paths:
            raise PackageIntegrityError("production package contains duplicate relative paths")
        relative_paths.add(relative_path)
        asset_file = _confined_file(root, relative_path)
        byte_size = _valid_size(raw_asset.get("byte_size"), "asset byte_size")
        checksum = _valid_digest(raw_asset.get("checksum_sha256"), "asset checksum")
        actual_size, actual_digest = _digest_file(asset_file)
        if actual_size != byte_size or actual_digest != checksum:
            raise PackageIntegrityError("production package asset checksum verification failed")
        assets.append(ProductionPackageAsset(
            asset_id=asset_id,
            display_name=display_name,
            category=category,
            mime_type=mime_type,
            relative_path=relative_path,
            byte_size=byte_size,
            checksum_sha256=checksum,
        ))

    assets.sort(key=lambda item: item.asset_id)
    return ProductionPackage(
        root_path=root,
        project_id=project_id,
        sequence_id=sequence_id,
        timeline_path=timeline_file,
        assets=tuple(assets),
    )
