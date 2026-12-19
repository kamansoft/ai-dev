"""Detection and confirmed migration of the legacy symlink installation."""

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Literal

from .backup import atomic_write_bytes


LegacyLinkKind = Literal["kit", "aidev", "dgit"]
_LEGACY_KIT_DIRECTORIES = frozenset({"skills", "agents", "instructions", "hooks"})
_EXCLUDE_BEGIN = "# >>> ai-dev managed (do not edit inside; rerun install.sh) >>>"
_EXCLUDE_END = "# <<< ai-dev managed <<<"


class MigrationError(RuntimeError):
    """Raised when a confirmed legacy item cannot be migrated safely."""


@dataclass(frozen=True)
class LegacyLink:
    """One legacy symlink that can be replaced by rendered project files."""

    kind: LegacyLinkKind
    path: str
    target: str


def detect_legacy_links(
    project_root: Path | str,
    toolkit_root: Path | str | None = None,
) -> tuple[LegacyLink, ...]:
    """Detect legacy kit, runtime, and dgit symlinks in a project."""

    root = Path(project_root).resolve()
    toolkit = Path(toolkit_root).resolve() if toolkit_root is not None else None
    links = list(_detect_kit_links(root, toolkit))
    runtime_link = _detect_runtime_link(root, toolkit)
    if runtime_link is not None:
        links.append(runtime_link)
    dgit_link = _detect_dgit_link(root)
    if dgit_link is not None:
        links.append(dgit_link)
    return tuple(links)


def _detect_kit_links(
    root: Path,
    toolkit: Path | None,
) -> tuple[LegacyLink, ...]:
    """Detect legacy kit links in supported GitHub configuration folders."""

    github = root / ".github"
    if not github.is_dir():
        return ()
    links: list[LegacyLink] = []
    for candidate in sorted(github.rglob("*")):
        if not _is_supported_kit_path(candidate, github):
            continue
        target = _resolved_target(candidate)
        if not _is_toolkit_kit_target(target, toolkit):
            continue
        links.append(
            LegacyLink(
                kind="kit",
                path=candidate.relative_to(root).as_posix(),
                target=os.readlink(candidate),
            )
        )
    return tuple(links)


def _is_supported_kit_path(candidate: Path, github: Path) -> bool:
    """Return whether a symlink is inside a supported GitHub kit folder."""

    if not candidate.is_symlink():
        return False
    relative = candidate.relative_to(github)
    return bool(
        relative.parts and relative.parts[0] in _LEGACY_KIT_DIRECTORIES
    )


def _is_toolkit_kit_target(target: Path, toolkit: Path | None) -> bool:
    """Return whether a resolved kit link points into the expected toolkit."""

    if "agent-kit" not in target.parts:
        return False
    return toolkit is None or _is_within(target, toolkit)


def _detect_runtime_link(
    root: Path,
    toolkit: Path | None,
) -> LegacyLink | None:
    """Detect a legacy runtime symlink into a toolkit."""

    runtime = root / "ai-dev"
    if not runtime.is_symlink():
        return None
    target = _resolved_target(runtime)
    is_toolkit = toolkit is not None and _is_within(target, toolkit)
    if not is_toolkit:
        is_toolkit = "agent-kit" in target.parts or (
            "dev-tools" in target.parts and "core" in target.parts
        )
    if not is_toolkit:
        return None
    return LegacyLink(
        kind="aidev",
        path="ai-dev",
        target=os.readlink(runtime),
    )


def _detect_dgit_link(root: Path) -> LegacyLink | None:
    """Detect a legacy dgit symlink."""

    dgit = root / "dgit.sh"
    if not dgit.is_symlink():
        return None
    return LegacyLink(
        kind="dgit",
        path="dgit.sh",
        target=os.readlink(dgit),
    )


def apply_migration(
    project_root: Path | str,
    links: Iterable[LegacyLink],
    confirmed_paths: set[str] | None = None,
) -> tuple[str, ...]:
    """Apply confirmed legacy migrations without reading project secrets."""

    root = Path(project_root).resolve()
    confirmed = set(confirmed_paths) if confirmed_paths is not None else {
        link.path for link in links
    }
    changed: list[str] = []
    for link in links:
        if link.path not in confirmed:
            continue
        path = root / link.path
        if link.kind == "kit":
            _remove_symlink(path, link.path)
            changed.append(link.path)
        elif link.kind == "aidev":
            _remove_symlink(path, link.path)
            (root / "ai-dev").mkdir(parents=True, exist_ok=True)
            changed.append(link.path)
        elif link.kind == "dgit":
            _remove_symlink(path, link.path)
            _create_runtime_dgit_link(root / "dgit.sh")
            changed.append(link.path)
    _remove_legacy_exclude_patterns(root, confirmed)
    return tuple(changed)


def _resolved_target(path: Path) -> Path:
    try:
        return path.resolve(strict=False)
    except OSError:
        return Path(os.path.abspath(os.path.join(path.parent, os.readlink(path))))


def _is_within(path: Path, parent: Path) -> bool:
    try:
        path.relative_to(parent)
        return True
    except ValueError:
        return False


def _remove_symlink(path: Path, display_path: str) -> None:
    if not path.is_symlink():
        raise MigrationError(
            f"cannot migrate {display_path!r}: it is no longer a symlink"
        )
    path.unlink()


def _create_runtime_dgit_link(path: Path) -> None:
    temporary = path.with_name(f".{path.name}.ai-dev-new")
    if temporary.exists() or temporary.is_symlink():
        temporary.unlink()
    os.symlink("ai-dev/dev-tools/core/bin/dgit.sh", temporary)
    os.replace(temporary, path)


def _remove_legacy_exclude_patterns(root: Path, confirmed: set[str]) -> None:
    exclude = root / ".git" / "info" / "exclude"
    if not exclude.is_file():
        return
    original = exclude.read_text(encoding="utf-8")
    updated = _without_legacy_patterns(original, confirmed)
    if updated != original:
        atomic_write_bytes(exclude, updated.encode("utf-8"), 0o644)


def _without_legacy_patterns(text: str, confirmed: set[str]) -> str:
    begin = text.find(_EXCLUDE_BEGIN)
    end = text.find(_EXCLUDE_END, begin + len(_EXCLUDE_BEGIN)) if begin >= 0 else -1
    if begin < 0 or end < 0:
        return text
    block = text[begin + len(_EXCLUDE_BEGIN) : end]
    retained = [
        line
        for line in block.splitlines()
        if line.strip() and not _is_legacy_pattern(line.strip(), confirmed)
    ]
    replacement = ""
    if retained:
        replacement = "\n" + "\n".join(retained) + "\n"
    return (
        text[:begin]
        + _EXCLUDE_BEGIN
        + replacement
        + _EXCLUDE_END
        + text[end + len(_EXCLUDE_END) :]
    )


def _is_legacy_pattern(pattern: str, confirmed: set[str]) -> bool:
    normalized = pattern.rstrip("/")
    for path in confirmed:
        if path == "ai-dev" and normalized == "ai-dev":
            return True
        if path == "dgit.sh" and normalized == "dgit.sh":
            return True
        if path.startswith(".github/") and normalized == path.rstrip("/"):
            return True
    return False
