"""Golden and behaviour tests for the Antigravity installation strategy."""

import json
import re
import unittest
from pathlib import Path
from typing import Any

from aidev_installer.strategies.antigravity import AntigravityStrategy
from strategy_harness import GOLDEN_ROOT, compare_to_golden, make_context, render_artifacts

GOLDEN_DIR = GOLDEN_ROOT / "antigravity" / "node-nestjs-typescript"
SNAKE_CASE = re.compile(r"^[a-z][a-z0-9]*(?:_[a-z0-9]+)*$")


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


class AntigravityStrategyTest(unittest.TestCase):
    """Verify the Antigravity strategy output and its tool-specific constraints."""

    def setUp(self) -> None:
        """Render one Node and NestJS TypeScript installation."""

        self.context = make_context()
        self.strategy = AntigravityStrategy()
        self.artifacts = self.strategy.plan(self.context)
        self.files = render_artifacts(self.artifacts)

    def test_rendered_tree_matches_the_golden_tree(self) -> None:
        """Render the complete Antigravity installation exactly as planned."""

        self.assertEqual(compare_to_golden(self.files, GOLDEN_DIR), [])

    def test_agent_frontmatter_uses_supported_antigravity_fields(self) -> None:
        """Give every agent the native model, tool, policy and skill fields."""

        expected_tools = [
            "read_file",
            "write_file",
            "edit_file",
            "run_command",
            "search_web",
            "send_message",
        ]
        for agent_id in ("aidev-planner", "aidev-implementer", "aidev-verifier"):
            with self.subTest(agent=agent_id):
                text = self.files[f".agents/agents/{agent_id}.md"].decode("utf-8")
                frontmatter = parse_frontmatter(text)
                self.assertEqual(
                    set(frontmatter),
                    {"name", "description", "model", "tools", "commandExecutionPolicy", "skills"},
                )
                self.assertEqual(frontmatter["model"], "inherit")
                self.assertEqual(frontmatter["tools"], expected_tools)
                self.assertEqual(frontmatter["commandExecutionPolicy"], "off")
                self.assertTrue(frontmatter["skills"])

    def test_rules_use_snake_case_triggers_and_stay_within_the_size_limit(self) -> None:
        """Use valid Antigravity rule triggers and bounded rule files."""

        rule_paths = sorted(
            path for path in self.files if path.startswith(".agents/rules/") and path.endswith(".md")
        )
        self.assertEqual(
            rule_paths,
            [".agents/rules/aidev-nestjs-typescript.md"],
        )
        for path in rule_paths:
            with self.subTest(path=path):
                content = self.files[path]
                self.assertLessEqual(len(content), 24000)
                frontmatter = parse_frontmatter(content.decode("utf-8"))
                self.assertEqual(set(frontmatter), {"trigger", "globs"})
                self.assertRegex(frontmatter["trigger"], SNAKE_CASE)
                self.assertEqual(frontmatter["trigger"], "glob")
                self.assertIsInstance(frontmatter["globs"], list)
                self.assertTrue(frontmatter["globs"])

    def test_hooks_and_mcp_use_the_antigravity_dialects(self) -> None:
        """Configure the Antigravity hook and MCP schemas without a type field."""

        hooks = json.loads(self.files[".agents/hooks.json"].decode("utf-8"))
        command = hooks["aidev-guards"]["PreToolUse"][0]["hooks"][0]["command"]
        self.assertIn("--dialect antigravity", command)
        mcp = json.loads(self.files[".agents/mcp_config.json"].decode("utf-8"))
        self.assertTrue(mcp["mcpServers"])
        for server in mcp["mcpServers"].values():
            self.assertNotIn("type", server)
            self.assertIn("command", server)
            self.assertIn("args", server)

    def test_post_install_note_requests_folder_trust(self) -> None:
        """Tell the developer to trust the folder before Antigravity can use hooks."""

        notes = self.strategy.post_install_notes(self.context)
        self.assertEqual(len(notes), 1)
        self.assertIn("Trust this folder", notes[0])


if __name__ == "__main__":
    unittest.main()
