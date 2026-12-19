"""Installation strategy for Cursor."""

import json
from pathlib import Path
from typing import Any, ClassVar

from ..context import Detection, InstallContext
from ..plan import FileArtifact, JsonKeysArtifact
from ..registry import register_strategy
from ..render.frontmatter import render_frontmatter
from .base import Artifact, ToolStrategy
from .shared import (
    agent_body,
    agent_entry,
    component_enabled,
    language_instruction_id,
    mcp_server_values,
    selected_instruction_bodies,
    shared_rules_artifact,
    shared_skill_artifacts,
)


@register_strategy
class CursorStrategy(ToolStrategy):
    """Render the project configuration understood by Cursor."""

    id: ClassVar[str] = "cursor"
    display_name: ClassVar[str] = "Cursor"
    supported_components: ClassVar[frozenset[str]] = frozenset(
        {"agents", "skills", "rules", "hooks", "mcp"}
    )

    def detect(self, project_root: Path) -> Detection:
        """Return project-local evidence that Cursor is in use."""

        evidence: list[str] = []
        for relative in (".cursor", ".cursorrules"):
            if (project_root / relative).exists():
                evidence.append(relative)
        return Detection(present=bool(evidence), evidence=evidence)

    def plan(self, ctx: InstallContext) -> list[Artifact]:
        """Return Cursor agents, skills, rules, hooks and MCP registrations."""

        artifacts: list[Artifact] = []
        if component_enabled(ctx, "agents"):
            artifacts.extend(self._agent_artifacts(ctx))
        if component_enabled(ctx, "skills"):
            artifacts.extend(shared_skill_artifacts(ctx, self.id))
        if component_enabled(ctx, "rules"):
            artifacts.append(shared_rules_artifact(ctx, self.id))
            artifacts.extend(self._rule_artifacts(ctx))
        if component_enabled(ctx, "hooks"):
            artifacts.append(self._hooks_artifact())
        if component_enabled(ctx, "mcp"):
            artifacts.append(self._mcp_artifact(ctx))
        return artifacts

    def limitations(self, ctx: InstallContext) -> list[str]:
        """Return Cursor's native agent restriction limitation."""

        return [
            "Cursor cannot restrict planner or verifier tools, so the guard hook is the only enforcement, "
            "and readonly is impossible for agents that write notes."
        ]

    def _agent_artifacts(self, ctx: InstallContext) -> list[FileArtifact]:
        """Render the three canonical agents in Cursor's agent format."""

        artifacts: list[FileArtifact] = []
        for agent_id in ("aidev-planner", "aidev-implementer", "aidev-verifier"):
            entry = agent_entry(ctx, agent_id)
            frontmatter = {
                "name": agent_id,
                "description": entry["description"],
                "model": "inherit",
            }
            content = render_frontmatter(frontmatter, agent_body(ctx, agent_id))
            artifacts.append(
                FileArtifact(
                    path=f".cursor/agents/{agent_id}.md",
                    content=content.encode("utf-8"),
                    owner=self.id,
                )
            )
        return artifacts

    def _rule_artifacts(self, ctx: InstallContext) -> list[FileArtifact]:
        """Render the selected language instruction as a Cursor rule."""

        instruction_id = language_instruction_id(ctx)
        if instruction_id is None:
            return []
        bodies = dict(selected_instruction_bodies(ctx))
        body = bodies.get(instruction_id)
        if body is None:
            return []
        globs = _globs_for_instruction(ctx, instruction_id)
        content = render_frontmatter(
            {
                "description": f"ai-dev rules for {instruction_id}",
                "globs": globs,
                "alwaysApply": False,
            },
            f"{body}\n",
        ).encode("utf-8")
        return [
            FileArtifact(
                path=f".cursor/rules/{instruction_id}.mdc",
                content=content,
                owner=self.id,
            )
        ]

    def _hooks_artifact(self) -> FileArtifact:
        """Render the Cursor hook configuration with fail-closed enforcement."""

        command = {
            "type": "command",
            "command": "python3 ai-dev/hooks/aidev-guards.py --dialect cursor",
            "timeout": 15,
            "failClosed": True,
        }
        data = {
            "version": 1,
            "hooks": {
                "preToolUse": [command],
                "beforeShellExecution": [command],
            },
        }
        return FileArtifact(
            path=".cursor/hooks.json",
            content=_json_bytes(data),
            owner=self.id,
        )

    def _mcp_artifact(self, ctx: InstallContext) -> JsonKeysArtifact:
        """Render the Cursor MCP registrations in stdio format."""

        keys: dict[str, Any] = {
            f"/mcpServers/{name}": value
            for name, value in mcp_server_values(
                ctx,
                include_type=True,
                include_tools=False,
            ).items()
        }
        return JsonKeysArtifact(
            path=".cursor/mcp.json",
            keys=keys,
            format="json",
            owner=self.id,
        )


def _globs_for_instruction(ctx: InstallContext, instruction_id: str) -> list[str]:
    """Return the glob patterns associated with one canonical instruction."""

    for instruction in ctx.kit.instructions:
        if instruction.get("id") == instruction_id:
            applies_to = str(instruction.get("applies_to", "**"))
            return [applies_to]
    raise KeyError(f"unknown canonical instruction {instruction_id!r}")


def _json_bytes(data: Any) -> bytes:
    """Serialize JSON deterministically for a whole-file artifact."""

    return (json.dumps(data, indent=2, ensure_ascii=False, sort_keys=True) + "\n").encode(
        "utf-8"
    )
