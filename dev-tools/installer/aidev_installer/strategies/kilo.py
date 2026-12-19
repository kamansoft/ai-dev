"""Kilo Code installation strategy."""

import json
from pathlib import Path
from typing import Any, ClassVar

from ..context import Detection, InstallContext
from ..plan import FileArtifact, JsonKeysArtifact
from ..registry import register_strategy
from . import shared
from .base import Artifact, ToolStrategy

TEMPLATE_ROOT = "dev-tools/installer/templates/kilo"
CONFIG_PATH = "kilo.jsonc"
AGENT_ROOT = ".kilo/agents"
COMMAND_ROOT = ".kilo/commands"
PLUGIN_PATH = ".kilo/plugin/aidev-guards.ts"
AGENT_COLORS = {
    "aidev-planner": "#2563eb",
    "aidev-implementer": "#16a34a",
    "aidev-verifier": "#9333ea",
}


@register_strategy
class KiloStrategy(ToolStrategy):
    """Render the canonical kit as Kilo Code project configuration."""

    id: ClassVar[str] = "kilo"
    display_name: ClassVar[str] = "Kilo Code"
    supported_components: ClassVar[frozenset[str]] = frozenset(
        {"agents", "skills", "rules", "hooks", "mcp", "commands"}
    )

    def detect(self, project_root: Path) -> Detection:
        """Return evidence that the project contains Kilo configuration."""

        root = Path(project_root)
        evidence: list[str] = []
        if (root / ".kilo").is_dir():
            evidence.append(".kilo/")
        return Detection(present=bool(evidence), evidence=evidence)

    def plan(self, ctx: InstallContext) -> list[Artifact]:
        """Return every selected Kilo artifact without writing to disk."""

        artifacts: list[Artifact] = []
        if shared.component_enabled(ctx, "agents"):
            artifacts.extend(self._agent_artifacts(ctx))
        if shared.component_enabled(ctx, "skills"):
            artifacts.extend(shared.shared_skill_artifacts(ctx, self.id))
        if shared.component_enabled(ctx, "rules"):
            artifacts.append(shared.shared_rules_artifact(ctx, self.id))
            instruction = shared.language_instruction_artifact(ctx, self.id)
            if instruction is not None:
                artifacts.append(instruction)
        if shared.component_enabled(ctx, "hooks"):
            artifacts.append(
                shared.template_artifact(
                    ctx,
                    TEMPLATE_ROOT,
                    "plugin/aidev-guards.ts",
                    PLUGIN_PATH,
                    self.id,
                )
            )
        if shared.component_enabled(ctx, "commands"):
            artifacts.extend(
                shared.command_artifacts(ctx, TEMPLATE_ROOT, COMMAND_ROOT, self.id)
            )
        config_keys = self._config_keys(ctx)
        if config_keys:
            artifacts.append(
                JsonKeysArtifact(
                    path=CONFIG_PATH,
                    keys=config_keys,
                    format="jsonc",
                    owner=self.id,
                )
            )
        return artifacts

    def limitations(self, ctx: InstallContext) -> list[str]:
        """Return the Kilo format caveats still awaiting a live spike."""

        return [
            "Kilo project directory names remain a Phase 0 spike item: this strategy "
            "uses plural .kilo/agents/ and .kilo/commands/; verify the installed "
            "Kilo version does not require singular .kilo/agent/ or .kilo/command/."
        ]

    def post_install_notes(self, ctx: InstallContext) -> list[str]:
        """Return the Kilo trust and restart prompts shown after installation."""

        return [
            "Trust this project in Kilo Code so it can load the project agents, "
            "commands, and ai-dev guard plugin.",
            "The Kilo guard plugin runs python3 from the project root; restart the "
            "Kilo session after installing or updating the configuration.",
        ]

    def _agent_artifacts(self, ctx: InstallContext) -> list[FileArtifact]:
        """Return the three Kilo agent files."""

        return [
            FileArtifact(
                path=f"{AGENT_ROOT}/{agent_id}.md",
                content=self._agent_content(ctx, agent_id).encode("utf-8"),
                owner=self.id,
            )
            for agent_id in AGENT_COLORS
        ]

    def _agent_content(self, ctx: InstallContext, agent_id: str) -> str:
        """Render one Kilo agent with native permission frontmatter."""

        metadata = shared.agent_entry(ctx, agent_id)
        header = (
            f"description: {json.dumps(metadata['description'], ensure_ascii=False)}\n"
            "mode: primary\n"
            f"color: {json.dumps(AGENT_COLORS[agent_id], ensure_ascii=False)}\n"
        )
        header += self._permission_yaml(agent_id)
        return f"---\n{header}---\n{shared.agent_body(ctx, agent_id)}"

    def _permission_yaml(self, agent_id: str) -> str:
        """Render ordered Kilo permission maps with catch-all rules first."""

        if agent_id == "aidev-planner":
            edit = (
                ("*", "deny"),
                ("projects-dev-notes/**", "allow"),
                ("ai-dev/projects-dev-notes/**", "allow"),
                ("openspec/changes/**", "allow"),
            )
            bash = (("*", "deny"),) + tuple(
                (pattern, "allow") for pattern in shared.PLANNER_BASH_ALLOWLIST
            )
            return _render_kilo_permissions(
                {
                    "edit": edit,
                    "bash": bash,
                    "task": (("deny",),),
                }
            )
        if agent_id == "aidev-implementer":
            return _render_kilo_permissions(
                {
                    "edit": (("allow",),),
                    "bash": (("ask",),),
                    "task": (("deny",),),
                }
            )
        edit = (
            ("*", "deny"),
            ("**/logs/**", "allow"),
            ("**/scripts/**", "allow"),
        )
        return _render_kilo_permissions(
            {
                "edit": edit,
                "bash": (("ask",),),
                "task": (("deny",),),
            }
        )

    def _config_keys(self, ctx: InstallContext) -> dict[str, Any]:
        """Return the keyed Kilo configuration merges for selected components."""

        keys: dict[str, Any] = {}
        if shared.component_enabled(ctx, "rules"):
            instruction_id = shared.language_instruction_id(ctx)
            instructions = []
            if instruction_id is not None:
                instructions.append(f"ai-dev/instructions/{instruction_id}.md")
            keys["/instructions"] = instructions
        if shared.component_enabled(ctx, "mcp"):
            for server in shared.mcp_servers(ctx):
                keys[f"/mcp/{server['name']}"] = {
                    "type": "local",
                    "command": [server["command"], *server["args"]],
                    "enabled": True,
                }
        return keys


def _render_kilo_permissions(
    permissions: dict[str, tuple[tuple[str, ...], ...]],
) -> str:
    """Render one Kilo permission mapping in deterministic YAML."""

    lines = ["permission:"]
    for name, entries in permissions.items():
        if len(entries) == 1 and len(entries[0]) == 1:
            lines.append(f"  {name}: {entries[0][0]}")
            continue
        lines.append(f"  {name}:")
        for pattern, effect in entries:
            lines.append(f"    {json.dumps(pattern)}: {effect}")
    return "\n".join(lines) + "\n"
