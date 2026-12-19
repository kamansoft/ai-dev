"""Atomic file writes and timestamped installer backups."""

import os
import stat
import tempfile
from datetime import datetime, timezone
from pathlib import Path


class BackupError(Exception):
    """Raised when a backup path cannot be represented safely."""


class BackupManager:
    """Create backups of project files before they are overwritten."""

    def __init__(self, project_root: Path) -> None:
        self.project_root = Path(project_root).resolve()

    @property
    def root(self) -> Path:
        """Return the backup root below the installed runtime directory."""

        return self.project_root / "ai-dev" / "backups"

    def backup(
        self,
        relative_path: str | Path,
        timestamp: str | None = None,
    ) -> Path:
        """Copy an existing project file into a timestamped backup directory."""

        source = self._project_path(relative_path)
        if not source.is_file():
            raise FileNotFoundError(f"cannot back up missing file {source}")
        stamp = timestamp or _timestamp()
        destination = self.root / stamp / _relative_path(relative_path)
        atomic_write_bytes(destination, source.read_bytes(), stat.S_IMODE(source.stat().st_mode))
        return destination

    def _project_path(self, relative_path: str | Path) -> Path:
        relative = _relative_path(relative_path)
        destination = (self.project_root / relative).resolve()
        try:
            destination.relative_to(self.project_root)
        except ValueError as error:
            raise BackupError(f"backup path escapes the project: {relative_path}") from error
        return destination


def atomic_write_bytes(path: Path, content: bytes, mode: int = 0o644) -> None:
    """Write bytes atomically through a same-directory temporary file."""

    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=destination.parent,
            prefix=f".{destination.name}.ai-dev-",
            delete=False,
        ) as handle:
            temporary_path = Path(handle.name)
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temporary_path, mode)
        os.replace(temporary_path, destination)
        _sync_directory(destination.parent)
    finally:
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink()


def _relative_path(path: str | Path) -> Path:
    candidate = Path(path)
    if candidate.is_absolute() or ".." in candidate.parts:
        raise BackupError(f"path must stay inside the project: {path}")
    return candidate


def _timestamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")


def _sync_directory(path: Path) -> None:
    descriptor = os.open(path, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
