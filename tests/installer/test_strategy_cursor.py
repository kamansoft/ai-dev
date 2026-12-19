"""Golden and behaviour tests for the Cursor installation strategy."""

import json
import unittest
from typing import Any

from aidev_installer.strategies.cursor import CursorStrategy
from strategy_harness import GOLDEN_ROOT, compare_to_golden, make_context, render_artifacts

GOLDEN_DIR = GOLDEN_ROOT / "cursor" / "node-nestjs-typescript"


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


class CursorStrategyTest(unittest.TestCase):
    """Verify the Cursor strategy output and its documented limitations."""

    def setUp(self) -> None:
        """Render one Node and NestJS TypeScript installation."""

        self.context = make_context()
        self.strategy = CursorStrategy()
        self.artifacts = self.strategy.plan(self.context)
        self.files = render_artifacts(self.artifacts)

    def test_rendered_tree_matches_the_golden_tree(self) -> None:
        """Render the complete Cursor installation exactly as planned."""

        self.assertEqual(compare_to_golden(self.files, GOLDEN_DIR), [])

    def test_agent_frontmatter_uses_the_cursor_fields(self) -> None:
        """Give every agent a name, description and inherited model."""

        for agent_id in ("aidev-planner", "aidev-implementer", "aidev-verifier"):
            with self.subTest(agent=agent_id):
                text = self.files[f".cursor/agents/{agent_id}.md"].decode("utf-8")
                frontmatter = parse_frontmatter(text)
                self.assertEqual(set(frontmatter), {"name", "description", "model"})
                self.assertEqual(frontmatter["model"], "inherit")

    def test_rules_are_markdown_cursor_files_only(self) -> None:
        """Use only the .mdc extension that Cursor's Agents Window reads."""

        rule_paths = sorted(path for path in self.files if path.startswith(".cursor/rules/"))
        self.assertEqual(
            rule_paths,
            [".cursor/rules/aidev-nestjs-typescript.mdc"],
        )
        for path in rule_paths:
            with self.subTest(path=path):
                self.assertTrue(path.endswith(".mdc"))
                frontmatter = parse_frontmatter(self.files[path].decode("utf-8"))
                self.assertEqual(set(frontmatter), {"description", "globs", "alwaysApply"})
                self.assertFalse(frontmatter["alwaysApply"])
                self.assertTrue(frontmatter["globs"])

    def test_hook_uses_the_cursor_dialect_and_fails_closed(self) -> None:
        """Run the guard before tool use and refuse a failing hook."""

        hooks = json.loads(self.files[".cursor/hooks.json"].decode("utf-8"))
        self.assertEqual(hooks["version"], 1)
        pre_tool_use = hooks["hooks"]["preToolUse"][0]
        self.assertIn("--dialect cursor", pre_tool_use["command"])
        self.assertTrue(pre_tool_use["failClosed"])

    def test_mcp_uses_cursor_stdio_entries(self) -> None:
        """Register every vector server with Cursor's stdio schema."""

        mcp = json.loads(self.files[".cursor/mcp.json"].decode("utf-8"))
        self.assertTrue(mcp["mcpServers"])
        for server in mcp["mcpServers"].values():
            self.assertEqual(server["type"], "stdio")
            self.assertIn("command", server)
            self.assertIn("args", server)

    def test_limitations_explain_the_guard_only_enforcement(self) -> None:
        """Document why Cursor cannot natively restrict these agents."""

        limitations = self.strategy.limitations(self.context)
        self.assertEqual(len(limitations), 1)
        self.assertIn("cannot restrict planner or verifier tools", limitations[0])
        self.assertIn("guard hook is the only enforcement", limitations[0])
        self.assertIn("readonly is impossible", limitations[0])


if __name__ == "__main__":
    unittest.main()
