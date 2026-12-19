"""Golden and behaviour tests for the OpenCode installation strategy."""

import json
import re
import tempfile
import unittest
from pathlib import Path

from aidev_installer.plan import JsonKeysArtifact
from aidev_installer.strategies.kilo import KiloStrategy
from aidev_installer.strategies.opencode import OpenCodeStrategy

from strategy_harness import (
    GOLDEN_ROOT,
    compare_to_golden,
    make_context,
    render_artifacts,
)

GOLDEN_DIR = GOLDEN_ROOT / "opencode" / "node-nestjs-typescript"


class OpenCodeStrategyTest(unittest.TestCase):
    """Verify the OpenCode V2 artifacts and permissions."""

    def setUp(self) -> None:
        """Create a deterministic NestJS and Node installation context."""
        self.context = make_context(project_name="opencode-strategy")
        self.strategy = OpenCodeStrategy()
        self.artifacts = self.strategy.plan(self.context)
        self.files = render_artifacts(self.artifacts)

    def test_rendered_tree_matches_the_opencode_golden_tree(self) -> None:
        """Match the complete rendered OpenCode tree byte for byte."""
        self.assertEqual(compare_to_golden(self.files, GOLDEN_DIR), [])

    def test_plan_does_not_write_to_the_project(self) -> None:
        """Keep strategy planning pure."""
        before = {
            path.relative_to(self.context.project_root).as_posix(): path.read_bytes()
            for path in self.context.project_root.rglob("*")
            if path.is_file()
        }

        self.strategy.plan(self.context)

        after = {
            path.relative_to(self.context.project_root).as_posix(): path.read_bytes()
            for path in self.context.project_root.rglob("*")
            if path.is_file()
        }
        self.assertEqual(after, before)

    def test_detect_reports_opencode_folder_evidence(self) -> None:
        """Detect an existing project-level OpenCode directory."""
        with tempfile.TemporaryDirectory() as temporary:
            project_root = Path(temporary)
            (project_root / ".opencode").mkdir()

            detection = self.strategy.detect(project_root)

        self.assertTrue(detection.present)
        self.assertTrue(any(".opencode" in evidence for evidence in detection.evidence))

    def test_limitations_name_the_opencode_v1_to_v2_divergence(self) -> None:
        """Expose the OpenCode schema and plugin-version caveat."""
        limitations = " ".join(self.strategy.limitations(self.context)).lower()
        self.assertIn("v1", limitations)
        self.assertIn("v2", limitations)

    def test_post_install_notes_request_project_trust(self) -> None:
        """Tell the developer to trust project configuration and plugins."""
        notes = " ".join(self.strategy.post_install_notes(self.context)).lower()
        self.assertIn("trust", notes)
        self.assertIn("opencode", notes)

    def test_no_extra_wizard_options_are_required(self) -> None:
        """Keep the strategy free of plan-unsupported options."""
        self.assertEqual(self.strategy.options(), [])

    def test_agent_frontmatter_uses_only_native_v2_fields(self) -> None:
        """Reject every V1-only agent field."""
        forbidden = {
            "tools",
            "model",
            "temperature",
            "top_p",
            "permission",
            "prompt",
            "disable",
            "maxSteps",
        }
        for agent_id in ("aidev-planner", "aidev-implementer", "aidev-verifier"):
            with self.subTest(agent=agent_id):
                text = self.files[f".opencode/agents/{agent_id}.md"].decode("utf-8")
                keys = set(_frontmatter_keys(text))
                self.assertEqual(keys, {"description", "mode", "color", "permissions"})
                self.assertTrue(keys.isdisjoint(forbidden))
                self.assertIn("mode: primary", text)

    def test_opencode_permissions_are_ordered_rule_lists(self) -> None:
        """Render V2 action, resource, and effect rules."""
        for agent_id in ("aidev-planner", "aidev-implementer", "aidev-verifier"):
            with self.subTest(agent=agent_id):
                text = self.files[f".opencode/agents/{agent_id}.md"].decode("utf-8")
                rules = _opencode_permission_rules(text)
                self.assertTrue(rules)
                for action, resource, effect in rules:
                    self.assertTrue(action)
                    self.assertTrue(resource)
                    self.assertIn(effect, {"allow", "ask", "deny"})

    def test_opencode_catch_all_rules_precede_exceptions(self) -> None:
        """Apply the last-match-wins ordering to broad restrictions."""
        planner = _opencode_permission_rules(
            self.files[".opencode/agents/aidev-planner.md"].decode("utf-8")
        )
        verifier = _opencode_permission_rules(
            self.files[".opencode/agents/aidev-verifier.md"].decode("utf-8")
        )
        planner_edit_deny = planner.index(("edit", "*", "deny"))
        planner_edit_allow = planner.index(("edit", "projects-dev-notes/**", "allow"))
        self.assertLess(planner_edit_deny, planner_edit_allow)
        planner_shell_deny = planner.index(("shell", "*", "deny"))
        self.assertGreater(planner_shell_deny, planner_edit_deny)
        verifier_edit_deny = verifier.index(("edit", "*", "deny"))
        verifier_logs_allow = verifier.index(("edit", "**/logs/**", "allow"))
        self.assertLess(verifier_edit_deny, verifier_logs_allow)
        self.assertIn(("subagent", "*", "deny"), planner)
        self.assertIn(("external_directory", "*", "ask"), planner)

    def test_opencode_config_owns_only_instruction_and_server_pointers(self) -> None:
        """Keep OpenCode configuration merges scoped to ai-dev-owned pointers."""

        artifacts = [
            artifact
            for artifact in self.artifacts
            if isinstance(artifact, JsonKeysArtifact)
        ]
        self.assertEqual(len(artifacts), 1)
        self.assertEqual(
            set(artifacts[0].keys),
            {
                "/instructions",
                "/mcp/servers/aidev-qdrant",
                "/mcp/servers/aidev-better-qdrant",
                "/mcp/servers/aidev-aperio",
            },
        )

    def test_opencode_config_contains_instruction_and_mcp_keyed_merges(self) -> None:
        """Render the project OpenCode V2 configuration."""
        data = json.loads(self.files["opencode.json"].decode("utf-8"))
        self.assertEqual(
            data["instructions"],
            ["ai-dev/instructions/aidev-nestjs-typescript.md"],
        )
        self.assertEqual(
            set(data["mcp"]["servers"]),
            {"aidev-qdrant", "aidev-better-qdrant", "aidev-aperio"},
        )
        for server in data["mcp"]["servers"].values():
            self.assertEqual(server["type"], "local")
            self.assertIsInstance(server["command"], list)

    def test_opencode_plugin_runs_the_shared_guard_in_plugin_json_dialect(self) -> None:
        """Bridge the native permission hook to the shared guard."""
        plugin = self.files[".opencode/plugins/aidev-guards/index.ts"].decode("utf-8")
        self.assertIn("ai-dev/hooks/aidev-guards.py", plugin)
        self.assertIn("--dialect", plugin)
        self.assertIn("plugin-json", plugin)
        self.assertIn('effect = "deny"', plugin)
        package = json.loads(
            self.files[".opencode/plugins/aidev-guards/package.json"].decode("utf-8")
        )
        self.assertEqual(package["name"], "aidev-guards")

    def test_opencode_commands_select_the_matching_agents(self) -> None:
        """Render plan, implement, and verify commands in the current session."""
        expected = {
            "aidev-plan": "aidev-planner",
            "aidev-implement": "aidev-implementer",
            "aidev-verify": "aidev-verifier",
        }
        for command, agent_id in expected.items():
            with self.subTest(command=command):
                text = self.files[f".opencode/commands/{command}.md"].decode("utf-8")
                self.assertIn(f"agent: {agent_id}", text)
                self.assertIn("subagent: false", text)

    def test_kilo_and_opencode_shared_skill_trees_are_byte_identical(self) -> None:
        """Keep the shared skill tree identical for planner deduplication."""
        kilo_files = render_artifacts(KiloStrategy().plan(self.context))
        opencode_files = render_artifacts(OpenCodeStrategy().plan(self.context))
        kilo_skills = {
            path: content
            for path, content in kilo_files.items()
            if path.startswith(".agents/skills/")
        }
        opencode_skills = {
            path: content
            for path, content in opencode_files.items()
            if path.startswith(".agents/skills/")
        }
        self.assertTrue(kilo_skills)
        self.assertEqual(kilo_skills, opencode_skills)


def _frontmatter_keys(text: str) -> list[str]:
    """Return the top-level keys of a Markdown frontmatter block."""
    end = text.find("\n---\n", 4)
    block = text[4:end]
    return re.findall(r"^([A-Za-z_][A-Za-z0-9_-]*):", block, re.MULTILINE)


def _opencode_permission_rules(text: str) -> list[tuple[str, str, str]]:
    """Return the ordered V2 permission rules from agent frontmatter."""
    end = text.find("\n---\n", 4)
    block = text[4:end]
    pattern = re.compile(
        r"^  - action: ([^\n]+)\n    resource: ([^\n]+)\n    effect: ([^\n]+)$",
        re.MULTILINE,
    )
    return [
        (action.strip('"'), resource.strip('"'), effect.strip('"'))
        for action, resource, effect in pattern.findall(block)
    ]


if __name__ == "__main__":
    unittest.main()
