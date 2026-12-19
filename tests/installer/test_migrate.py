"""Behaviour tests for migration from the legacy symlink installation."""

import os
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "dev-tools" / "installer"))

from aidev_installer.migrate import apply_migration, detect_legacy_links


class MigrationTest(unittest.TestCase):
    """Exercise legacy link detection and confirmed migration."""

    def setUp(self) -> None:
        self._temporary = tempfile.TemporaryDirectory()
        self.base = Path(self._temporary.name)
        self.project = self.base / "project"
        self.toolkit = self.base / "toolkit"
        self.project.mkdir()
        self.toolkit.mkdir()
        (self.project / ".git" / "info").mkdir(parents=True)
        (self.toolkit / "agent-kit" / "skills" / "demo").mkdir(parents=True)
        (self.toolkit / "agent-kit" / "skills" / "demo" / "SKILL.md").write_text(
            "# demo\n",
            encoding="utf-8",
        )
        (self.toolkit / "dev-tools" / "core" / "bin").mkdir(parents=True)
        (self.toolkit / "dev-tools" / "core" / "bin" / "dgit.sh").write_text(
            "#!/usr/bin/env bash\n",
            encoding="utf-8",
        )
        state = self.toolkit / "projects-dev-notes" / "project" / "local-dev"
        state.mkdir(parents=True)
        (state / "marker.txt").write_text("keep\n", encoding="utf-8")
        skill = self.project / ".github" / "skills" / "demo"
        skill.parent.mkdir(parents=True)
        skill.symlink_to(
            self.toolkit / "agent-kit" / "skills" / "demo",
            target_is_directory=True,
        )
        unrelated = self.project / ".github" / "workflows" / "demo"
        unrelated.parent.mkdir(parents=True)
        unrelated.symlink_to(
            self.toolkit / "agent-kit" / "skills" / "demo",
            target_is_directory=True,
        )
        (self.project / "ai-dev").symlink_to(self.toolkit, target_is_directory=True)
        (self.project / "dgit.sh").symlink_to(
            self.toolkit / "dev-tools" / "core" / "bin" / "dgit.sh"
        )
        (self.project / ".git" / "info" / "exclude").write_text(
            "user-line\n"
            "# >>> ai-dev managed (do not edit inside; rerun install.sh) >>>\n"
            "ai-dev\n"
            "dgit.sh\n"
            ".github/skills/demo\n"
            "# <<< ai-dev managed <<<\n",
            encoding="utf-8",
        )

    def tearDown(self) -> None:
        self._temporary.cleanup()

    def test_detects_legacy_kit_aidev_and_dgit_symlinks(self) -> None:
        """Detection reports every legacy symlink kind."""

        links = detect_legacy_links(self.project, self.toolkit)

        self.assertEqual(
            {link.kind for link in links},
            {"kit", "aidev", "dgit"},
        )
        paths = {link.path for link in links}
        self.assertIn(
            ".github/skills/demo",
            paths,
        )
        self.assertNotIn(".github/workflows/demo", paths)

    def test_confirmed_migration_removes_links_and_repoints_dgit(self) -> None:
        """Applying confirmed migration creates a real runtime folder."""

        links = detect_legacy_links(self.project, self.toolkit)

        changed = apply_migration(
            self.project,
            links,
            confirmed_paths={link.path for link in links},
        )

        self.assertEqual(len(changed), len(links))
        self.assertFalse((self.project / ".github" / "skills" / "demo").is_symlink())
        self.assertFalse((self.project / "ai-dev").is_symlink())
        self.assertTrue((self.project / "ai-dev").is_dir())
        self.assertTrue((self.project / "dgit.sh").is_symlink())
        self.assertEqual(
            os.readlink(self.project / "dgit.sh"),
            "ai-dev/dev-tools/core/bin/dgit.sh",
        )
        exclude = (self.project / ".git" / "info" / "exclude").read_text(
            encoding="utf-8"
        )
        self.assertIn("user-line", exclude)
        self.assertNotIn(".github/skills/demo", exclude)
        self.assertNotIn("dgit.sh", exclude)
        self.assertNotIn("\nai-dev\n", exclude)
        self.assertTrue(
            (
                self.toolkit
                / "projects-dev-notes"
                / "project"
                / "local-dev"
                / "marker.txt"
            ).is_file()
        )

    def test_unconfirmed_link_is_left_untouched(self) -> None:
        """Only confirmed legacy items are changed."""

        links = detect_legacy_links(self.project, self.toolkit)
        kit_path = next(link.path for link in links if link.kind == "kit")

        apply_migration(
            self.project,
            links,
            confirmed_paths=set(),
        )

        self.assertTrue((self.project / kit_path).is_symlink())


if __name__ == "__main__":
    unittest.main()
