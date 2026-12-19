"""Helpers shared by the tool strategies."""

from pathlib import Path
from typing import Any

from ..context import InstallContext
from ..plan import FileArtifact, JsonKeysArtifact, RegionArtifact
from ..render.frontmatter import render_frontmatter
from ..render.template import render_template

SHARED_SKILLS_ROOT = ".agents/skills"
SHARED_RULES_PATH = "AGENTS.md"
SHARED_RULES_REGION = "rules"
GOLDEN_RULES_SOURCE = "instructions/aidev-golden-rules.instructions.md"
COMPONENTS = ("agents", "skills", "rules", "hooks", "mcp", "commands")
LANGUAGE_INSTRUCTION_IDS = {
    "nestjs-typescript": "aidev-nestjs-typescript",
    "typescript": "aidev-nestjs-typescript",
    "python": "aidev-python",
    "php": "aidev-php",
}
PLANNER_BASH_ALLOWLIST = (
    "cat *",
    "head *",
    "tail *",
    "wc *",
    "grep *",
    "jq *",
    "diff *",
    "ls *",
    "find *",
    "du *",
    "stat *",
    "echo *",
    "pwd *",
    "date *",
    "basename *",
    "dirname *",
    "realpath *",
    "git status *",
    "git log *",
    "git diff *",
    "git show *",
    "git blame *",
    "git grep *",
    "git ls-files *",
    "git branch --list *",
    "gh view *",
    "gh list *",
    "gh search *",
    "docker ps *",
    "docker images *",
    "docker logs *",
    "docker inspect *",
    "docker compose ps *",
    "docker compose logs *",
    "docker compose config --quiet *",
    "env-view.sh *",
    "install.sh --check *",
    "status.sh *",
    "ub.sh uml ir *",
    "ub.sh uml render *",
    "mkdir -p projects-dev-notes/*",
    "mkdir -p ai-dev/projects-dev-notes/*",
)
COMMAND_SPECS = (
    (
        "aidev-plan",
        "Plan an ai-dev story",
        "aidev-planner",
        "Plan the ai-dev story $ARGUMENTS. Follow the planner workflow, write only "
        "story notes and OpenSpec planning artifacts, and stop for plan approval.",
    ),
    (
        "aidev-implement",
        "Implement an approved ai-dev plan",
        "aidev-implementer",
        "Implement the approved ai-dev plan $ARGUMENTS. Follow the implementer "
        "workflow, work in Docker, and hand off to the verifier.",
    ),
    (
        "aidev-verify",
        "Verify an implemented ai-dev story",
        "aidev-verifier",
        "Verify the implemented ai-dev story $ARGUMENTS. Follow the verifier "
        "workflow, report every failure, and write only logs and reports.",
    ),
)


def toolkit_path(ctx: InstallContext, relative: str) -> Path:
    """Return the absolute path of a file inside the toolkit's agent-kit folder."""

    return Path(ctx.toolkit_root) / "agent-kit" / relative


def read_source(ctx: InstallContext, relative: str) -> bytes:
    """Read a canonical kit source file."""

    return toolkit_path(ctx, relative).read_bytes()


def mode_for(path: Path) -> int:
    """Return the install mode of a copied file."""

    if path.suffix in {".sh", ".py"}:
        return 0o755
    return 0o644


def strip_frontmatter(text: str) -> str:
    """Remove a leading YAML frontmatter block from a Markdown document."""

    if not text.startswith("---\n"):
        return text
    end = text.find("\n---\n", 3)
    if end < 0:
        return text
    return text[end + len("\n---\n") :]


def golden_rules_text(ctx: InstallContext) -> str:
    """Return the always-on rules body used by the shared AGENTS.md region."""

    body = strip_frontmatter(read_source(ctx, GOLDEN_RULES_SOURCE).decode("utf-8"))
    return body.strip()


def shared_rules_artifact(ctx: InstallContext, owner: str) -> RegionArtifact:
    """Return the shared AGENTS.md rules region."""

    return RegionArtifact(
        path=SHARED_RULES_PATH,
        region=SHARED_RULES_REGION,
        content=golden_rules_text(ctx),
        comment="html",
        owner=owner,
    )


def shared_skill_artifacts(ctx: InstallContext, owner: str) -> list[FileArtifact]:
    """Return the shared `.agents/skills/` tree for every selected skill."""

    return skill_artifacts(ctx, owner, SHARED_SKILLS_ROOT)


def skill_artifacts(ctx: InstallContext, owner: str, root: str) -> list[FileArtifact]:
    """Return the selected skill trees copied below one root folder."""

    artifacts: list[FileArtifact] = []
    for item in ctx.kit.items:
        if item.get("kind") != "skill":
            continue
        source_dir = toolkit_path(ctx, item["source"])
        if not (source_dir / "SKILL.md").is_file():
            raise ValueError(f"selected skill {item['id']!r} has no SKILL.md")
        for source in sorted(source_dir.rglob("*")):
            if not source.is_file():
                continue
            relative = source.relative_to(source_dir).as_posix()
            artifacts.append(
                FileArtifact(
                    path=f"{root}/{item['id']}/{relative}",
                    content=source.read_bytes(),
                    mode=mode_for(source),
                    owner=owner,
                )
            )
    return artifacts


def skill_names(ctx: InstallContext) -> dict[str, str]:
    """Return the frontmatter name of every selected skill, keyed by identifier."""

    names: dict[str, str] = {}
    for item in ctx.kit.items:
        if item.get("kind") != "skill":
            continue
        source_dir = toolkit_path(ctx, item["source"])
        skill_file = source_dir / "SKILL.md"
        if not skill_file.is_file():
            raise ValueError(f"selected skill {item['id']!r} has no SKILL.md")
        names[str(item["id"])] = frontmatter_value(skill_file.read_text(encoding="utf-8"), "name")
    return names


def frontmatter_value(text: str, key: str) -> str:
    """Return one scalar value of a Markdown frontmatter block."""

    if not text.startswith("---\n"):
        return ""
    end = text.find("\n---\n", 3)
    if end < 0:
        return ""
    for line in text[4:end].splitlines():
        if line.startswith(f"{key}:"):
            return line.split(":", 1)[1].strip().strip('"').strip("'")
    return ""


def selected_instruction_bodies(ctx: InstallContext) -> tuple[tuple[str, str], ...]:
    """Return the identifier and body of every selected instruction."""

    bodies: list[tuple[str, str]] = []
    for instruction in ctx.kit.instructions:
        body = strip_frontmatter(
            read_source(ctx, instruction["body"]).decode("utf-8")
        ).strip()
        bodies.append((instruction["id"], body))
    return tuple(bodies)


def agent_body(ctx: InstallContext, agent_id: str) -> str:
    """Return the prompt body of a canonical agent."""

    for agent in ctx.kit.agents:
        if agent.get("id") == agent_id:
            return read_source(ctx, agent["body"]).decode("utf-8")
    raise KeyError(f"unknown canonical agent {agent_id!r}")


def agent_entry(ctx: InstallContext, agent_id: str) -> dict[str, Any]:
    """Return the canonical metadata of one agent."""

    for agent in ctx.kit.agents:
        if agent.get("id") == agent_id:
            return agent
    raise KeyError(f"unknown canonical agent {agent_id!r}")


def mcp_servers(ctx: InstallContext) -> tuple[dict[str, Any], ...]:
    """Return the canonical MCP launch entries."""

    return tuple(ctx.kit.mcp_servers)


def component_enabled(ctx: InstallContext, component: str) -> bool:
    """Return whether a component is selected for this installation."""

    return component in ctx.components


def language_instruction_id(ctx: InstallContext) -> str | None:
    """Return the instruction identifier that matches the selected language."""

    return LANGUAGE_INSTRUCTION_IDS.get(ctx.language)


def language_instruction_artifact(ctx: InstallContext, owner: str) -> FileArtifact | None:
    """Return the rendered language instruction file of the project runtime."""

    instruction_id = language_instruction_id(ctx)
    if instruction_id is None:
        return None
    bodies = dict(selected_instruction_bodies(ctx))
    body = bodies.get(instruction_id)
    if body is None:
        return None
    return FileArtifact(
        path=f"ai-dev/instructions/{instruction_id}.md",
        content=f"{body}\n".encode("utf-8"),
        owner=owner,
    )


def template_text(ctx: InstallContext, template_root: str, relative: str) -> str:
    """Read one template of a tool from the toolkit."""

    path = Path(ctx.toolkit_root) / template_root / relative
    return path.read_text(encoding="utf-8")


def template_artifact(
    ctx: InstallContext,
    template_root: str,
    relative: str,
    target: str,
    owner: str,
    variables: dict[str, str] | None = None,
) -> FileArtifact:
    """Return one rendered template as a whole-file artifact."""

    content = render_template(template_text(ctx, template_root, relative), variables or {})
    return FileArtifact(path=target, content=content.encode("utf-8"), owner=owner)


def command_artifacts(
    ctx: InstallContext,
    template_root: str,
    command_root: str,
    owner: str,
) -> list[FileArtifact]:
    """Return the plan, implement and verify command files of one tool."""

    artifacts: list[FileArtifact] = []
    for name, description, agent_id, prompt in COMMAND_SPECS:
        artifacts.append(
            template_artifact(
                ctx,
                template_root,
                f"commands/{name}.md",
                f"{command_root}/{name}.md",
                owner,
                {"DESCRIPTION": description, "AGENT": agent_id, "BODY": prompt},
            )
        )
    return artifacts


def mcp_server_values(
    ctx: InstallContext,
    *,
    include_type: bool,
    include_tools: bool,
) -> dict[str, dict[str, Any]]:
    """Return the canonical MCP launch entries in one tool's shape."""

    values: dict[str, dict[str, Any]] = {}
    for server in ctx.kit.mcp_servers:
        value: dict[str, Any] = {}
        if include_type:
            value["type"] = "stdio"
        value["command"] = str(server["command"])
        value["args"] = list(server["args"])
        if include_tools:
            value["tools"] = list(server["tools"])
        values[str(server["name"])] = value
    return values


def mcp_artifact(
    ctx: InstallContext,
    owner: str,
    path: str,
    pointer_prefix: str,
    *,
    include_type: bool = True,
    include_tools: bool = True,
) -> JsonKeysArtifact:
    """Return one keyed JSON merge that owns the MCP server entries."""

    values = mcp_server_values(ctx, include_type=include_type, include_tools=include_tools)
    return JsonKeysArtifact(
        path=path,
        keys={f"{pointer_prefix}{name}": value for name, value in values.items()},
        format="json",
        owner=owner,
    )


def instruction_artifacts(
    ctx: InstallContext,
    owner: str,
    directory: str,
    *,
    suffix: str = ".instructions.md",
    apply_to: bool = True,
) -> list[FileArtifact]:
    """Return the selected instruction bodies as one file per instruction."""

    bodies = dict(selected_instruction_bodies(ctx))
    artifacts: list[FileArtifact] = []
    for instruction in ctx.kit.instructions:
        instruction_id = str(instruction["id"])
        body = bodies.get(instruction_id)
        if body is None:
            raise KeyError(f"missing body for instruction {instruction_id!r}")
        content = f"{body.rstrip()}\n"
        if apply_to:
            applies_to = instruction.get("applies_to")
            if not isinstance(applies_to, str) or not applies_to:
                raise ValueError(f"instruction {instruction_id!r} has no applyTo glob")
            content = render_frontmatter({"applyTo": applies_to}, content)
        artifacts.append(
            FileArtifact(
                path=f"{directory}/{instruction_id}{suffix}",
                content=content.encode("utf-8"),
                owner=owner,
            )
        )
    return artifacts

