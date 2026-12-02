import hashlib
import os
import re
import stat
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO, Protocol, runtime_checkable
from uuid import uuid4

from ..exceptions import (
    AssetStorageAlreadyExistsError,
    AssetStorageError,
    AssetStorageKeyError,
    AssetStorageNotFoundError,
)


_KEY_PATTERN = re.compile(r"^[0-9a-f]{32}$")


def _validate_storage_key(storage_key):
    if not isinstance(storage_key, str) or not _KEY_PATTERN.fullmatch(storage_key):
        raise AssetStorageKeyError("storage key is not a valid opaque local asset key")
    return storage_key


@dataclass(frozen=True)
class StoredAsset:
    storage_key: str
    byte_size: int
    checksum_sha256: str

    def __post_init__(self):
        _validate_storage_key(self.storage_key)
        if (
            isinstance(self.byte_size, bool)
            or not isinstance(self.byte_size, int)
            or self.byte_size < 0
        ):
            raise ValueError("byte_size must be a non-negative integer")
        if (
            not isinstance(self.checksum_sha256, str)
            or len(self.checksum_sha256) != 64
            or any(char not in "0123456789abcdef" for char in self.checksum_sha256)
        ):
            raise ValueError("checksum_sha256 must be a lowercase SHA-256 digest")


@runtime_checkable
class AssetStorage(Protocol):
    """Provider-neutral binary storage contract for Creative media assets."""

    provider_id: str

    def put(self, source: BinaryIO) -> StoredAsset:
        ...

    def open(self, storage_key: str) -> BinaryIO:
        ...

    def exists(self, storage_key: str) -> bool:
        ...

    def delete(self, storage_key: str) -> bool:
        ...


class LocalFileSystemAssetStore:
    """Confined, streaming local filesystem storage for binary asset content.

    The configured root is trusted host configuration. Object names are
    generated opaque keys and never include user-supplied display names.
    """

    provider_id = "local-filesystem"

    def __init__(self, root, *, chunk_size=1024 * 1024):
        if not isinstance(root, (str, os.PathLike)) or not os.fspath(root).strip():
            raise ValueError("root must be a non-empty filesystem path")
        if (
            isinstance(chunk_size, bool)
            or not isinstance(chunk_size, int)
            or chunk_size <= 0
        ):
            raise ValueError("chunk_size must be a positive integer")
        configured_root = Path(root).expanduser()
        try:
            configured_root.mkdir(parents=True, exist_ok=True)
        except FileExistsError as exc:
            if not configured_root.is_dir():
                raise ValueError("asset storage root must be a directory") from exc
            raise
        self.root = configured_root.resolve()
        if not self.root.is_dir():
            raise ValueError("asset storage root must be a directory")
        self.chunk_size = chunk_size

    def _path_for_key(self, storage_key):
        key = _validate_storage_key(storage_key)
        path = self.root / key
        if path.parent != self.root:
            raise AssetStorageKeyError("storage key escapes the configured root")
        return path

    def put(self, source: BinaryIO) -> StoredAsset:
        reader = getattr(source, "read", None)
        if not callable(reader):
            raise TypeError("source must be a readable binary stream")

        storage_key = uuid4().hex
        path = self._path_for_key(storage_key)
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
        flags |= getattr(os, "O_BINARY", 0)
        try:
            descriptor = os.open(str(path), flags, 0o600)
        except FileExistsError as exc:
            raise AssetStorageAlreadyExistsError(
                "generated asset storage key already exists"
            ) from exc
        except OSError as exc:
            raise AssetStorageError("unable to create asset object") from exc

        digest = hashlib.sha256()
        byte_size = 0
        try:
            with os.fdopen(descriptor, "wb") as destination:
                while True:
                    chunk = reader(self.chunk_size)
                    if chunk == b"":
                        break
                    if not isinstance(chunk, (bytes, bytearray, memoryview)):
                        raise TypeError("asset source must return binary data")
                    data = bytes(chunk)
                    if not data:
                        break
                    destination.write(data)
                    digest.update(data)
                    byte_size += len(data)
                destination.flush()
                os.fsync(destination.fileno())
        except OSError as exc:
            try:
                path.unlink()
            except OSError:
                pass
            raise AssetStorageError("unable to write asset object") from exc
        except Exception:
            try:
                path.unlink()
            except OSError:
                pass
            raise

        return StoredAsset(
            storage_key=storage_key,
            byte_size=byte_size,
            checksum_sha256=digest.hexdigest(),
        )

    def open(self, storage_key: str) -> BinaryIO:
        path = self._path_for_key(storage_key)
        try:
            expected = path.lstat()
        except FileNotFoundError as exc:
            raise AssetStorageNotFoundError("asset object was not found") from exc
        except OSError as exc:
            raise AssetStorageError("unable to inspect asset object") from exc
        if not stat.S_ISREG(expected.st_mode):
            raise AssetStorageKeyError("asset storage key does not identify a regular file")

        flags = os.O_RDONLY | getattr(os, "O_BINARY", 0)
        flags |= getattr(os, "O_NOFOLLOW", 0)
        try:
            descriptor = os.open(str(path), flags)
        except FileNotFoundError as exc:
            raise AssetStorageNotFoundError("asset object was not found") from exc
        except OSError as exc:
            raise AssetStorageError("unable to open asset object") from exc

        try:
            actual = os.fstat(descriptor)
            if (
                not stat.S_ISREG(actual.st_mode)
                or (actual.st_dev, actual.st_ino) != (expected.st_dev, expected.st_ino)
            ):
                raise AssetStorageKeyError("asset storage object changed during open")
            return os.fdopen(descriptor, "rb")
        except Exception:
            os.close(descriptor)
            raise

    def exists(self, storage_key: str) -> bool:
        path = self._path_for_key(storage_key)
        try:
            mode = path.lstat().st_mode
        except FileNotFoundError:
            return False
        except OSError as exc:
            raise AssetStorageError("unable to inspect asset object") from exc
        if not stat.S_ISREG(mode):
            raise AssetStorageKeyError("asset storage key does not identify a regular file")
        return True

    def delete(self, storage_key: str) -> bool:
        path = self._path_for_key(storage_key)
        try:
            mode = path.lstat().st_mode
        except FileNotFoundError:
            return False
        except OSError as exc:
            raise AssetStorageError("unable to inspect asset object") from exc
        if not stat.S_ISREG(mode):
            raise AssetStorageKeyError("asset storage key does not identify a regular file")
        try:
            path.unlink()
        except FileNotFoundError:
            return False
        except OSError as exc:
            raise AssetStorageError("unable to delete asset object") from exc
        return True
