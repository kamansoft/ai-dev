"""Installation lock schema, hashing, and atomic persistence."""

import hashlib
import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

from .backup import atomic_write_bytes


LOCK_RELATIVE_PATH = Path("ai-dev") / "install.lock.json"
_SHA256_PATTERN = re.compile(r"^[0-9a-f]{64}$")


class LockError(Exception):
    """Raised when an installation lock is missing required data."""


@dataclass(frozen=True)
class LockEntry:
    """One owned file, managed region, or keyed JSON merge."""

    path: str
    kind: str
    owners: tuple[str, ...]
    sha256: str
    region: str | None = None
    keys: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        """Serialize the entry using the exact master-plan schema."""

        result: dict[str, Any] = {"path": self.path, "kind": self.kind}
        if self.kind == "region":
            result["region"] = self.region
        if self.kind == "json":
            result["keys"] = list(self.keys)
        result["owners"] = list(self.owners)
        result["sha256"] = self.sha256
        return result


@dataclass(frozen=True)
class InstallLock:
    """The complete state of an ai-dev installation."""

    toolkit_version: str
    toolkit_commit: str
    profile: str
    language: str
    gitignore: str
    tools: tuple[str, ...]
    components: tuple[str, ...]
    artifacts: tuple[LockEntry, ...]
    track_notes: bool = True
    track_ai_dev: bool = True
    allow_track: tuple[str, ...] = ()


class LockStore:
    """Load and write the lock at ``ai-dev/install.lock.json``."""

    def __init__(self, project_root: Path) -> None:
        self.project_root = Path(project_root).resolve()

    @property
    def path(self) -> Path:
        """Return the absolute lock path."""

        return self.project_root / LOCK_RELATIVE_PATH

    def load(self) -> InstallLock | None:
        """Load and validate the lock, returning ``None`` when it is absent."""

        if not self.path.is_file():
            return None
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as error:
            raise LockError(f"cannot read installation lock {self.path}: {error}") from error
        return lock_from_dict(data)

    def write(self, lock: InstallLock) -> None:
        """Write the lock atomically using the exact master-plan schema."""

        content = json.dumps(
            self.to_dict(lock),
            indent=2,
            ensure_ascii=False,
        ).encode() + b"\n"
        atomic_write_bytes(self.path, content, 0o644)

    def to_dict(self, lock: InstallLock) -> dict[str, Any]:
        """Serialize a lock using the exact master-plan schema."""

        return {
            "schema": 1,
            "toolkit": {
                "version": lock.toolkit_version,
                "commit": lock.toolkit_commit,
            },
            "profile": lock.profile,
            "language": lock.language,
            "gitignore": lock.gitignore,
            "track_notes": lock.track_notes,
            "track_ai_dev": lock.track_ai_dev,
            "allow_track": list(lock.allow_track),
            "tools": list(lock.tools),
            "components": list(lock.components),
            "artifacts": [entry.to_dict() for entry in lock.artifacts],
        }


def load_lock(project_root: Path) -> InstallLock | None:
    """Load the installation lock for a project."""

    return LockStore(project_root).load()


def write_lock(project_root: Path, lock: InstallLock) -> None:
    """Write the installation lock for a project atomically."""

    LockStore(project_root).write(lock)


def canonical_json_bytes(values: Mapping[str, Any]) -> bytes:
    """Serialize owned JSON values in canonical, stable form."""

    return json.dumps(
        _thaw(values),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode()


def hash_bytes(content: bytes) -> str:
    """Return the SHA-256 digest of bytes."""

    return hashlib.sha256(content).hexdigest()


def hash_json(values: Mapping[str, Any]) -> str:
    """Return the SHA-256 digest of canonical owned JSON values."""

    return hashlib.sha256(canonical_json_bytes(values)).hexdigest()


def lock_from_dict(data: Any) -> InstallLock:
    """Build and validate a lock from decoded JSON data."""

    if not isinstance(data, dict):
        raise LockError("installation lock must be a JSON object")
    expected = {
        "schema",
        "toolkit",
        "profile",
        "language",
        "gitignore",
        "tools",
        "components",
        "artifacts",
    }
    optional = {"track_notes", "track_ai_dev", "allow_track"}
    if not isinstance(data, dict):
        raise LockError("installation lock must be a JSON object")
    missing = expected - set(data)
    if missing:
        raise LockError(f"installation lock missing fields: {sorted(missing)}")
    unknown = set(data) - expected - optional
    if unknown:
        raise LockError(f"installation lock has unknown fields: {sorted(unknown)}")
    if data["schema"] != 1:
        raise LockError(f"unsupported installation lock schema {data['schema']!r}")
    toolkit = data["toolkit"]
    if not isinstance(toolkit, dict) or set(toolkit) != {"version", "commit"}:
        raise LockError("installation lock toolkit must contain version and commit")
    artifacts = data["artifacts"]
    if not isinstance(artifacts, list):
        raise LockError("installation lock artifacts must be a list")
    gitignore = _string(data["gitignore"], "gitignore")
    if gitignore not in {"no", "local", "shared"}:
        raise LockError(f"unknown gitignore mode {gitignore!r}")
    return InstallLock(
        toolkit_version=_string(toolkit["version"], "toolkit.version"),
        toolkit_commit=_string(toolkit["commit"], "toolkit.commit"),
        profile=_string(data["profile"], "profile"),
        language=_string(data["language"], "language"),
        gitignore=gitignore,
        tools=_string_tuple(data["tools"], "tools"),
        components=_string_tuple(data["components"], "components"),
        track_notes=_bool(data.get("track_notes", True), "track_notes"),
        track_ai_dev=_bool(data.get("track_ai_dev", True), "track_ai_dev"),
        allow_track=_allow_track_tuple(data.get("allow_track", []), "allow_track"),
        artifacts=tuple(_entry_from_dict(entry) for entry in artifacts),
    )


def _entry_from_dict(data: Any) -> LockEntry:
    if not isinstance(data, dict):
        raise LockError("installation lock artifact must be an object")
    kind = data.get("kind")
    expected = {
        "file": {"path", "kind", "owners", "sha256"},
        "region": {"path", "kind", "region", "owners", "sha256"},
        "json": {"path", "kind", "keys", "owners", "sha256"},
    }
    if kind not in expected:
        raise LockError(f"unknown installation lock artifact kind {kind!r}")
    if set(data) != expected[kind]:
        raise LockError(f"{kind} lock artifact fields must be exactly {sorted(expected[kind])}")
    path = _string(data["path"], "artifact.path")
    owners = _string_tuple(data["owners"], "artifact.owners")
    if not owners:
        raise LockError("artifact owners must not be empty")
    digest = _string(data["sha256"], "artifact.sha256")
    if not _SHA256_PATTERN.fullmatch(digest):
        raise LockError(f"invalid artifact sha256 {digest!r}")
    region = None
    keys: tuple[str, ...] = ()
    if kind == "region":
        region = _string(data["region"], "artifact.region")
    if kind == "json":
        keys = _string_tuple(data["keys"], "artifact.keys")
        if not keys:
            raise LockError("JSON artifact keys must not be empty")
    return LockEntry(
        path=path,
        kind=kind,
        owners=owners,
        sha256=digest,
        region=region,
        keys=keys,
    )


def _string(value: Any, name: str) -> str:
    if not isinstance(value, str):
        raise LockError(f"{name} must be a string")
    return value


def _string_tuple(value: Any, name: str) -> tuple[str, ...]:
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise LockError(f"{name} must be a list of strings")
    return tuple(value)


def _allow_track_tuple(value: Any, name: str) -> tuple[str, ...]:
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise LockError(f"{name} must be a list of strings")
    result: list[str] = []
    for item in value:
        if not item:
            raise LockError(f"{name} entries must not be empty strings")
        if os.path.isabs(item):
            raise LockError(f"{name} entries must not be absolute paths: {item!r}")
        if ".." in Path(item).parts:
            raise LockError(f"{name} entries must not contain '..': {item!r}")
        result.append(item)
    return tuple(result)


def _bool(value: Any, name: str) -> bool:
    if not isinstance(value, bool):
        raise LockError(f"{name} must be a boolean")
    return value


def _thaw(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {key: _thaw(item) for key, item in value.items()}
    if isinstance(value, tuple):
        return [_thaw(item) for item in value]
    if isinstance(value, list):
        return [_thaw(item) for item in value]
    return value
