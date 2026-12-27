"""Behaviour tests for compose-app runtime wiring (Option A)."""

import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "dev-tools" / "installer"))

from aidev_installer.context import InstallContext
from aidev_installer.compose import (
    allocate_ports,
    apply_compose_wiring,
    compose_app_port,
    compose_app_service,
    compose_wiring_values,
    derive_pgdatabase,
    ports_alias_for,
    ports_file,
    ports_row,
    render_override,
)
from aidev_installer.wizard import WizardConfig, build_install_plan
from aidev_installer.strategies.base import ToolStrategy


class _NullStrategy(ToolStrategy):
    """Strategy that renders nothing."""

    id = "null"
    display_name = "Null Tool"
    supported_components = frozenset()

    def detect(self, project_root):
        from aidev_installer.context import Detection

        return Detection(False, [])

    def plan(self, context):
        return []


class ComposeWiringTest(unittest.TestCase):
    """Exercise port allocation, override rendering and the dgit shim."""

    def setUp(self):
        self._temp = tempfile.TemporaryDirectory()
        self.root = Path(self._temp.name)
        self.toolkit = Path(self._temp.name) / "toolkit"
        (self.toolkit / "config").mkdir(parents=True)
        (self.toolkit / "dev-tools" / "core" / "templates").mkdir(parents=True)
        shutil.copy2(
            ROOT / "dev-tools" / "core" / "templates" / "docker-compose.override.yaml.tmpl",
            self.toolkit / "dev-tools" / "core" / "templates" / "docker-compose.override.yaml.tmpl",
        )
        (self.toolkit / "config" / "ai-dev.env").write_text(
            "AIDEV_API_PORT_RANGE=5100-5199\n"
            "AIDEV_HEALTH_PORT_RANGE=5200-5299\n"
            "AIDEV_NETWORK=aidev-net\n"
            "AIDEV_PREFIX=aidev\n",
            encoding="utf-8",
        )
        self.ports_file = self.root / "ports.tsv"
        os.environ["AIDEV_PORTS_FILE"] = str(self.ports_file)

    def tearDown(self):
        self._temp.cleanup()
        os.environ.pop("AIDEV_PORTS_FILE", None)

    def _compose_project(self, service_port="3000"):
        project = self.root / "proj"
        project.mkdir()
        (project / "docker-compose.yaml").write_text(
            f"services:\n  app:\n    build: .\n    ports:\n      - \"{service_port}:{service_port}\"\n",
            encoding="utf-8",
        )
        return project

    def test_alias_and_pgdatabase(self):
        self.assertEqual(ports_alias_for("ListMenu API"), "listmenu-api")
        self.assertEqual(ports_alias_for("my.project_v2"), "my-project-v2")
        self.assertEqual(derive_pgdatabase("ListMenu API"), "listmenu_api")
        self.assertEqual(derive_pgdatabase("A__B!!"), "a_b")

    def test_compose_service_and_port(self):
        project = self._compose_project()
        self.assertEqual(compose_app_service(project), "app")
        self.assertEqual(compose_app_port(project, "app"), "3000")

    def test_allocate_ports_persists_a_row(self):
        registry = self.ports_file
        alias, api, health = allocate_ports(
            registry, "my-app", "my-app", "5100-5199", "5200-5299", persist=True
        )
        self.assertEqual(alias, "my-app")
        self.assertTrue(api.isdigit() and health.isdigit())
        row = ports_row(registry, "my-app")
        self.assertIsNotNone(row)
        self.assertEqual(row[1], "my-app")
        # Reuse: a second call returns the same row without appending.
        before = registry.read_text()
        allocate_ports(
            registry, "my-app", "my-app", "5100-5199", "5200-5299", persist=True
        )
        self.assertEqual(registry.read_text(), before)

    def test_render_override_contains_managed_regions(self):
        project = self._compose_project()
        values = {
            "project": "proj",
            "repo_path": str(project),
            "state_dir": str(project / "ai-dev" / "local-dev"),
            "app_service": "app",
            "app_port": "3000",
            "app_health_port": "3000",
            "app_alias": "proj",
            "api_port": "5100",
            "health_port": "5200",
            "pgdatabase": "proj",
            "network": "aidev-net",
            "prefix": "aidev",
        }
        rendered = render_override(self.toolkit, values)
        self.assertIn("# >>> ai-dev managed: app >>>", rendered)
        self.assertIn("# <<< ai-dev managed: app <<<", rendered)
        self.assertIn("# >>> ai-dev managed: database >>>", rendered)
        self.assertIn("5100:3000", rendered)
        self.assertIn("5200:3000", rendered)
        self.assertIn("proj", rendered)

    def test_apply_compose_wiring_creates_override_and_shim(self):
        project = self._compose_project()
        context = InstallContext(
            project_root=project,
            toolkit_root=self.toolkit,
            toolkit_version="1.0.0",
            profile="compose-app",
            language="none",
            gitignore="no",
            components=frozenset(),
            kit=None,
            options={"project": "proj"},
        )
        changes = apply_compose_wiring(project, self.toolkit, context)
        paths = {change["path"] for change in changes}

        override = project / "docker-compose.override.yaml"
        self.assertTrue(override.is_file(), "override should be rendered")
        rendered = override.read_text(encoding="utf-8")
        self.assertIn("# >>> ai-dev managed: app >>>", rendered)

        dgit = project / "dgit.sh"
        self.assertTrue(dgit.is_symlink(), "dgit.sh shim should be created")

        self.assertTrue(self.ports_file.is_file(), "port registry should exist")
        self.assertIsNotNone(ports_row(self.ports_file, "proj"))

        # Idempotent: re-running creates nothing new.
        before = len(list(self.root.rglob("*")))
        changes2 = apply_compose_wiring(project, self.toolkit, context)
        self.assertEqual(changes2, [], "re-wiring should not add changes")

    def test_build_install_plan_records_compose_service_knobs(self):
        project = self._compose_project()
        config = WizardConfig(
            project_root=project,
            toolkit_root=ROOT,
            mode="init",
            yes=True,
        )
        plan, context = build_install_plan(
            config,
            strategies=[_NullStrategy()],
            tool_ids=(),
            components=(),
            profile="compose-app",
            language="none",
            gitignore="no",
            options={},
        )
        self.assertEqual(context.profile, "compose-app")
        self.assertIn("app_service", context.options)
        self.assertEqual(context.options["app_service"], "app")
        self.assertIn("api_port", context.options)
        self.assertIn("health_port", context.options)
        self.assertIn("pgdatabase", context.options)
        self.assertTrue(plan.files, "plan should render the runtime copy")


if __name__ == "__main__":
    unittest.main()
