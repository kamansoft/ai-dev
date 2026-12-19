"""Installation strategy for Claude Code."""

from pathlib import Path
from typing import Any, ClassVar

from ..context import Detection, InstallContext
from ..plan import FileArtifact, JsonKeysArtifact, RegionArtifact
from ..registry import register_strategy
from ..render.frontmatter import render_frontmatter
from .base import Artifact, ToolStrategy
from .shared import (
    agent_body,
    agent_entry,
    component_enabled,
    mcp_server_values,
    mode_for,
    shared_rules_artifact,
    toolkit_path,
)

CLAUDE_RESTRICTED_TOOLS = ["Read", "Grep", "Glob", "Edit", "Write", "Bash", "WebFetch"]
CLAUDE_COMMANDS = {
    "plan": ("Plan a story with the ai-dev planner agent", "aidev-planner"),
    "implement": ("Implement an approved plan with the ai-dev implementer agent", "aidev-implementer"),
    "verify": ("Verify an implemented story with the ai-dev verifier agent", "aidev-verifier"),
}


@register_strategy
class ClaudeStrategy(ToolStrategy):
    """Render the project configuration understood by Claude Code."""

    id: ClassVar[str] = "claude"
    display_name: ClassVar[str] = "Claude Code"
    supported_components: ClassVar[frozenset[str]] = frozenset(
        {"agents", "skills", "rules", "hooks", "mcp", "commands"}
    )

    def detect(self, project_root: Path) -> Detection:
        """Return project-local evidence that Claude Code is in use."""

        evidence: list[str] = []
        for relative in (".claude", "CLAUDE.md"):
            if (project_root / relative).exists():
                evidence.append(relative)
        return Detection(present=bool(evidence), evidence=evidence)

    def plan(self, ctx: InstallContext) -> list[Artifact]:
        """Return Claude Code agents, skills, rules, hooks, MCP and commands."""

        artifacts: list[Artifact] = []
        if component_enabled(ctx, "agents"):
            artifacts.extend(self._agent_artifacts(ctx))
        if component_enabled(ctx, "skills"):
            artifacts.extend(self._skill_artifacts(ctx))
        if component_enabled(ctx, "rules"):
            artifacts.append(shared_rules_artifact(ctx, self.id))
            artifacts.append(
                RegionArtifact(
                    path="CLAUDE.md",
                    region="rules",
                    content="@AGENTS.md",
                    comment="html",
                    owner=self.id,
                )
            )
        if component_enabled(ctx, "hooks"):
            artifacts.append(self._settings_artifact())
        if component_enabled(ctx, "mcp"):
            artifacts.append(self._mcp_artifact(ctx))
        if component_enabled(ctx, "commands"):
            artifacts.extend(self._command_artifacts())
        return artifacts

    def _agent_artifacts(self, ctx: InstallContext) -> list[FileArtifact]:
        """Render the three canonical agents in Claude Code's agent format."""

        artifacts: list[FileArtifact] = []
        for agent_id in ("aidev-planner", "aidev-implementer", "aidev-verifier"):
            entry = agent_entry(ctx, agent_id)
            frontmatter: dict[str, Any] = {
                "name": agent_id,
                "description": entry["description"],
            }
            if agent_id in {"aidev-planner", "aidev-verifier"}:
                frontmatter["tools"] = list(CLAUDE_RESTRICTED_TOOLS)
            frontmatter["model"] = "inherit"
            content = render_frontmatter(frontmatter, agent_body(ctx, agent_id))
            artifacts.append(
                FileArtifact(
                    path=f".claude/agents/{agent_id}.md",
                    content=content.encode("utf-8"),
                    owner=self.id,
                )
            )
        return artifacts

    def _skill_artifacts(self, ctx: InstallContext) -> list[FileArtifact]:
        """Render the selected skills in Claude Code's private skill tree."""

        artifacts: list[FileArtifact] = []
        for item in ctx.kit.items:
            if item.get("kind") != "skill":
                continue
            source_dir = toolkit_path(ctx, item["source"])
            for source in sorted(source_dir.rglob("*")):
                if not source.is_file():
                    continue
                relative = source.relative_to(source_dir).as_posix()
                artifacts.append(
                    FileArtifact(
                        path=f".claude/skills/{item['id']}/{relative}",
                        content=source.read_bytes(),
                        mode=mode_for(source),
                        owner=self.id,
                    )
                )
        return artifacts

    def _settings_artifact(self) -> JsonKeysArtifact:
        """Render Claude Code hooks and secret-read permissions."""

        command = 'python3 "$CLAUDE_PROJECT_DIR"/ai-dev/hooks/aidev-guards.py --dialect claude'
        keys = {
            "/hooks/PreToolUse": [
                {
                    "matcher": "*",
                    "hooks": [
                        {
                            "type": "command",
                            "command": command,
                            "timeout": 15,
                        }
                    ],
                }
            ],
            "/hooks/UserPromptSubmit": [
                {
                    "hooks": [
                        {
                            "type": "command",
                            "command": command,
                            "timeout": 15,
                        }
                    ]
                }
            ],
            "/permissions/deny": ["Read(./.env)", "Read(./.env.*)"],
        }
        return JsonKeysArtifact(
            path=".claude/settings.json",
            keys=keys,
            format="json",
            owner=self.id,
        )

    def _mcp_artifact(self, ctx: InstallContext) -> JsonKeysArtifact:
        """Render the canonical MCP payload shared byte-for-byte with Copilot."""

        keys: dict[str, Any] = {
            f"/mcpServers/{name}": value
            for name, value in mcp_server_values(
                ctx,
                include_type=True,
                include_tools=True,
            ).items()
        }
        return JsonKeysArtifact(
            path=".mcp.json",
            keys=keys,
            format="json",
            owner=self.id,
        )

    def _command_artifacts(self) -> list[FileArtifact]:
        """Render the three Claude slash commands."""

        artifacts: list[FileArtifact] = []
        for name, (description, agent_id) in CLAUDE_COMMANDS.items():
            frontmatter = {
                "description": description,
                "argument-hint": "<story-id>",
            }
            body = (
                f"Delegate this request to the `{agent_id}` subagent. "
                "Use the supplied arguments as the story identifier and follow that agent's workflow.\n"
            )
            content = render_frontmatter(frontmatter, body).encode("utf-8")
            artifacts.append(
                FileArtifact(
                    path=f".claude/commands/aidev-{name}.md",
                    content=content,
                    owner=self.id,
                )
            )
        return artifacts
