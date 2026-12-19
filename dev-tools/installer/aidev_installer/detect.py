"""Python port of the toolkit profile and language detection rules."""

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence


KNOWN_PROFILES = (
    "compose-app",
    "terraform",
    "library",
    "node",
    "python",
    "php",
    "plain",
)
KNOWN_LANGUAGES = (
    "nestjs-typescript",
    "typescript",
    "python",
    "php",
    "none",
)
_COMPOSE_FILENAMES = (
    "docker-compose.yaml",
    "docker-compose.yml",
    "compose.yaml",
    "compose.yml",
)
_SERVICE_PATTERN = re.compile(r"^  ([A-Za-z0-9_.-]+):[ \t]*$")
_BUILD_PATTERN = re.compile(r"^    build:")


@dataclass(frozen=True)
class DetectionResult:
    """Detected project profile and language."""

    profile: str
    language: str


def detect_language(project_root: Path | str) -> str:
    """Detect the language using the same precedence as profile.sh."""

    root = Path(project_root)
    if (root / "nest-cli.json").is_file():
        return "nestjs-typescript"
    package_json = root / "package.json"
    if package_json.is_file():
        try:
            package_text = package_json.read_text(encoding="utf-8")
        except OSError:
            package_text = ""
        if '"@nestjs/' in package_text:
            return "nestjs-typescript"
    if (root / "composer.json").is_file():
        return "php"
    python_markers = ("pyproject.toml", "requirements.txt", "setup.py", "Pipfile")
    if any((root / marker).is_file() for marker in python_markers):
        return "python"
    if package_json.is_file():
        return "typescript"
    return "none"


def detect_profile(project_root: Path | str, language: str | None = None) -> str:
    """Detect the profile using the same precedence as profile.sh."""

    root = Path(project_root)
    detected_language = language or detect_language(root)
    if _compose_app_service(root):
        return "compose-app"
    if _has_terraform_file(root):
        return "terraform"
    if _is_library(root, detected_language):
        return "library"
    if detected_language in {"nestjs-typescript", "typescript"}:
        return "node"
    if detected_language == "python":
        return "python"
    if detected_language == "php":
        return "php"
    return "plain"


def detect(project_root: Path | str) -> DetectionResult:
    """Detect both the profile and language of a project."""

    root = Path(project_root)
    language = detect_language(root)
    return DetectionResult(
        profile=detect_profile(root, language),
        language=language,
    )


def _compose_file(root: Path) -> Path | None:
    for filename in _COMPOSE_FILENAMES:
        candidate = root / filename
        if candidate.is_file():
            return candidate
    return None


def _compose_app_service(root: Path) -> str | None:
    compose_path = _compose_file(root)
    if compose_path is None:
        return None
    try:
        lines = compose_path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    return _first_built_service(lines)


def _first_built_service(lines: Sequence[str]) -> str | None:
    """Return the first service of a compose file that is built from source."""

    in_services = False
    service_name: str | None = None
    for line in lines:
        if re.fullmatch(r"services:[ \t]*", line):
            in_services = True
            continue
        if not in_services:
            continue
        if _leaves_services_block(line):
            in_services = False
            continue
        service_match = _SERVICE_PATTERN.fullmatch(line)
        if service_match:
            service_name = service_match.group(1)
        if service_name and _BUILD_PATTERN.match(line):
            return service_name
    return None


def _leaves_services_block(line: str) -> bool:
    """Return whether a line ends the services block of a compose file."""

    return bool(line) and not line[0].isspace() and not line.startswith("#")


def _has_terraform_file(root: Path) -> bool:
    try:
        candidates = root.rglob("*.tf")
        for candidate in candidates:
            relative = candidate.relative_to(root)
            if len(relative.parts) > 2:
                continue
            if "node_modules" in relative.parts or ".terraform" in relative.parts:
                continue
            return True
    except OSError:
        return False
    return False


def _is_library(root: Path, language: str) -> bool:
    if language == "typescript":
        return _is_typescript_library(_read_json(root / "package.json"))
    if language == "php":
        return _is_php_library(_read_json(root / "composer.json"))
    return False


def _is_typescript_library(data: object) -> bool:
    """Return whether a package.json describes a package other code depends on."""

    if not isinstance(data, dict):
        return False
    scripts = data.get("scripts")
    if scripts is not None and not isinstance(scripts, dict):
        return False
    start = scripts.get("start") if isinstance(scripts, dict) else None
    if start is None or start is False:
        start = ""
    has_entry_point = any(data.get(key) is not None for key in ("main", "exports", "module"))
    return has_entry_point and start == "" and data.get("private") is not True


def _is_php_library(data: object) -> bool:
    """Return whether a composer.json describes a package other code depends on."""

    return isinstance(data, dict) and data.get("type") == "library"


def _read_json(path: Path) -> object | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None
