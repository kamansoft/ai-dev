"""Golden and behaviour tests for the Claude Code installation strategy."""

import json
import unittest
from typing import Any

from aidev_installer.strategies.claude import ClaudeStrategy
from strategy_harness import GOLDEN_ROOT, compare_to_golden, make_context, render_artifacts

GOLDEN_DIR = GOLDEN_ROOT / "claude" / "node-nestjs-typescript"
CLAUDE_TOOLS = {"Read", "Grep", "Glob", "Edit", "Write", "Bash", "WebFetch", "WebSearch", "TodoWrite"}


def parse_frontmatter(text: str) -> dict[str, Any]:
    """Parse the deterministic frontmatter subset used by installer strategies."""

    if not text.startswith("---\n"):
        return {}
    parts = text.split("---\n", 2)
    if len(parts) != 3:
        return {}
    values: dict[str, Any] = {}
    current_key: str | None = None
    for line in parts[1].splitlines():
        if line.startswith("  - "):
            if current_key is None:
                raise AssertionError("frontmatter list item has no key")
            values[current_key].append(json.loads(line[4:]))
            continue
        key, separator, raw = line.partition(":")
        if not separator:
            raise AssertionError(f"invalid frontmatter line: {line!r}")
        current_key = key
        if raw.strip() == "":
            values[key] = []
        else:
            values[key] = json.loads(raw)
    return values


class ClaudeStrategyTest(unittest.TestCase):
    """Verify the Claude Code strategy output and its native schemas."""

    def setUp(self) -> None:
        """Render one Node and NestJS TypeScript installation."""

        self.context = make_context()
        self.strategy = ClaudeStrategy()
        self.artifacts = self.strategy.plan(self.context)
        self.files = render_artifacts(self.artifacts)

    def test_rendered_tree_matches_the_golden_tree(self) -> None:
        """Render the complete Claude Code installation exactly as planned."""

        self.assertEqual(compare_to_golden(self.files, GOLDEN_DIR), [])

    def test_agent_frontmatter_uses_only_claude_tool_names(self) -> None:
        """Follow the exact Claude tool table from the master plan."""

        restricted_tools = ["Read", "Grep", "Glob", "Edit", "Write", "Bash", "WebFetch"]
        for agent_id in ("aidev-planner", "aidev-verifier"):
            with self.subTest(agent=agent_id):
                text = self.files[f".claude/agents/{agent_id}.md"].decode("utf-8")
                frontmatter = parse_frontmatter(text)
                self.assertEqual(frontmatter["tools"], restricted_tools)
                self.assertTrue(set(frontmatter["tools"]).issubset(CLAUDE_TOOLS))
                self.assertEqual(frontmatter["model"], "inherit")
        implementer = parse_frontmatter(
            self.files[".claude/agents/aidev-implementer.md"].decode("utf-8")
        )
        self.assertNotIn("tools", implementer)
        self.assertEqual(implementer["model"], "inherit")

    def test_rules_import_agents_and_use_the_claude_owner(self) -> None:
        """Import the shared AGENTS.md rules from CLAUDE.md."""

        self.assertIn("AGENTS.md", self.files)
        self.assertIn("CLAUDE.md", self.files)
        self.assertIn(b"@AGENTS.md", self.files["CLAUDE.md"])
        owners = {
            artifact.owner
            for artifact in self.artifacts
            if getattr(artifact, "path", "") in {"AGENTS.md", "CLAUDE.md"}
        }
        self.assertEqual(owners, {"claude"})

    def test_settings_define_hooks_and_secret_denials(self) -> None:
        """Configure Claude hooks and deny reads of environment secrets."""

        settings = json.loads(self.files[".claude/settings.json"].decode("utf-8"))
        pre_tool_use = settings["hooks"]["PreToolUse"][0]
        command = pre_tool_use["hooks"][0]["command"]
        self.assertEqual(
            command,
            'python3 "$CLAUDE_PROJECT_DIR"/ai-dev/hooks/aidev-guards.py --dialect claude',
        )
        self.assertTrue(settings["hooks"]["UserPromptSubmit"])
        self.assertEqual(
            settings["permissions"]["deny"],
            ["Read(./.env)", "Read(./.env.*)"],
        )

    def test_mcp_payload_matches_the_canonical_model_with_tools(self) -> None:
        """Share the Copilot .mcp.json payload, including its tools field."""

        mcp = json.loads(self.files[".mcp.json"].decode("utf-8"))
        expected = {
            server["name"]: {
                "type": "stdio",
                "command": server["command"],
                "args": server["args"],
                "tools": server["tools"],
            }
            for server in self.context.kit.mcp_servers
        }
        self.assertEqual(mcp["mcpServers"], expected)
        for server in mcp["mcpServers"].values():
            self.assertIn("tools", server)

    def test_commands_describe_and_delegate_to_the_subagents(self) -> None:
        """Create the three Claude slash commands with argument hints."""

        for command in ("plan", "implement", "verify"):
            with self.subTest(command=command):
                text = self.files[f".claude/commands/aidev-{command}.md"].decode("utf-8")
                frontmatter = parse_frontmatter(text)
                self.assertEqual(set(frontmatter), {"description", "argument-hint"})
                self.assertTrue(frontmatter["description"])
                self.assertTrue(frontmatter["argument-hint"])
                self.assertIn(
                    {
                        "plan": "aidev-planner",
                        "implement": "aidev-implementer",
                        "verify": "aidev-verifier",
                    }[command],
                    text,
                )


if __name__ == "__main__":
    unittest.main()
