"""Behaviour tests for the interactive ai-dev installation wizard."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "dev-tools" / "installer"))

from aidev_installer.context import Detection
from aidev_installer.plan import FileArtifact
from aidev_installer.strategies.base import WizardOption
from aidev_installer.wizard import WizardConfig, WizardError, run_wizard


class ScriptedStrategy:
    """Minimal strategy used to exercise the wizard without production tools."""

    id = "scripted"
    display_name = "Scripted Tool"
    supported_components = frozenset({"agents", "rules"})

    def __init__(self, strategy_id: str, with_option: bool = False) -> None:
        self.id = strategy_id
        self.display_name = f"Scripted {strategy_id}"
        self.with_option = with_option

    def detect(self, project_root: Path) -> Detection:
        """Return scripted detection evidence."""

        return Detection(True, [f"{self.id} fixture present"])

    def plan(self, context) -> list[FileArtifact]:
        """Return one stable tool-native file."""

        return [
            FileArtifact(
                path=f".scripted/{self.id}.md",
                content=f"# {self.id}\n".encode(),
                owner=self.id,
            )
        ]

    def options(self) -> list[WizardOption]:
        """Return one scripted option when requested."""

        if not self.with_option:
            return []
        return [
            WizardOption(
                id=f"{self.id}.example",
                prompt=f"Enable {self.id} example option?",
                default="no",
                choices=("yes", "no"),
            )
        ]

    def limitations(self, context) -> list[str]:
        """Return a scripted limitation."""

        return [f"{self.id} limitation"]

    def post_install_notes(self, context) -> list[str]:
        """Return a scripted post-install note."""

        return [f"{self.id} note"]


class ScriptedInput:
    """Queue-backed input function that fails when the wizard asks too much."""

    def __init__(self, answers: list[str]) -> None:
        self.answers = list(answers)

    def __call__(self, prompt: str = "") -> str:
        """Return the next scripted answer."""

        if not self.answers:
            raise AssertionError(f"unexpected prompt: {prompt}")
        return self.answers.pop(0)


class WizardTest(unittest.TestCase):
    """Exercise the scripted wizard workflow."""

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
        self.strategies = (
            ScriptedStrategy("alpha"),
            ScriptedStrategy("beta", with_option=True),
        )

    def tearDown(self) -> None:
        self._temporary.cleanup()

    def config(self) -> WizardConfig:
        """Return a wizard configuration for the temporary project."""

        return WizardConfig(
            project_root=self.root,
            toolkit_root=ROOT,
            mode="init",
        )

    def answers(self, final_answer: str) -> list[str]:
        """Return the shared interactive answer prefix and final decision."""

        return ["y", "1,2", "", "yes", "1", final_answer]

    def test_scripted_two_tool_refusal_writes_nothing(self) -> None:
        """A declined plan exits successfully without changing the project."""

        before = self.snapshot()
        output: list[str] = []

        result = run_wizard(
            self.config(),
            strategies=self.strategies,
            input_fn=ScriptedInput(self.answers("n")),
            output_fn=output.append,
        )

        self.assertEqual(result.exit_code, 0)
        self.assertFalse(result.applied)
        self.assertEqual(self.snapshot(), before)
        self.assertIn("Select tools", "\n".join(output))

    def test_scripted_diff_then_acceptance_installs_and_locks(self) -> None:
        """Requesting a diff returns to the prompt and acceptance installs."""

        output: list[str] = []

        result = run_wizard(
            self.config(),
            strategies=self.strategies,
            input_fn=ScriptedInput(self.answers("d") + ["y"]),
            output_fn=output.append,
        )

        self.assertEqual(result.exit_code, 0)
        self.assertTrue(result.applied)
        self.assertTrue((self.root / ".scripted" / "alpha.md").is_file())
        self.assertTrue((self.root / ".scripted" / "beta.md").is_file())
        self.assertTrue((self.root / "ai-dev" / "install.lock.json").is_file())
        self.assertTrue((self.root / "ai-dev" / "VERSION").is_file())
        text = "\n".join(output)
        self.assertIn("Unified diff", text)
        self.assertIn("alpha limitation", text)
        self.assertIn("beta note", text)

    def test_explicit_answers_are_non_interactive(self) -> None:
        """Explicit wizard answers avoid every question."""

        config = WizardConfig(
            project_root=self.root,
            toolkit_root=ROOT,
            mode="init",
            tools=("alpha", "beta"),
            components=("agents",),
            profile="plain",
            language="none",
            gitignore="no",
            yes=True,
        )
        output: list[str] = []

        result = run_wizard(
            config,
            strategies=self.strategies,
            input_fn=ScriptedInput([]),
            output_fn=output.append,
        )

        self.assertEqual(result.exit_code, 0)
        self.assertTrue(result.applied)
        self.assertEqual(result.tools, ("alpha", "beta"))
        self.assertTrue((self.root / "ai-dev" / "install.lock.json").is_file())

    def test_full_uninstall_removes_empty_managed_files_and_directories(self) -> None:
        """Full uninstall restores a project with no empty ai-dev artifacts."""

        self.run_cli(
            "init",
            "--yes",
            "--tools",
            "copilot",
            "--profile",
            "plain",
            "--language",
            "none",
        )

        completed = self.run_cli("uninstall")

        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertFalse((self.root / "AGENTS.md").exists())
        self.assertFalse((self.root / ".mcp.json").exists())
        self.assertFalse((self.root / ".github").exists())
        self.assertFalse((self.root / "ai-dev").exists())

    def test_last_tool_uninstall_removes_the_shared_runtime(self) -> None:
        """Removing the final tool removes the runtime it exclusively owned."""

        self.run_cli(
            "init",
            "--yes",
            "--tools",
            "copilot",
            "--profile",
            "plain",
            "--language",
            "none",
        )

        completed = self.run_cli("uninstall", "--tool", "copilot")

        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertFalse((self.root / "ai-dev").exists())
        self.assertFalse((self.root / "AGENTS.md").exists())
        self.assertFalse((self.root / ".mcp.json").exists())

    def test_uninstall_removes_the_link_into_the_runtime_and_keeps_the_overrides(self) -> None:
        """The uninstaller drops the dangling dgit.sh link and reports the overrides."""

        self.run_cli(
            "init",
            "--yes",
            "--tools",
            "copilot",
            "--profile",
            "plain",
            "--language",
            "none",
        )
        (self.root / "dgit.sh").symlink_to("ai-dev/dev-tools/core/bin/dgit.sh")
        override = self.root / "docker-compose.override.yaml"
        override.write_text("services:\n  app:\n    # your own setting\n", encoding="utf-8")

        completed = self.run_cli("uninstall")

        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertFalse((self.root / "dgit.sh").exists())
        self.assertTrue(override.is_file())
        self.assertIn("kept", completed.stdout)

    def test_declining_the_detected_profile_asks_for_profile_and_language(self) -> None:
        """Refusing the detected profile opens the numbered profile and language lists."""

        output: list[str] = []

        result = run_wizard(
            self.config(),
            strategies=self.strategies,
            input_fn=ScriptedInput(["n", "7", "5", "1,2", "", "yes", "1", "n"]),
            output_fn=output.append,
        )

        text = "\n".join(output)
        self.assertEqual(result.exit_code, 0)
        self.assertIn("Profile:", text)
        self.assertIn("Language:", text)
        self.assertEqual(result.profile, "plain")
        self.assertEqual(result.language, "none")

    def test_profile_and_language_answers_accept_names(self) -> None:
        """The profile and language lists also accept the choice names."""

        output: list[str] = []

        result = run_wizard(
            self.config(),
            strategies=self.strategies,
            input_fn=ScriptedInput(["n", "plain", "none", "1,2", "", "yes", "y", "y", "n"]),
            output_fn=output.append,
        )

        self.assertEqual(result.exit_code, 0)
        self.assertEqual(result.profile, "plain")
        self.assertEqual(result.language, "none")

    def test_unknown_profile_answer_keeps_the_detected_choice(self) -> None:
        """An answer that matches nothing keeps the detected profile and language."""

        result = run_wizard(
            self.config(),
            strategies=self.strategies,
            input_fn=ScriptedInput(["n", "what", "huh", "1,2", "", "yes", "y", "y", "n"]),
            output_fn=lambda message: None,
        )

        self.assertEqual(result.exit_code, 0)
        self.assertEqual(result.profile, "plain")
        self.assertEqual(result.language, "none")

    def test_legacy_runtime_symlink_is_migrated_after_confirmation(self) -> None:
        """A confirmed legacy runtime symlink becomes a real folder."""

        (self.root / "ai-dev").symlink_to(ROOT, target_is_directory=True)
        output: list[str] = []

        result = run_wizard(
            self.config(),
            strategies=self.strategies,
            input_fn=ScriptedInput(["1", "y", "1,2", "", "yes", "y", "y", "n"]),
            output_fn=output.append,
        )

        text = "\n".join(output)
        self.assertEqual(result.exit_code, 0)
        self.assertIn("Legacy symlink installation detected", text)
        self.assertIn("ai-dev", result.migration_paths)
        self.assertTrue((self.root / "ai-dev").is_dir())
        self.assertFalse((self.root / "ai-dev").is_symlink())

    def test_legacy_runtime_symlink_without_the_runtime_is_refused(self) -> None:
        """A legacy runtime symlink that is not migrated stops the wizard."""

        (self.root / "ai-dev").symlink_to(ROOT, target_is_directory=True)
        (self.root / "dgit.sh").symlink_to(ROOT / "dev-tools" / "core" / "bin" / "dgit.sh")

        with self.assertRaises(WizardError):
            run_wizard(
                self.config(),
                strategies=self.strategies,
                input_fn=ScriptedInput(["2", "y", "1,2", "", "yes", "1", "n"]),
                output_fn=lambda message: None,
            )

    def run_cli(self, *arguments: str) -> subprocess.CompletedProcess[str]:
        """Run the installer CLI in the temporary project."""

        environment = os.environ.copy()
        installer = str(ROOT / "dev-tools" / "installer")
        environment["PYTHONPATH"] = installer
        return subprocess.run(
            [sys.executable, "-m", "aidev_installer", *arguments],
            cwd=self.root,
            env=environment,
            check=False,
            capture_output=True,
            text=True,
        )

    def snapshot(self) -> dict[str, bytes]:
        """Return project file contents excluding git metadata."""

        return {
            str(path.relative_to(self.root)): path.read_bytes()
            for path in sorted(self.root.rglob("*"))
            if path.is_file() and ".git" not in path.relative_to(self.root).parts
        }


if __name__ == "__main__":
    unittest.main()
