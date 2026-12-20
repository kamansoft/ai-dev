"""Behaviour tests for distribution-root resolution."""

import contextlib
import io
import os
import shutil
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


@contextlib.contextmanager
def working_directory(path: Path):
    previous = Path.cwd()
    os.chdir(path)
    try:
        yield path
    finally:
        os.chdir(previous)


class DistrootTest(unittest.TestCase):
    """Exercise resolve_toolkit_root() across its resolution branches."""

    def setUp(self) -> None:
        self._temporary = tempfile.TemporaryDirectory()
        self.tmp = Path(self._temporary.name)
        # A checkout-like root with the four required markers.
        self.checkout = self.tmp / "checkout"
        self.checkout.mkdir()
        for marker in MARKERS:
            (self.checkout / marker).mkdir(exist_ok=True) if marker != "VERSION" else (
                self.checkout / marker
            ).write_text("0.1.0")
        subprocess.run(["git", "init", "-q", "-b", "main"], cwd=self.checkout, capture_output=True)

    def tearDown(self) -> None:
        self._temporary.cleanup()

    def run_from(self, cwd: Path, env_override: str | None = None):
        env = dict(os.environ)
        if env_override is None:
            env.pop("AIDEV_TOOLKIT_ROOT", None)
        else:
            env["AIDEV_TOOLKIT_ROOT"] = env_override
        old_cwd = Path.cwd()
        os.chdir(cwd)
        try:
            return resolve_toolkit_root()
        finally:
            os.chdir(old_cwd)

    def test_dev_mode_checkout_resolution(self):
        """Branch 3: running from a toolkit checkout resolves the checkout root."""

        root = self.run_from(self.checkout)
        self.assertEqual(root, self.checkout)

    def test_env_override_valid(self):
        """Branch 1: AIDEV_TOOLKIT_ROOT with a valid path returns that directory."""

        root = self.run_from(self.checkout, env_override=str(self.checkout))
        self.assertEqual(root, self.checkout)

    def test_env_override_invalid_raises_wizard_error(self):
        """Branch 1: an invalid AIDEV_TOOLKIT_ROOT raises WizardError naming the path."""

        invalid = self.tmp / "nonexistent"
        with self.assertRaises(WizardError) as caught:
            self.run_from(self.checkout, env_override=str(invalid))
        message = str(caught.exception)
        self.assertIn(str(invalid), message)

    def test_sibling_layout_vendor_snapshot(self):
        """Branch 3 fallback: a vendor/ directory with agent-kit+dev-tools siblings resolves."""

        vendor = self.tmp / "vendor"
        vendor.mkdir()
        # Only vendored dirs matter; VERSION and config/ also present.
        (vendor / "aidev_installer").mkdir()
        (vendor / "agent-kit").mkdir()
        (vendor / "dev-tools").mkdir()
        (vendor / "config").mkdir()
        (vendor / "VERSION").write_text("0.2.0")
        root = self.run_from(vendor)
        self.assertEqual(root, vendor)

    def test_all_branches_exhausted_raises_wizard_error(self):
        """Branch 4: no valid root anywhere raises WizardError listing attempts."""

        bare = self.tmp / "bare"
        bare.mkdir()
        # bare has none of the markers; ensure AIDEV_TOOLKIT_ROOT is unset.
        with self.assertRaises(WizardError) as caught:
            self.run_from(bare)
        message = str(caught.exception)
        self.assertIn("Attempts", message)
        self.assertIn("AIDEV_TOOLKIT_ROOT", message)

    def test_importlib_branch_inactive_without_data(self):
        """Branch 2 is skipped when no _data/ directory exists inside the package."""

        # Running from the checkout (branch 3) must still resolve even though
        # importlib.resources.files("aidev_installer")/_data does not exist.
        root = self.run_from(self.checkout)
        self.assertEqual(root, self.checkout)


if __name__ == "__main__":
    unittest.main()
