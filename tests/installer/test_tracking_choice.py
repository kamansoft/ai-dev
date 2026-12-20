"""Behaviour tests for the per-folder git tracking choice."""

import contextlib
import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "dev-tools" / "installer"))

from aidev_installer import cli
from aidev_installer.wizard import (
    WizardError,
    apply_tracking_policy,
)


class TrackingChoiceTest(unittest.TestCase):
    """Exercise apply_tracking_policy across the four tracked/not-tracked combinations."""

    def setUp(self) -> None:
        self._temporary = tempfile.TemporaryDirectory()
        self.root = Path(self._temporary.name)
        (self.root / ".git").mkdir()
        (self.root / "ai-dev").mkdir()
        (self.root / "ai-dev" / "projects-dev-notes").mkdir()
        (self.root / "ai-dev" / "config").mkdir()
        (self.root / "ai-dev" / "VERSION").write_text("0.1.0")
        (self.root / ".gitignore").write_text("# project gitignore\n")

    def tearDown(self) -> None:
        self._temporary.cleanup()

    def exclude_entries(self) -> list[str]:
        exclude = self.root / ".git" / "info" / "exclude"
        if not exclude.is_file():
            return []
        text = exclude.read_text(encoding="utf-8")
        in_block = False
        entries: list[str] = []
        for line in text.splitlines():
            if line == "# >>> ai-dev:installed (managed, do not edit inside) >>>":
                in_block = True
                continue
            if line == "# <<< ai-dev:installed <<<":
                in_block = False
                continue
            if in_block and line.strip():
                entries.append(line.strip())
        return entries

    def gitignore_text(self) -> str:
        return (self.root / ".gitignore").read_text(encoding="utf-8")

    def test_both_tracked_writes_no_exclude_entries(self):
        apply_tracking_policy(
            self.root,
            track_notes=True,
            track_ai_dev=True,
            notes_rel_path="ai-dev/projects-dev-notes/proj",
            artifact_paths=["ai-dev/hooks/aidev-guards.py", "ai-dev/config/guards.conf"],
        )
        self.assertEqual(self.exclude_entries(), [])

    def test_notes_excluded_ai_dev_tracked(self):
        apply_tracking_policy(
            self.root,
            track_notes=False,
            track_ai_dev=True,
            notes_rel_path="ai-dev/projects-dev-notes/proj",
            artifact_paths=["ai-dev/hooks/aidev-guards.py"],
        )
        self.assertEqual(self.exclude_entries(), ["ai-dev/projects-dev-notes/proj"])
        self.assertNotIn("projects-dev-notes", self.gitignore_text())

    def test_ai_dev_excluded_notes_tracked(self):
        apply_tracking_policy(
            self.root,
            track_notes=True,
            track_ai_dev=False,
            notes_rel_path="ai-dev/projects-dev-notes/proj",
            artifact_paths=["ai-dev/hooks/aidev-guards.py", "ai-dev/config/guards.conf"],
        )
        self.assertEqual(
            self.exclude_entries(),
            ["ai-dev/config/guards.conf", "ai-dev/hooks/aidev-guards.py"],
        )
        self.assertNotIn("hooks/aidev-guards.py", self.gitignore_text())

    def test_both_excluded(self):
        apply_tracking_policy(
            self.root,
            track_notes=False,
            track_ai_dev=False,
            notes_rel_path="ai-dev/projects-dev-notes/proj",
            artifact_paths=["ai-dev/hooks/aidev-guards.py"],
        )
        self.assertEqual(
            self.exclude_entries(),
            ["ai-dev/hooks/aidev-guards.py", "ai-dev/projects-dev-notes/proj"],
        )

    def test_gitignore_is_never_touched_by_tracking(self):
        apply_tracking_policy(
            self.root,
            track_notes=False,
            track_ai_dev=False,
            notes_rel_path="ai-dev/projects-dev-notes/proj",
            artifact_paths=["ai-dev/hooks/aidev-guards.py"],
        )
        self.assertEqual(self.gitignore_text(), "# project gitignore\n")

    def test_idempotent_re_apply(self):
        apply_tracking_policy(
            self.root,
            track_notes=False,
            track_ai_dev=False,
            notes_rel_path="ai-dev/projects-dev-notes/proj",
            artifact_paths=["ai-dev/hooks/aidev-guards.py"],
        )
        first = self.exclude_entries()
        apply_tracking_policy(
            self.root,
            track_notes=False,
            track_ai_dev=False,
            notes_rel_path="ai-dev/projects-dev-notes/proj",
            artifact_paths=["ai-dev/hooks/aidev-guards.py"],
        )
        self.assertEqual(self.exclude_entries(), first)


class TrackingCliTest(unittest.TestCase):
    """Exercise CLI-level behaviour for the tracking flags."""

    def setUp(self) -> None:
        self._temporary = tempfile.TemporaryDirectory()
        self.root = Path(self._temporary.name)
        subprocess.run(
            ["git", "init", "-q", "-b", "main"], cwd=self.root, check=True,
            capture_output=True,
        )
        subprocess.run(
            ["git", "config", "user.name", "T"], cwd=self.root, check=True,
            capture_output=True,
        )
        subprocess.run(
            ["git", "config", "user.email", "t@example.invalid"], cwd=self.root,
            check=True, capture_output=True,
        )
        (self.root / "README.md").write_text("# x\n")
        subprocess.run(["git", "add", "README.md"], cwd=self.root, check=True, capture_output=True)
        subprocess.run(["git", "commit", "-q", "-m", "chore: base"], cwd=self.root, check=True, capture_output=True)

    def tearDown(self) -> None:
        self._temporary.cleanup()

    def run_cli(self, *arguments: str):
        stdout = io.StringIO()
        stderr = io.StringIO()
        previous = os.getcwd()
        os.chdir(self.root)
        try:
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                exit_code = cli.main(list(arguments))
        finally:
            os.chdir(previous)
        return exit_code, stdout.getvalue(), stderr.getvalue()

    def test_gitignore_and_track_notes_are_mutually_exclusive(self):
        exit_code, _out, err = self.run_cli(
            "init", "--yes", "--tools", "kilo", "--gitignore", "local",
            "--track-notes", "no",
        )
        self.assertEqual(exit_code, 1)
        self.assertIn("mutually exclusive", err)

    def test_gitignore_and_track_ai_dev_are_mutually_exclusive(self):
        exit_code, _out, err = self.run_cli(
            "init", "--yes", "--tools", "kilo", "--track-ai-dev", "no",
            "--gitignore", "shared",
        )
        self.assertEqual(exit_code, 1)
        self.assertIn("mutually exclusive", err)


if __name__ == "__main__":
    unittest.main()
