"""Filesystem blob store with opaque UUID keys (no client filenames)."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path
from uuid import uuid4


class StorageError(RuntimeError):
    """Raised when a blob operation fails safely."""


class LocalBlobStore:
    """
    Persist bytes under SOURCE_STORAGE_ROOT using opaque keys.

    Layout: ``{root}/{ab}/{cd}/{uuid}`` where ab/cd are hex prefixes of the object id.
    API consumers see only the opaque key, never a host path.
    """

    def __init__(self, root: str | Path) -> None:
        self._root = Path(root).resolve()
        self._root.mkdir(parents=True, exist_ok=True)

    @property
    def root(self) -> Path:
        return self._root

    def _path_for_key(self, key: str) -> Path:
        # Keys are generated as hex UUID strings only; reject anything else.
        if not key or ".." in key or "/" in key or "\\" in key or len(key) != 32:
            raise StorageError("invalid storage key")
        try:
            int(key, 16)
        except ValueError as exc:
            raise StorageError("invalid storage key") from exc
        path = (self._root / key[0:2] / key[2:4] / key).resolve()
        if not str(path).startswith(str(self._root)):
            raise StorageError("path traversal blocked")
        return path

    def save(self, data: bytes) -> str:
        """Write bytes via a temporary file, then rename into the opaque key path."""
        key = uuid4().hex
        dest = self._path_for_key(key)
        dest.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(prefix=".upload-", dir=str(dest.parent))
        tmp_path = Path(tmp_name)
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(data)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp_path, dest)
        except OSError as exc:
            if tmp_path.exists():
                tmp_path.unlink(missing_ok=True)
            raise StorageError("failed to persist blob") from exc
        return key

    def read(self, key: str) -> bytes:
        path = self._path_for_key(key)
        if not path.is_file():
            raise StorageError("blob not found")
        return path.read_bytes()

    def exists(self, key: str) -> bool:
        try:
            return self._path_for_key(key).is_file()
        except StorageError:
            return False

    def delete(self, key: str) -> None:
        path = self._path_for_key(key)
        if path.is_file():
            path.unlink()
