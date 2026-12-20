"""Behaviour tests for distribution-root resolution."""

import contextlib
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "dev-tools" / "installer"))

from aidev_installer.distroot import resolve_toolkit_root
from aidev_installer.wizard import WizardError

MARKERS = ("agent-kit", "dev-tools", "config", "VERSION")


class DistrootTest(unittest.TestCase):
    """Exercise resolve_toolkit_root() across its resolution branches."""

    def setUp(self) -> None:
        self._temporary = tempfile.TemporaryDirectory()
        self.tmp = Path(self._temporary.name)

    def tearDown(self) -> None:
        self._temporary.cleanup()

    def run_with_env(self, env_override: str | None = None):
        env = dict(os.environ)
        if env_override is None:
            env.pop("AIDEV_TOOLKIT_ROOT", None)
        else:
            env["AIDEV_TOOLKIT_ROOT"] = env_override
        old = dict(os.environ)
        os.environ.clear()
        os.environ.update(env)
        try:
            return resolve_toolkit_root()
        finally:
            os.environ.clear()
            os.environ.update(old)

    def test_dev_mode_checkout_resolution(self):
        """Branch 3 fallback: running from the toolkit checkout resolves the checkout root."""

        root = self.run_with_env()
        # __file__ is inside this repo; walking up finds the repo root which has all markers.
        self.assertEqual(root, ROOT)

    def test_env_override_valid(self):
        """Branch 1: AIDEV_TOOLKIT_ROOT with a valid path returns that directory."""

        root = self.run_with_env(env_override=str(ROOT))
        self.assertEqual(root, ROOT)

    def test_env_override_invalid_raises_wizard_error(self):
        """Branch 1: an invalid AIDEV_TOOLKIT_ROOT raises WizardError naming the path."""

        invalid = self.tmp / "nonexistent"
        with self.assertRaises(WizardError) as caught:
            self.run_with_env(env_override=str(invalid))
        message = str(caught.exception)
        self.assertIn(str(invalid), message)

    def test_env_override_missing_marker_raises_wizard_error(self):
        """Branch 1: a path missing a required marker raises WizardError."""

        bare = self.tmp / "bare"
        bare.mkdir()
        with self.assertRaises(WizardError) as caught:
            self.run_with_env(env_override=str(bare))
        message = str(caught.exception)
        self.assertIn(str(bare), message)

    def test_importlib_branch_inactive_without_data(self):
        """Branch 2 is skipped when no _data/ directory exists inside the package."""

        # Running from the checkout still resolves (branch 3) even though
        # importlib.resources.files("aidev_installer")/_data does not exist.
        root = self.run_with_env()
        self.assertEqual(root, ROOT)


if __name__ == "__main__":
    unittest.main()
