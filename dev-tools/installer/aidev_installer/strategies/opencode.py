"""OpenCode V2 installation strategy."""

import json
from pathlib import Path
from typing import Any, ClassVar

from ..context import Detection, InstallContext
from ..plan import FileArtifact, JsonKeysArtifact
from ..registry import register_strategy
from . import shared
from .base import Artifact, ToolStrategy

TEMPLATE_ROOT = "dev-tools/installer/templates/opencode"
CONFIG_PATH = "opencode.json"
AGENT_ROOT = ".opencode/agents"
COMMAND_ROOT = ".opencode/commands"
PLUGIN_ROOT = ".opencode/plugins/aidev-guards"
AGENT_COLORS = {
    "aidev-planner": "#2563eb",
    "aidev-implementer": "#16a34a",
    "aidev-verifier": "#9333ea",
}


@register_strategy
class OpenCodeStrategy(ToolStrategy):
    """Render the canonical kit as OpenCode V2 project configuration."""

    id: ClassVar[str] = "opencode"
    display_name: ClassVar[str] = "OpenCode"
    supported_components: ClassVar[frozenset[str]] = frozenset(
        {"agents", "skills", "rules", "hooks", "mcp", "commands"}
    )

    def detect(self, project_root: Path) -> Detection:
        """Return evidence that the project contains OpenCode configuration."""

        root = Path(project_root)
        evidence: list[str] = []
        if (root / ".opencode").is_dir():
            evidence.append(".opencode/")
        return Detection(present=bool(evidence), evidence=evidence)

    def plan(self, ctx: InstallContext) -> list[Artifact]:
        """Return every selected OpenCode artifact without writing to disk."""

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
            artifacts.extend(self._plugin_artifacts(ctx))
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
                    format="json",
                    owner=self.id,
                )
            )
        return artifacts

    def limitations(self, ctx: InstallContext) -> list[str]:
        """Return the OpenCode schema and plugin-version caveats."""

        return [
            "OpenCode V1 to V2 divergence is material: this strategy emits V2 "
            "agent permissions with shell and subagent actions; V1 agent files "
            "and V1 plugins are not compatible and must be migrated separately."
        ]

    def post_install_notes(self, ctx: InstallContext) -> list[str]:
        """Return the OpenCode trust and restart prompts after installation."""

        return [
            "Trust this project in OpenCode so it can load the project agents, "
            "commands, and ai-dev guard plugin.",
            "OpenCode V2 is required; restart the OpenCode session after installing "
            "or updating the configuration.",
        ]

    def _agent_artifacts(self, ctx: InstallContext) -> list[FileArtifact]:
        """Return the three OpenCode V2 agent files."""

        return [
            FileArtifact(
                path=f"{AGENT_ROOT}/{agent_id}.md",
                content=self._agent_content(ctx, agent_id).encode("utf-8"),
                owner=self.id,
            )
            for agent_id in AGENT_COLORS
        ]

    def _agent_content(self, ctx: InstallContext, agent_id: str) -> str:
        """Render one OpenCode V2 agent with native permissions only."""

        metadata = shared.agent_entry(ctx, agent_id)
        header = (
            f"description: {json.dumps(metadata['description'], ensure_ascii=False)}\n"
            "mode: primary\n"
            f"color: {json.dumps(AGENT_COLORS[agent_id], ensure_ascii=False)}\n"
        )
        header += "permissions:\n"
        for action, resource, effect in self._permissions(agent_id):
            header += f"  - action: {json.dumps(action)}\n"
            header += f"    resource: {json.dumps(resource)}\n"
            header += f"    effect: {json.dumps(effect)}\n"
        return f"---\n{header}---\n{shared.agent_body(ctx, agent_id)}"

    def _permissions(self, agent_id: str) -> tuple[tuple[str, str, str], ...]:
        """Return the ordered OpenCode V2 permission rules for one role."""

        if agent_id == "aidev-planner":
            return (
                ("edit", "*", "deny"),
                ("edit", "projects-dev-notes/**", "allow"),
                ("edit", "ai-dev/projects-dev-notes/**", "allow"),
                ("edit", "openspec/changes/**", "allow"),
                ("shell", "*", "deny"),
            ) + tuple(
                ("shell", pattern, "allow")
                for pattern in shared.PLANNER_BASH_ALLOWLIST
            ) + (
                ("subagent", "*", "deny"),
                ("external_directory", "*", "ask"),
            )
        if agent_id == "aidev-implementer":
            return (
                ("edit", "*", "allow"),
                ("shell", "*", "ask"),
                ("subagent", "*", "deny"),
                ("external_directory", "*", "ask"),
            )
        return (
            ("edit", "*", "deny"),
            ("edit", "**/logs/**", "allow"),
            ("edit", "**/scripts/**", "allow"),
            ("shell", "*", "ask"),
            ("subagent", "*", "deny"),
            ("external_directory", "*", "ask"),
        )

    def _config_keys(self, ctx: InstallContext) -> dict[str, Any]:
        """Return the keyed OpenCode configuration merges for selected components."""

        keys: dict[str, Any] = {}
        if shared.component_enabled(ctx, "rules"):
            instruction_id = shared.language_instruction_id(ctx)
            instructions = []
            if instruction_id is not None:
                instructions.append(f"ai-dev/instructions/{instruction_id}.md")
            keys["/instructions"] = instructions
        if shared.component_enabled(ctx, "mcp"):
            for server in shared.mcp_servers(ctx):
                keys[f"/mcp/servers/{server['name']}"] = {
                    "type": "local",
                    "command": [server["command"], *server["args"]],
                }
        return keys

    def _plugin_artifacts(self, ctx: InstallContext) -> list[FileArtifact]:
        """Return the OpenCode plugin directory as whole-file artifacts."""

        return [
            shared.template_artifact(
                ctx,
                TEMPLATE_ROOT,
                "plugins/aidev-guards/index.ts",
                f"{PLUGIN_ROOT}/index.ts",
                self.id,
            ),
            shared.template_artifact(
                ctx,
                TEMPLATE_ROOT,
                "plugins/aidev-guards/package.json",
                f"{PLUGIN_ROOT}/package.json",
                self.id,
            ),
        ]
