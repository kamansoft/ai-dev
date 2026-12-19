"""Golden and behaviour tests for the GitHub Copilot installer strategy."""

import json
import tempfile
import unittest
from pathlib import Path

from aidev_installer.strategies.copilot import CopilotStrategy
from strategy_harness import compare_to_golden, make_context, render_artifacts

GOLDEN_DIR = (
    Path(__file__).resolve().parent
    / "golden"
    / "copilot"
    / "node-nestjs-typescript"
)


def read_frontmatter(text: str) -> dict[str, str]:
    """Return the scalar values from a Markdown frontmatter block."""

    if not text.startswith("---\n"):
        return {}
    end = text.find("\n---\n", 3)
    if end < 0:
        return {}
    values: dict[str, str] = {}
    for line in text[4:end].splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        values[key.strip()] = value.strip().strip('"')
    return values


class CopilotStrategyTest(unittest.TestCase):
    """Verify the Copilot strategy's rendered tree and public behaviour."""

    def setUp(self) -> None:
        """Create the strategy under test."""

        self.strategy = CopilotStrategy()

    def test_renders_the_golden_tree(self) -> None:
        """Match the complete node and NestJS TypeScript output."""

        context = make_context(profile="node", language="nestjs-typescript")
        files = render_artifacts(self.strategy.plan(context))

        self.assertEqual(compare_to_golden(files, GOLDEN_DIR), [])

    def test_plan_does_not_write_to_the_project(self) -> None:
        """Keep planning pure by leaving the target project untouched."""

        context = make_context(project_name="copilot-plan-purity")
        before = sorted(
            path.relative_to(context.project_root).as_posix()
            for path in context.project_root.rglob("*")
        )

        self.strategy.plan(context)

        after = sorted(
            path.relative_to(context.project_root).as_posix()
            for path in context.project_root.rglob("*")
        )
        self.assertEqual(after, before)

    def test_emits_three_agents_with_copilot_frontmatter(self) -> None:
        """Emit planner, implementer, and verifier agent files."""

        context = make_context()
        files = render_artifacts(self.strategy.plan(context))

        for agent_id in ("aidev-planner", "aidev-implementer", "aidev-verifier"):
            with self.subTest(agent=agent_id):
                path = f".github/agents/{agent_id}.agent.md"
                self.assertIn(path, files)
                frontmatter = read_frontmatter(files[path].decode("utf-8"))
                self.assertEqual(frontmatter.get("name"), agent_id)
                self.assertTrue(frontmatter.get("description"))
                self.assertTrue(frontmatter.get("argument-hint"))
                self.assertIn('"read"', files[path].decode("utf-8"))
                self.assertIn('"search"', files[path].decode("utf-8"))
                self.assertIn('"edit"', files[path].decode("utf-8"))
                self.assertIn('"execute"', files[path].decode("utf-8"))
                self.assertIn('"web"', files[path].decode("utf-8"))
                self.assertIn('"todo"', files[path].decode("utf-8"))

        planner = files[".github/agents/aidev-planner.agent.md"].decode("utf-8")
        self.assertIn("python3 ./ai-dev/hooks/aidev-planner-guard.py", planner)

    def test_emits_copilot_skills_with_valid_frontmatter_names(self) -> None:
        """Copy every selected skill under `.github/skills` with a valid name."""

        context = make_context()
        files = render_artifacts(self.strategy.plan(context))
        skill_files = sorted(
            path
            for path in files
            if path.startswith(".github/skills/") and path.endswith("/SKILL.md")
        )

        self.assertTrue(skill_files)
        for path in skill_files:
            with self.subTest(path=path):
                folder_name = path.split("/")[2]
                frontmatter = read_frontmatter(files[path].decode("utf-8"))
                self.assertEqual(frontmatter.get("name"), folder_name)
                self.assertLessEqual(len(frontmatter.get("name", "")), 64)

    def test_emits_copilot_hooks_with_version_and_dialect(self) -> None:
        """Emit both guard hook events with the Copilot dialect."""

        context = make_context()
        files = render_artifacts(self.strategy.plan(context))
        hooks = json.loads(files[".github/hooks/aidev-guards.json"].decode("utf-8"))

        self.assertEqual(hooks.get("version"), 1)
        command = "python3 ai-dev/hooks/aidev-guards.py --dialect copilot"
        self.assertEqual(hooks["hooks"]["preToolUse"][0]["bash"], command)
        self.assertEqual(hooks["hooks"]["userPromptSubmitted"][0]["bash"], command)

    def test_mcp_payload_contains_exactly_three_aidev_servers(self) -> None:
        """Emit the canonical MCP payload with the model arguments and tools."""

        context = make_context()
        files = render_artifacts(self.strategy.plan(context))
        expected = {
            "mcpServers": {
                server["name"]: {
                    "type": "stdio",
                    "command": server["command"],
                    "args": server["args"],
                    "tools": server["tools"],
                }
                for server in context.kit.mcp_servers
            }
        }
        expected_bytes = (
            json.dumps(expected, indent=2, ensure_ascii=False, sort_keys=True) + "\n"
        ).encode("utf-8")

        self.assertEqual(files[".mcp.json"], expected_bytes)
        payload = json.loads(files[".mcp.json"].decode("utf-8"))
        self.assertEqual(
            set(payload["mcpServers"]),
            {"aidev-qdrant", "aidev-better-qdrant", "aidev-aperio"},
        )

    def test_legacy_option_emits_vscode_servers_shape(self) -> None:
        """Emit the optional legacy VS Code MCP file when explicitly enabled."""

        context = make_context(options={"copilot.legacy_vscode_mcp": "yes"})
        files = render_artifacts(self.strategy.plan(context))

        self.assertIn(".vscode/mcp.json", files)
        payload = json.loads(files[".vscode/mcp.json"].decode("utf-8"))
        self.assertEqual(
            set(payload["servers"]),
            {"aidev-qdrant", "aidev-better-qdrant", "aidev-aperio"},
        )

    def test_options_limitations_notes_and_detection(self) -> None:
        """Expose the optional question, known limitations, and trust note."""

        options = self.strategy.options()
        self.assertEqual(len(options), 1)
        self.assertEqual(options[0].id, "copilot.legacy_vscode_mcp")
        self.assertEqual(options[0].default, "no")

        context = make_context()
        limitations = " ".join(self.strategy.limitations(context))
        self.assertIn("VS Code Local harness", limitations)
        self.assertIn("February 2027", limitations)
        self.assertIn(".agents/skills", limitations)
        self.assertIn(".github/skills", limitations)
        notes = " ".join(self.strategy.post_install_notes(context))
        self.assertIn("trust", notes.lower())

        with tempfile.TemporaryDirectory() as temporary:
            project_root = Path(temporary)
            (project_root / ".github").mkdir()
            detection = self.strategy.detect(project_root)
            self.assertTrue(detection.present)
            self.assertTrue(detection.evidence)

    def test_emits_no_commands(self) -> None:
        """Keep the Copilot command component unsupported and empty."""

        context = make_context()
        paths = {artifact.path for artifact in self.strategy.plan(context)}

        self.assertNotIn("commands", self.strategy.supported_components)
        self.assertFalse(any(path.startswith(".github/commands/") for path in paths))
        self.assertFalse(any(path.startswith(".github/prompts/") for path in paths))

    def test_selected_components_control_output(self) -> None:
        """Emit only artifacts belonging to selected components."""

        context = make_context(components=frozenset({"skills"}))
        files = render_artifacts(self.strategy.plan(context))

        self.assertTrue(any(path.startswith(".github/skills/") for path in files))
        self.assertFalse(any(path.startswith(".github/agents/") for path in files))
        self.assertNotIn(".mcp.json", files)
        self.assertNotIn(".github/hooks/aidev-guards.json", files)


if __name__ == "__main__":
    unittest.main()
