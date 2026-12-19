"""Golden and behaviour tests for the Kilo Code installation strategy."""

import re
import tempfile
import unittest
from pathlib import Path

from aidev_installer.plan import JsonKeysArtifact
from aidev_installer.strategies.kilo import KiloStrategy

from strategy_harness import (
    GOLDEN_ROOT,
    compare_to_golden,
    make_context,
    render_artifacts,
)

GOLDEN_DIR = GOLDEN_ROOT / "kilo" / "node-nestjs-typescript"


class KiloStrategyTest(unittest.TestCase):
    """Verify the Kilo-specific artifacts and permissions."""

    def setUp(self) -> None:
        """Create a deterministic NestJS and Node installation context."""
        self.context = make_context(project_name="kilo-strategy")
        self.strategy = KiloStrategy()
        self.artifacts = self.strategy.plan(self.context)
        self.files = render_artifacts(self.artifacts)

    def test_rendered_tree_matches_the_kilo_golden_tree(self) -> None:
        """Match the complete rendered Kilo tree byte for byte."""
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

    def test_detect_reports_kilo_folder_evidence(self) -> None:
        """Detect an existing project-level Kilo directory."""
        with tempfile.TemporaryDirectory() as temporary:
            project_root = Path(temporary)
            (project_root / ".kilo").mkdir()

            detection = self.strategy.detect(project_root)

        self.assertTrue(detection.present)
        self.assertTrue(any(".kilo" in evidence for evidence in detection.evidence))

    def test_limitations_name_the_unverified_kilo_directory_names(self) -> None:
        """Expose the Phase 0 singular versus plural caveat."""
        limitations = " ".join(self.strategy.limitations(self.context)).lower()
        self.assertIn("singular", limitations)
        self.assertIn("plural", limitations)

    def test_post_install_notes_request_project_trust(self) -> None:
        """Tell the developer to trust project configuration and plugins."""
        notes = " ".join(self.strategy.post_install_notes(self.context)).lower()
        self.assertIn("trust", notes)
        self.assertIn("kilo", notes)

    def test_no_extra_wizard_options_are_required(self) -> None:
        """Keep the strategy free of plan-unsupported options."""
        self.assertEqual(self.strategy.options(), [])

    def test_agent_frontmatter_has_only_the_required_kilo_fields(self) -> None:
        """Render descriptions, primary mode, colors, and permissions."""
        for agent_id in ("aidev-planner", "aidev-implementer", "aidev-verifier"):
            with self.subTest(agent=agent_id):
                text = self.files[f".kilo/agents/{agent_id}.md"].decode("utf-8")
                keys = _frontmatter_keys(text)
                self.assertEqual(keys, ["description", "mode", "color", "permission"])
                self.assertIn("mode: primary", text)
                self.assertNotIn("model:", text)

    def test_every_kilo_permission_map_starts_with_its_catch_all(self) -> None:
        """Put broad deny rules before narrower allow rules."""
        expected_maps = {
            "aidev-planner": ("edit", "bash"),
            "aidev-implementer": (),
            "aidev-verifier": ("edit",),
        }
        for agent_id, map_names in expected_maps.items():
            text = self.files[f".kilo/agents/{agent_id}.md"].decode("utf-8")
            for map_name in map_names:
                with self.subTest(agent=agent_id, permission=map_name):
                    entries = _kilo_permission_map(text, map_name)
                    self.assertGreaterEqual(len(entries), 2)
                    self.assertEqual(entries[0], ("*", "deny"))

    def test_planner_permissions_restrict_edits_commands_and_delegation(self) -> None:
        """Apply the planner's native Kilo restrictions."""
        text = self.files[".kilo/agents/aidev-planner.md"].decode("utf-8")
        edit = _kilo_permission_map(text, "edit")
        bash = _kilo_permission_map(text, "bash")
        self.assertEqual(edit[1], ("projects-dev-notes/**", "allow"))
        self.assertIn(("openspec/changes/**", "allow"), edit)
        self.assertGreater(len(bash), 1)
        self.assertIn("task: deny", text)

    def test_implementer_and_verifier_permissions_match_the_plan(self) -> None:
        """Apply the implementer and verifier role boundaries."""
        implementer = self.files[".kilo/agents/aidev-implementer.md"].decode("utf-8")
        verifier = self.files[".kilo/agents/aidev-verifier.md"].decode("utf-8")
        self.assertIn("edit: allow", implementer)
        self.assertIn("bash: ask", implementer)
        self.assertIn("task: deny", implementer)
        verifier_edit = _kilo_permission_map(verifier, "edit")
        self.assertIn(("**/logs/**", "allow"), verifier_edit)
        self.assertIn(("**/scripts/**", "allow"), verifier_edit)

    def test_kilo_config_owns_only_instruction_and_server_pointers(self) -> None:
        """Keep Kilo configuration merges scoped to ai-dev-owned pointers."""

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
                "/mcp/aidev-qdrant",
                "/mcp/aidev-better-qdrant",
                "/mcp/aidev-aperio",
            },
        )

    def test_kilo_config_contains_instruction_and_mcp_keyed_merges(self) -> None:
        """Render the project Kilo configuration without replacing user keys."""
        import json

        data = json.loads(self.files["kilo.jsonc"].decode("utf-8"))
        self.assertEqual(
            data["instructions"],
            ["ai-dev/instructions/aidev-nestjs-typescript.md"],
        )
        self.assertEqual(
            set(data["mcp"]),
            {"aidev-qdrant", "aidev-better-qdrant", "aidev-aperio"},
        )
        for server in data["mcp"].values():
            self.assertEqual(server["type"], "local")
            self.assertEqual(server["enabled"], True)
            self.assertIsInstance(server["command"], list)

    def test_kilo_plugin_runs_the_shared_guard_in_plugin_json_dialect(self) -> None:
        """Bridge the native Kilo hook to the shared guard."""
        plugin = self.files[".kilo/plugin/aidev-guards.ts"].decode("utf-8")
        self.assertIn("ai-dev/hooks/aidev-guards.py", plugin)
        self.assertIn("--dialect", plugin)
        self.assertIn("plugin-json", plugin)
        self.assertIn("throw new Error", plugin)

    def test_kilo_commands_select_the_matching_agents(self) -> None:
        """Render plan, implement, and verify commands."""
        expected = {
            "aidev-plan": "aidev-planner",
            "aidev-implement": "aidev-implementer",
            "aidev-verify": "aidev-verifier",
        }
        for command, agent_id in expected.items():
            with self.subTest(command=command):
                text = self.files[f".kilo/commands/{command}.md"].decode("utf-8")
                self.assertIn(f"agent: {agent_id}", text)


def _frontmatter_keys(text: str) -> list[str]:
    """Return the top-level keys of a Markdown frontmatter block."""
    end = text.find("\n---\n", 4)
    block = text[4:end]
    return re.findall(r"^([A-Za-z_][A-Za-z0-9_-]*):", block, re.MULTILINE)


def _kilo_permission_map(text: str, name: str) -> list[tuple[str, str]]:
    """Return one ordered Kilo permission map."""
    lines = text.splitlines()
    start = lines.index(f"  {name}:")
    entries: list[tuple[str, str]] = []
    for line in lines[start + 1 :]:
        if line.startswith("  ") and not line.startswith("    "):
            break
        match = re.fullmatch(r'    "([^"]+)": ([A-Za-z]+)', line)
        if match:
            entries.append((match.group(1), match.group(2)))
    return entries


if __name__ == "__main__":
    unittest.main()
