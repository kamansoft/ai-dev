"""GitHub Copilot installation strategy."""

import json
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any, ClassVar

from ..context import Detection, InstallContext
from ..plan import FileArtifact, JsonKeysArtifact
from ..registry import register_strategy
from ..render.frontmatter import render_frontmatter
from ..render.template import render_template
from . import shared
from .base import Artifact, ToolStrategy, WizardOption

TEMPLATE_ROOT = Path(__file__).resolve().parents[2] / "templates" / "copilot"
AGENT_TEMPLATE = TEMPLATE_ROOT / "agents" / "agent.md.tmpl"
HOOKS_TEMPLATE = TEMPLATE_ROOT / "hooks" / "aidev-guards.json.tmpl"
SKILLS_ROOT = ".github/skills"
INSTRUCTIONS_ROOT = ".github/instructions"
ARGUMENT_HINTS = {
    "aidev-planner": "A story or ticket id (for example PROJ-123) to research and plan.",
    "aidev-implementer": "The story id and which approved plan or phase to implement.",
    "aidev-verifier": (
        "The story id to verify, and the environment (LOCAL or the one the developer names)."
    ),
}
COPILOT_CONFIG_PATHS = (
    ".github/copilot-instructions.md",
    ".github/copilot-instructions",
    "copilot-instructions.md",
    ".copilot/config.json",
    ".copilot/mcp.json",
    "copilot.config.json",
)
SKILL_NAME_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


class UnsupportedCapability(ValueError):
    """Raised when a canonical capability has no Copilot mapping."""

    def __init__(self, agent_id: str, capability: str) -> None:
        """Create an error naming the agent and unsupported capability."""

        super().__init__(f"agent {agent_id!r} has no Copilot mapping for {capability!r}")


@register_strategy
class CopilotStrategy(ToolStrategy):
    """Render the canonical kit as GitHub Copilot project configuration."""

    id: ClassVar[str] = "copilot"
    display_name: ClassVar[str] = "GitHub Copilot"
    supported_components: ClassVar[frozenset[str]] = frozenset(
        {"agents", "skills", "rules", "hooks", "mcp"}
    )

    def detect(self, project_root: Path) -> Detection:
        """Return project evidence that Copilot configuration is present."""

        root = Path(project_root)
        evidence: list[str] = []
        for directory in (".github", ".vscode"):
            if (root / directory).is_dir():
                evidence.append(f"{directory}/")
        for relative in COPILOT_CONFIG_PATHS:
            if (root / relative).exists():
                evidence.append(relative)
        return Detection(present=bool(evidence), evidence=evidence)

    def options(self) -> list[WizardOption]:
        """Return the optional legacy VS Code MCP question."""

        return [
            WizardOption(
                id="copilot.legacy_vscode_mcp",
                prompt="Also write the legacy .vscode/mcp.json file?",
                default="no",
                choices=("yes", "no"),
            )
        ]

    def plan(self, ctx: InstallContext) -> list[Artifact]:
        """Return every selected Copilot artifact without writing to disk."""

        artifacts: list[Artifact] = []
        if shared.component_enabled(ctx, "agents"):
            artifacts.extend(_agent_artifacts(ctx))
        if shared.component_enabled(ctx, "skills"):
            artifacts.extend(_skill_artifacts(ctx))
        if shared.component_enabled(ctx, "rules"):
            artifacts.append(shared.shared_rules_artifact(ctx, "copilot"))
            artifacts.extend(_instruction_artifacts(ctx))
        if shared.component_enabled(ctx, "hooks"):
            artifacts.append(_hooks_artifact())
        if shared.component_enabled(ctx, "mcp"):
            artifacts.append(_mcp_artifact(ctx))
            if ctx.options.get("copilot.legacy_vscode_mcp") == "yes":
                artifacts.append(_legacy_vscode_mcp_artifact(ctx))
        return artifacts

    def limitations(self, ctx: InstallContext) -> list[str]:
        """Return Copilot-specific installation limitations."""

        return [
            "The VS Code Local harness is removed in February 2027.",
            "The Copilot CLI reads .agents/skills while this strategy emits .github/skills.",
        ]

    def post_install_notes(self, ctx: InstallContext) -> list[str]:
        """Return notes needed after a Copilot installation."""

        return [
            "Trust this folder in VS Code so Copilot loads the repository hooks and custom agents."
        ]


def _agent_artifacts(ctx: InstallContext) -> list[FileArtifact]:
    """Return the three Copilot custom-agent files."""

    template = _read_template(AGENT_TEMPLATE)
    artifacts: list[FileArtifact] = []
    for entry in ctx.kit.agents:
        agent_id = str(entry["id"])
        argument_hint = ARGUMENT_HINTS.get(agent_id)
        if argument_hint is None:
            raise ValueError(f"missing Copilot argument hint for agent {agent_id!r}")
        capabilities = entry.get("capabilities")
        if not isinstance(capabilities, Mapping):
            raise ValueError(f"agent {agent_id!r} has no capability mapping")
        tools = _tools_for(agent_id, capabilities)
        rendered_tools = "".join(f"  - {json.dumps(tool)}\n" for tool in tools)
        hooks = _planner_hooks() if agent_id == "aidev-planner" else ""
        content = render_template(
            template,
            {
                "name": agent_id,
                "description": json.dumps(str(entry["description"]), ensure_ascii=False),
                "argument_hint": json.dumps(argument_hint, ensure_ascii=False),
                "tools": rendered_tools,
                "hooks": hooks,
                "body": shared.agent_body(ctx, agent_id),
            },
        )
        artifacts.append(
            FileArtifact(
                path=f".github/agents/{agent_id}.agent.md",
                content=content.encode("utf-8"),
                owner="copilot",
            )
        )
    return artifacts


def _tools_for(agent_id: str, capabilities: Mapping[str, Any]) -> tuple[str, ...]:
    """Map canonical capabilities to Copilot tool names."""

    supported = {"read", "search", "edit", "execute", "web", "delegate", "todo"}
    unknown = set(capabilities) - supported
    if unknown:
        raise UnsupportedCapability(agent_id, sorted(unknown)[0])
    if capabilities.get("delegate"):
        raise UnsupportedCapability(agent_id, "delegate")
    tools: list[str] = []
    tools.extend(_simple_tools(capabilities, ("read", "search")))
    tools.extend(_action_tools(capabilities, ("edit", "execute")))
    if capabilities.get("web"):
        tools.append("web")
    if "todo" not in capabilities or capabilities.get("todo"):
        tools.append("todo")
    return tuple(tools)


def _simple_tools(capabilities: Mapping[str, Any], names: tuple[str, ...]) -> list[str]:
    """Return the enabled tools of a plain capability group."""

    return [name for name in names if capabilities.get(name)]


def _action_tools(capabilities: Mapping[str, Any], names: tuple[str, ...]) -> list[str]:
    """Return the enabled tools of a capability group that may be switched off."""

    return [
        name
        for name in names
        if capabilities.get(name) not in (None, False, "none")
    ]


def _planner_hooks() -> str:
    """Return the planner-scoped Copilot hook block."""

    return (
        "hooks:\n"
        "  PreToolUse:\n"
        "    - type: command\n"
        "      command: python3 ./ai-dev/hooks/aidev-planner-guard.py\n"
        "      timeout: 10\n"
    )


def _skill_artifacts(ctx: InstallContext) -> list[FileArtifact]:
    """Return the selected skill trees under `.github/skills`."""

    for skill_id, name in shared.skill_names(ctx).items():
        if name != skill_id:
            raise ValueError(
                f"skill {skill_id!r} has frontmatter name {name!r}; it must match its folder"
            )
        if len(name) > 64:
            raise ValueError(f"skill {skill_id!r} has a frontmatter name longer than 64 characters")
        if not SKILL_NAME_PATTERN.fullmatch(name):
            raise ValueError(f"skill {skill_id!r} has an invalid Copilot frontmatter name")
    return shared.skill_artifacts(ctx, "copilot", SKILLS_ROOT)


def _instruction_artifacts(ctx: InstallContext) -> list[FileArtifact]:
    """Return the selected Copilot instruction files."""

    return shared.instruction_artifacts(ctx, "copilot", INSTRUCTIONS_ROOT)


def _hooks_artifact() -> FileArtifact:
    """Return the Copilot guard-hook configuration file."""

    content = render_template(_read_template(HOOKS_TEMPLATE), {})
    json.loads(content)
    return FileArtifact(
        path=".github/hooks/aidev-guards.json",
        content=content.encode("utf-8"),
        owner="copilot",
    )


def _mcp_artifact(ctx: InstallContext) -> JsonKeysArtifact:
    """Return the shared `.mcp.json` keyed merge artifact."""

    return shared.mcp_artifact(ctx, "copilot", ".mcp.json", "/mcpServers/")


def _legacy_vscode_mcp_artifact(ctx: InstallContext) -> JsonKeysArtifact:
    """Return the optional legacy VS Code MCP keyed merge artifact."""

    return shared.mcp_artifact(ctx, "copilot", ".vscode/mcp.json", "/servers/")


def _read_template(path: Path) -> str:
    """Read one Copilot template."""

    return path.read_text(encoding="utf-8")
