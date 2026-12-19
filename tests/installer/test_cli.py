"""Behaviour tests for the ai-dev command-line interface."""

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "dev-tools" / "installer"))

from aidev_installer import cli
from aidev_installer.wizard import WizardError


@contextlib.contextmanager
def working_directory(path: Path):
    """Run the block with the given working directory."""

    previous = Path.cwd()
    os.chdir(path)
    try:
        yield path
    finally:
        os.chdir(previous)


class CliTest(unittest.TestCase):
    """Exercise the command-line interface end to end."""

    def setUp(self) -> None:
        self._temporary = tempfile.TemporaryDirectory()
        self.root = Path(self._temporary.name)
        subprocess.run(
            ["git", "init", "-q", "-b", "main"],
            cwd=self.root,
            check=True,
            capture_output=True,
            text=True,
        )

    def tearDown(self) -> None:
        self._temporary.cleanup()

    def run_cli(self, *arguments: str) -> tuple[int, str, str]:
        """Run the CLI in the temporary project and capture its output."""

        stdout = io.StringIO()
        stderr = io.StringIO()
        with working_directory(self.root):
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                exit_code = cli.main(list(arguments))
        return exit_code, stdout.getvalue(), stderr.getvalue()

    def install_copilot(self) -> None:
        """Install the Copilot strategy in the temporary project."""

        exit_code, _, stderr = self.run_cli(
            "init",
            "--yes",
            "--tools",
            "copilot",
            "--profile",
            "plain",
            "--language",
            "none",
        )
        self.assertEqual(exit_code, 0, stderr)

    def test_init_installs_and_writes_the_lock(self) -> None:
        """A non-interactive init writes the artifacts and the lock."""

        self.install_copilot()

        self.assertTrue((self.root / "AGENTS.md").is_file())
        self.assertTrue((self.root / ".mcp.json").is_file())
        lock = json.loads((self.root / "ai-dev" / "install.lock.json").read_text())
        self.assertEqual(lock["tools"], ["copilot"])
        self.assertEqual(lock["profile"], "plain")

    def test_init_json_output_is_machine_readable(self) -> None:
        """The JSON flag emits the wizard result as one JSON object."""

        exit_code, stdout, stderr = self.run_cli(
            "init",
            "--yes",
            "--json",
            "--tools",
            "copilot",
            "--profile",
            "plain",
            "--language",
            "none",
        )

        self.assertEqual(exit_code, 0, stderr)
        payload = json.loads(stdout)
        self.assertEqual(payload["command"], "init")
        self.assertTrue(payload["applied"])

    def test_dry_run_init_writes_nothing(self) -> None:
        """A dry run reports the plan without touching the project."""

        exit_code, stdout, stderr = self.run_cli(
            "init",
            "--yes",
            "--dry-run",
            "--tools",
            "copilot",
            "--profile",
            "plain",
            "--language",
            "none",
        )

        self.assertEqual(exit_code, 0, stderr)
        self.assertIn("Plan:", stdout)
        self.assertFalse((self.root / "AGENTS.md").exists())
        self.assertFalse((self.root / "ai-dev").exists())

    def test_plan_command_writes_nothing(self) -> None:
        """The plan command never writes project files."""

        exit_code, stdout, stderr = self.run_cli(
            "plan",
            "--yes",
            "--tools",
            "copilot",
            "--profile",
            "plain",
            "--language",
            "none",
        )

        self.assertEqual(exit_code, 0, stderr)
        self.assertIn("Plan:", stdout)
        self.assertFalse((self.root / "AGENTS.md").exists())

    def test_update_requires_an_existing_lock(self) -> None:
        """An update without an installation lock fails with a message."""

        exit_code, _, stderr = self.run_cli(
            "update",
            "--yes",
            "--tools",
            "copilot",
            "--profile",
            "plain",
            "--language",
            "none",
        )

        self.assertEqual(exit_code, 1)
        self.assertIn("install.lock.json", stderr)

    def test_verify_reports_no_drift_after_install(self) -> None:
        """A clean installation verifies without drift."""

        self.install_copilot()

        exit_code, stdout, stderr = self.run_cli("verify")

        self.assertEqual(exit_code, 0, stderr)
        self.assertIn("No drift.", stdout)

    def test_verify_reports_drift_after_a_file_is_changed(self) -> None:
        """A modified owned file is reported as drift."""

        self.install_copilot()
        (self.root / "AGENTS.md").write_text("changed\n", encoding="utf-8")

        exit_code, stdout, stderr = self.run_cli("verify")

        self.assertEqual(exit_code, 1)
        self.assertIn("Drift detected.", stdout)

    def test_verify_json_payload_lists_changes(self) -> None:
        """The JSON verify output carries the drift details."""

        self.install_copilot()
        (self.root / "AGENTS.md").write_text("changed\n", encoding="utf-8")

        exit_code, stdout, stderr = self.run_cli("verify", "--json")

        self.assertEqual(exit_code, 1)
        payload = json.loads(stdout)
        self.assertEqual(payload["command"], "verify")
        self.assertTrue(payload["drift"])
        self.assertTrue(payload["changes"])

    def test_verify_without_lock_fails(self) -> None:
        """Verifying a project without an installation lock fails."""

        exit_code, _, stderr = self.run_cli("verify")

        self.assertEqual(exit_code, 1)
        self.assertIn("install.lock.json", stderr)

    def test_verify_json_error_is_machine_readable(self) -> None:
        """The JSON error output carries the failure message."""

        exit_code, stdout, _ = self.run_cli("verify", "--json")

        self.assertEqual(exit_code, 1)
        payload = json.loads(stdout)
        self.assertEqual(payload["command"], "verify")
        self.assertIn("install.lock.json", payload["error"])

    def test_uninstall_without_lock_reports_nothing_to_do(self) -> None:
        """Uninstalling a project without artifacts succeeds."""

        exit_code, stdout, stderr = self.run_cli("uninstall")

        self.assertEqual(exit_code, 0, stderr)
        self.assertIn("Nothing to uninstall.", stdout)

    def test_uninstall_json_without_lock_reports_an_empty_result(self) -> None:
        """The JSON uninstall output carries an empty change list."""

        exit_code, stdout, stderr = self.run_cli("uninstall", "--json")

        self.assertEqual(exit_code, 0, stderr)
        payload = json.loads(stdout)
        self.assertEqual(payload["command"], "uninstall")
        self.assertEqual(payload["changes"], [])

    def test_uninstall_removes_installed_artifacts(self) -> None:
        """A full uninstall removes the artifacts and the runtime."""

        self.install_copilot()

        exit_code, stdout, stderr = self.run_cli("uninstall")

        self.assertEqual(exit_code, 0, stderr)
        self.assertIn("Uninstall complete.", stdout)
        self.assertFalse((self.root / "AGENTS.md").exists())
        self.assertFalse((self.root / ".mcp.json").exists())
        self.assertFalse((self.root / "ai-dev").exists())

    def test_uninstall_json_reports_the_removed_paths(self) -> None:
        """The JSON uninstall output lists the removed artifacts."""

        self.install_copilot()

        exit_code, stdout, stderr = self.run_cli("uninstall", "--json")

        self.assertEqual(exit_code, 0, stderr)
        payload = json.loads(stdout)
        self.assertEqual(payload["command"], "uninstall")
        self.assertTrue(payload["changes"])

    def test_uninstall_rejects_a_tool_that_is_not_installed(self) -> None:
        """Uninstalling an unknown tool fails with a message."""

        self.install_copilot()

        exit_code, _, stderr = self.run_cli("uninstall", "--tool", "kilo")

        self.assertEqual(exit_code, 1)
        self.assertIn("not installed", stderr)

    def test_uninstall_last_tool_removes_the_shared_runtime(self) -> None:
        """Removing the final tool removes the runtime it exclusively owned."""

        self.install_copilot()

        exit_code, stdout, stderr = self.run_cli("uninstall", "--tool", "copilot")

        self.assertEqual(exit_code, 0, stderr)
        self.assertIn("Uninstall complete.", stdout)
        self.assertFalse((self.root / "ai-dev").exists())
        self.assertFalse((self.root / "AGENTS.md").exists())

    def test_init_without_tools_selects_the_detected_tools(self) -> None:
        """A non-interactive init without tools installs the detected set."""

        exit_code, stdout, stderr = self.run_cli(
            "init",
            "--yes",
            "--profile",
            "plain",
            "--language",
            "none",
        )

        self.assertEqual(exit_code, 0, stderr)
        lock = json.loads((self.root / "ai-dev" / "install.lock.json").read_text())
        self.assertTrue(lock["tools"])
        self.assertIn("copilot", lock["tools"])

    def test_list_tools_lists_every_registered_strategy(self) -> None:
        """The tool list names the six supported tools."""

        exit_code, stdout, stderr = self.run_cli("list-tools")

        self.assertEqual(exit_code, 0, stderr)
        for tool_id in ("copilot", "kilo", "opencode", "antigravity", "cursor", "claude"):
            self.assertIn(tool_id, stdout)

    def test_list_tools_json_payload(self) -> None:
        """The JSON tool list carries the detection evidence."""

        exit_code, stdout, stderr = self.run_cli("list-tools", "--json")

        self.assertEqual(exit_code, 0, stderr)
        payload = json.loads(stdout)
        self.assertEqual(len(payload["tools"]), 6)
        for item in payload["tools"]:
            self.assertIn("present", item)
            self.assertIn("evidence", item)

    def test_doctor_checks_every_guard_dialect(self) -> None:
        """The doctor runs both guard scripts for every dialect."""

        exit_code, stdout, stderr = self.run_cli("doctor")

        self.assertEqual(exit_code, 0, stdout + stderr)
        self.assertIn("copilot", stdout)
        self.assertIn("planner_guard", stdout)

    def test_doctor_json_payload(self) -> None:
        """The JSON doctor output carries the runtime and toolkit facts."""

        exit_code, stdout, stderr = self.run_cli("doctor", "--json")

        self.assertEqual(exit_code, 0, stderr)
        payload = json.loads(stdout)
        self.assertEqual(payload["command"], "doctor")
        self.assertTrue(payload["toolkit_version"])
        self.assertEqual(len(payload["checks"]), 10)

    def test_selected_strategies_rejects_unknown_tools(self) -> None:
        """Selecting an unregistered tool raises a wizard error."""

        with self.assertRaises(WizardError):
            cli._selected_strategies(("nope",))

    def test_selected_strategies_returns_instances(self) -> None:
        """Selecting known tools returns one instance per tool."""

        selected = cli._selected_strategies(("copilot", "claude"))

        self.assertEqual([strategy.id for strategy in selected], ["copilot", "claude"])

    def test_toolkit_version_reads_the_version_file(self) -> None:
        """The toolkit version comes from the VERSION file."""

        version, commit = cli._toolkit_version(ROOT)

        self.assertTrue(version)
        self.assertTrue(commit)

    def test_toolkit_version_without_a_version_file(self) -> None:
        """A directory without VERSION reports an empty version."""

        with tempfile.TemporaryDirectory() as empty:
            version, commit = cli._toolkit_version(Path(empty))

        self.assertEqual(version, "")
        self.assertEqual(commit, "")

    def test_guard_self_test_reports_a_missing_script(self) -> None:
        """A missing guard script is reported as a failed check."""

        result = cli._guard_self_test(
            Path("/nonexistent/aidev-guards.py"),
            "copilot",
            self.root,
            {},
        )

        self.assertFalse(result["passed"])
        self.assertIn("missing", result["error"])

    def test_contains_deny_rejects_non_json_output(self) -> None:
        """Guard output that is not JSON never counts as a denial."""

        self.assertFalse(cli._contains_deny("not json"))
        self.assertTrue(cli._contains_deny('{"decision": "deny"}'))

    def test_backup_artifact_paths_lists_backed_up_artifacts(self) -> None:
        """The backup scan returns the artifact paths it knows about."""

        backup = self.root / "ai-dev" / "backups" / "20260101-000000"
        backup.mkdir(parents=True)
        (backup / "AGENTS.md").write_text("backup\n", encoding="utf-8")

        paths = cli._backup_artifact_paths(self.root)

        self.assertEqual(paths, {"AGENTS.md"})

    def test_backup_artifact_paths_without_backups(self) -> None:
        """A project without backups has no backed-up artifacts."""

        self.assertEqual(cli._backup_artifact_paths(self.root), set())

    def test_remove_empty_runtime_removes_empty_directories(self) -> None:
        """The runtime cleanup removes the empty folders the install left behind."""

        stray = self.root / "ai-dev" / "stray"
        stray.mkdir(parents=True)

        cli._remove_empty_runtime(self.root)

        self.assertFalse((self.root / "ai-dev").exists())

    def test_remove_empty_runtime_keeps_a_runtime_that_still_holds_files(self) -> None:
        """The runtime cleanup keeps a runtime folder that still holds files."""

        stray = self.root / "ai-dev" / "stray"
        stray.mkdir(parents=True)
        (stray / "kept.txt").write_text("kept\n", encoding="utf-8")

        cli._remove_empty_runtime(self.root)

        self.assertTrue((self.root / "ai-dev" / "stray" / "kept.txt").is_file())

    def test_remove_empty_runtime_without_a_runtime_folder_is_a_no_op(self) -> None:
        """The runtime cleanup does nothing when there is no runtime folder."""

        cli._remove_empty_runtime(self.root)

        self.assertFalse((self.root / "ai-dev").exists())


if __name__ == "__main__":
    unittest.main()
