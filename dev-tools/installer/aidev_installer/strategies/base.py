"""Base contract for tool installation strategies."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Any, ClassVar

from ..context import Detection, InstallContext
from ..plan import FileArtifact, JsonKeysArtifact, RegionArtifact

Artifact = FileArtifact | RegionArtifact | JsonKeysArtifact


@dataclass(frozen=True)
class WizardOption:
    """An extra question a strategy asks during the wizard."""

    id: str
    prompt: str
    default: str = ""
    choices: tuple[str, ...] = ()


@dataclass(frozen=True)
class Finding:
    """A verification finding reported by a strategy."""

    severity: str
    message: str
    path: str = ""


class ToolStrategy(ABC):
    """Contract every tool installation strategy implements."""

    id: ClassVar[str] = ""
    display_name: ClassVar[str] = ""
    supported_components: ClassVar[frozenset[str]] = frozenset()

    @abstractmethod
    def detect(self, project_root: Path) -> Detection:
        """Return the evidence that the tool is present in the project."""

    @abstractmethod
    def plan(self, ctx: InstallContext) -> list[Artifact]:
        """Return the artifacts the tool needs without touching the filesystem."""

    def options(self) -> list[WizardOption]:
        """Return the extra wizard questions for this tool."""

        return []

    def limitations(self, ctx: InstallContext) -> list[str]:
        """Return the documented limitations of this installation."""

        return []

    def verify(self, ctx: InstallContext, lock: Any) -> list[Finding]:
        """Return the tool-specific verification findings."""

        return []

    def post_install_notes(self, ctx: InstallContext) -> list[str]:
        """Return the notes shown after a successful installation."""

        return []
