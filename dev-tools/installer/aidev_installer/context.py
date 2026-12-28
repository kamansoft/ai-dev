"""Installer context and shared data shapes."""

from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Mapping

from .kit import KitModel


GitignoreMode = Literal["no", "local", "shared"]


@dataclass(frozen=True)
class Detection:
    """Evidence that a supported tool is present in a project."""

    present: bool
    evidence: list[str]


@dataclass(frozen=True)
class InstallContext:
    """Immutable inputs shared by every installation strategy."""

    project_root: Path
    toolkit_root: Path
    toolkit_version: str
    profile: str
    language: str
    gitignore: GitignoreMode
    components: frozenset[str]
    kit: KitModel
    options: Mapping[str, str]
    track_notes: bool = True
    track_ai_dev: bool = True
    allow_track: tuple[str, ...] = ()
