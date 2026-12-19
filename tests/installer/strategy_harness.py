"""Helpers shared by the tool strategy golden tests."""

import json
from pathlib import Path
from typing import Any, Mapping

from aidev_installer.context import InstallContext
from aidev_installer.kit import load_kit
from aidev_installer.plan import FileArtifact, JsonKeysArtifact, RegionArtifact
from aidev_installer.render.regions import render_region

TOOLKIT_ROOT = Path(__file__).resolve().parents[2]
GOLDEN_ROOT = Path(__file__).resolve().parent / "golden"
ALL_COMPONENTS = frozenset({"agents", "skills", "rules", "hooks", "mcp", "commands"})


def make_context(
    profile: str = "node",
    language: str = "nestjs-typescript",
    components: frozenset[str] = ALL_COMPONENTS,
    options: dict[str, str] | None = None,
    project_name: str = "sample-app",
) -> InstallContext:
    """Return an install context for a golden test."""

    project_root = TOOLKIT_ROOT / "tmp" / "strategy-harness" / project_name
    project_root.mkdir(parents=True, exist_ok=True)
    resolved = {
        "project": project_name,
        "default_branch": "main",
        "state_home": str(project_root / "state"),
    }
    resolved.update(options or {})
    return InstallContext(
        project_root=project_root,
        toolkit_root=TOOLKIT_ROOT,
        toolkit_version="0.1.0",
        profile=profile,
        language=language,
        gitignore="no",
        components=components,
        kit=load_kit(TOOLKIT_ROOT, profile, language),
        options=resolved,
    )


def render_artifacts(artifacts: list[Any]) -> dict[str, bytes]:
    """Apply the artifacts to an in-memory tree and return the resulting files."""

    files: dict[str, bytes] = {}
    regions: dict[str, list[RegionArtifact]] = {}
    json_keys: dict[str, list[JsonKeysArtifact]] = {}
    for artifact in artifacts:
        if isinstance(artifact, FileArtifact):
            files[artifact.path] = artifact.content
        elif isinstance(artifact, RegionArtifact):
            regions.setdefault(artifact.path, []).append(artifact)
        elif isinstance(artifact, JsonKeysArtifact):
            json_keys.setdefault(artifact.path, []).append(artifact)
        else:
            raise TypeError(f"unsupported artifact type {type(artifact).__name__}")
    for path, entries in regions.items():
        text = files.get(path, b"").decode("utf-8")
        for entry in entries:
            text = render_region(text, entry.region, entry.content)
        files[path] = text.encode("utf-8")
    for path, entries in json_keys.items():
        data: dict[str, Any] = {}
        if path in files:
            data = json.loads(files[path].decode("utf-8"))
        for entry in entries:
            for pointer, value in entry.keys.items():
                set_pointer(data, pointer, plain(value))
        files[path] = (
            json.dumps(data, indent=2, ensure_ascii=False, sort_keys=True) + "\n"
        ).encode("utf-8")
    return files


def plain(value: Any) -> Any:
    """Return a JSON-serializable copy of a frozen artifact value."""

    if isinstance(value, Mapping):
        return {key: plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [plain(item) for item in value]
    return value


def set_pointer(data: dict[str, Any], pointer: str, value: Any) -> None:
    """Set one JSON pointer inside a nested dictionary."""

    tokens = [token.replace("~1", "/").replace("~0", "~") for token in pointer[1:].split("/")]
    current = data
    for token in tokens[:-1]:
        child = current.get(token)
        if not isinstance(child, dict):
            child = {}
            current[token] = child
        current = child
    current[tokens[-1]] = value


def golden_files(golden_dir: Path) -> dict[str, bytes]:
    """Return the expected tree of a golden directory."""

    expected: dict[str, bytes] = {}
    for path in sorted(golden_dir.rglob("*")):
        if path.is_file():
            expected[path.relative_to(golden_dir).as_posix()] = path.read_bytes()
    return expected


def compare_to_golden(files: dict[str, bytes], golden_dir: Path) -> list[str]:
    """Return the differences between a rendered tree and its golden tree."""

    expected = golden_files(golden_dir)
    problems: list[str] = []
    for path in sorted(set(expected) - set(files)):
        problems.append(f"missing: {path}")
    for path in sorted(set(files) - set(expected)):
        problems.append(f"unexpected: {path}")
    for path in sorted(set(expected) & set(files)):
        if expected[path] != files[path]:
            problems.append(f"different: {path}")
    return problems
