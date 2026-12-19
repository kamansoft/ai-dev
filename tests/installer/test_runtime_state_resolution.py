"""Tests that a project runtime copy resolves its machine state without the toolkit."""

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from aidev_installer.context import InstallContext
from aidev_installer.runtime import RUNTIME_ROOT, runtime_artifacts, version_descriptor

ROOT = Path(__file__).resolve().parents[2]
TOOLKIT_ROOT = ROOT
CORE_LIB = TOOLKIT_ROOT / "dev-tools/core/bin/lib"


def shell(env: dict[str, str], script: str) -> str:
    """Run a bash snippet with the toolkit libraries available."""

    environment = dict(os.environ)
    environment.update(env)
    environment["AIDEV_CORE_LIB"] = str(CORE_LIB)
    result = subprocess.run(
        ["bash", "-c", script],
        capture_output=True,
        text=True,
        check=False,
        env=environment,
    )
    if result.returncode != 0:
        raise AssertionError(f"bash failed: {result.stderr.strip()}")
    return result.stdout.strip()


def runtime_context(project_root: Path) -> InstallContext:
    """Return a context for a project root."""

    from aidev_installer.kit import load_kit

    return InstallContext(
        project_root=project_root,
        toolkit_root=TOOLKIT_ROOT,
        toolkit_version="0.1.0",
        profile="standard",
        language="node-nestjs-typescript",
        gitignore="shared",
        components=frozenset({"core", "agents", "hooks", "mcp"}),
        kit=load_kit(TOOLKIT_ROOT, "standard", "node-nestjs-typescript"),
        options={},
    )


class VersionDescriptorTest(unittest.TestCase):
    def test_descriptor_records_version_commit_and_toolkit(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            descriptor = version_descriptor(runtime_context(Path(folder)))

        values = dict(
            line.split("=", 1) for line in descriptor.splitlines() if "=" in line
        )
        self.assertEqual(values["version"], "0.1.0")
        self.assertTrue(values["commit"])
        self.assertEqual(values["toolkit"], str(TOOLKIT_ROOT.resolve()))

    def test_runtime_writes_the_descriptor_to_the_version_file(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            artifacts = runtime_artifacts(runtime_context(Path(folder)))
            version = next(
                artifact for artifact in artifacts if artifact.path == f"{RUNTIME_ROOT}/VERSION"
            )

        self.assertIn(b"version=0.1.0", version.content)
        self.assertIn(b"toolkit=", version.content)


class StateResolutionTest(unittest.TestCase):
    def setUp(self) -> None:
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.folder, True)
        self.home = self.folder / "ai-dev"
        self.home.mkdir()
        self.toolkit = self.folder / "toolkit"
        (self.toolkit / "config").mkdir(parents=True)

    def write_descriptor(self, toolkit: str) -> None:
        """Write a runtime descriptor that points at a toolkit."""

        (self.home / "VERSION").write_text(
            f"version=0.1.0\ncommit=abc1234\ntoolkit={toolkit}\n", encoding="utf-8"
        )

    def test_state_home_override_wins(self) -> None:
        target = self.folder / "elsewhere"
        output = shell(
            {
                "AIDEV_HOME": str(self.home),
                "AIDEV_STATE_HOME": str(target),
            },
            'source "$AIDEV_CORE_LIB/config.sh"; source "$AIDEV_CORE_LIB/project-root.sh"; resolve_state_dir_for_project demo',
        )
        self.assertEqual(output, str(target))

    def test_toolkit_on_the_machine_hosts_the_state(self) -> None:
        self.write_descriptor(str(self.toolkit))
        output = shell(
            {"AIDEV_HOME": str(self.home)},
            'source "$AIDEV_CORE_LIB/config.sh"; source "$AIDEV_CORE_LIB/project-root.sh"; resolve_state_dir_for_project demo',
        )
        self.assertEqual(output, str(self.toolkit / "projects-dev-notes/demo/local-dev"))

    def test_copy_without_its_toolkit_keeps_the_state_local(self) -> None:
        (self.home / "install.lock.json").write_text("{}", encoding="utf-8")
        self.write_descriptor(str(self.folder / "gone"))
        output = shell(
            {"AIDEV_HOME": str(self.home)},
            'source "$AIDEV_CORE_LIB/config.sh"; source "$AIDEV_CORE_LIB/project-root.sh"; resolve_state_dir_for_project demo',
        )
        self.assertEqual(output, str(self.home / "local-dev"))

    def test_the_toolkit_itself_keeps_the_notes_layout(self) -> None:
        output = shell(
            {"AIDEV_HOME": str(self.home)},
            'source "$AIDEV_CORE_LIB/config.sh"; source "$AIDEV_CORE_LIB/project-root.sh"; resolve_state_dir_for_project demo',
        )
        self.assertEqual(output, str(self.home / "projects-dev-notes/demo/local-dev"))

    def test_ports_registry_stays_in_the_toolkit(self) -> None:
        self.write_descriptor(str(self.toolkit))
        output = shell(
            {"AIDEV_HOME": str(self.home)},
            'source "$AIDEV_CORE_LIB/config.sh"; source "$AIDEV_CORE_LIB/ports.sh"; printf "%s" "$PORTS_FILE"',
        )
        self.assertEqual(output, str(self.toolkit / "registry/ports.tsv"))

    def test_ports_registry_falls_back_to_the_copy(self) -> None:
        (self.home / "install.lock.json").write_text("{}", encoding="utf-8")
        self.write_descriptor(str(self.folder / "gone"))
        output = shell(
            {"AIDEV_HOME": str(self.home)},
            'source "$AIDEV_CORE_LIB/config.sh"; source "$AIDEV_CORE_LIB/ports.sh"; printf "%s" "$PORTS_FILE"',
        )
        self.assertEqual(output, str(self.home / "local-dev/ports.tsv"))

    def test_runtime_descriptor_is_read_by_the_shell_libraries(self) -> None:
        self.write_descriptor(str(self.toolkit))
        output = shell(
            {"AIDEV_HOME": str(self.home)},
            'source "$AIDEV_CORE_LIB/config.sh"; printf "%s|%s|%s" "$AIDEV_RUNTIME_VERSION" "$AIDEV_RUNTIME_COMMIT" "$AIDEV_TOOLKIT_HOME"',
        )
        self.assertEqual(output, f"0.1.0|abc1234|{self.toolkit}")


if __name__ == "__main__":
    unittest.main()
