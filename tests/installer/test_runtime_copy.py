"""Tests for the runtime copy model and the project knobs it renders."""

import sys
import tempfile
import unittest
from pathlib import Path
from types import MappingProxyType


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "dev-tools" / "installer"))

from aidev_installer.context import InstallContext
from aidev_installer.kit import load_kit
from aidev_installer.runtime import (
    component_enabled,
    environment_state,
    project_env_content,
    runtime_artifacts,
    state_home,
    version_descriptor,
)


class RuntimeCopyTest(unittest.TestCase):
    """Exercise the runtime copy set and the files it renders."""

    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.project_root = Path(directory.name)

    def context(
        self,
        *,
        language: str = "none",
        profile: str = "plain",
        options: dict[str, str] | None = None,
    ) -> InstallContext:
        """Return an install context for the temporary project."""

        return InstallContext(
            project_root=self.project_root,
            toolkit_root=ROOT,
            toolkit_version="1.4.0",
            profile=profile,
            language=language,
            gitignore="no",
            components=frozenset({"agents", "rules", "skills", "hooks", "mcp"}),
            kit=load_kit(ROOT, profile, language),
            options=MappingProxyType(options or {}),
        )

    def test_project_env_records_the_profile_and_the_language(self) -> None:
        """The knobs file names the profile, the language and the default branch."""

        content = project_env_content(self.context())

        self.assertIn("AIDEV_PROFILE=plain", content)
        self.assertIn("AIDEV_LANGUAGE=none", content)
        self.assertIn("AIDEV_DEFAULT_BRANCH=main", content)

    def test_project_env_records_the_detected_service_knobs(self) -> None:
        """The knobs file carries the service options that were detected."""

        content = project_env_content(
            self.context(
                options={
                    "app_service": "api",
                    "app_port": "3000",
                    "app_alias": "my-app",
                    "pgdatabase": "appdb",
                }
            )
        )

        self.assertIn("AIDEV_APP_SERVICE=api", content)
        self.assertIn("AIDEV_APP_PORT=3000", content)
        self.assertIn("AIDEV_APP_ALIAS=my-app", content)
        self.assertIn("AIDEV_PGDATABASE=appdb", content)

    def test_project_env_records_the_quality_gate_knobs_of_a_gated_language(self) -> None:
        """A language with gates gets the ub-mode knobs in the knobs file."""

        content = project_env_content(self.context(language="nestjs-typescript"))

        self.assertIn("UB_CRAP_MAX=10", content)
        self.assertIn("UB_DRY_MIN=0.8", content)
        self.assertIn("UB_MUTATE_MAX_WORKERS=4", content)
        self.assertIn("UB_SRC=src", content)

    def test_project_env_without_gates_has_no_gate_knobs(self) -> None:
        """A language without gates gets no ub-mode knobs."""

        content = project_env_content(self.context(language="none"))

        self.assertNotIn("UB_CRAP_MAX", content)

    def test_version_descriptor_names_the_toolkit(self) -> None:
        """The runtime descriptor records the version, the commit and the toolkit."""

        descriptor = version_descriptor(self.context())

        self.assertIn("version=1.4.0", descriptor)
        self.assertIn("commit=", descriptor)
        self.assertIn(f"toolkit={ROOT}", descriptor)

    def test_runtime_artifacts_carry_the_runtime_owner(self) -> None:
        """Every copied runtime file is owned by the runtime."""

        artifacts = runtime_artifacts(self.context())

        self.assertTrue(artifacts)
        self.assertTrue(all(artifact.owner == "runtime" for artifact in artifacts))
        self.assertTrue(all(artifact.path.startswith("ai-dev/") for artifact in artifacts))

    def test_component_enabled_matches_the_selected_components(self) -> None:
        """A component that needs a missing selection is not installed."""

        context = self.context()

        self.assertTrue(component_enabled({"always": True}, context))
        self.assertTrue(component_enabled({"components": ["rules"]}, context))
        self.assertFalse(component_enabled({"components": ["vector"]}, context))
        self.assertFalse(component_enabled({"profiles": ["compose-app"]}, context))
        self.assertFalse(component_enabled({"languages": ["python"]}, context))
        self.assertFalse(
            component_enabled({"options": {"missing": "yes"}}, context)
        )

    def test_state_home_follows_the_configured_machine_state(self) -> None:
        """The state home is the configured folder or the runtime default."""

        self.assertEqual(
            state_home(self.context(options={"state_home": "/tmp/state"})),
            Path("/tmp/state"),
        )
        self.assertEqual(
            state_home(self.context()),
            self.project_root / "ai-dev" / "local-dev",
        )

    def test_environment_state_points_at_the_project_runtime(self) -> None:
        """The environment variables name the project runtime and its state."""

        state = environment_state(self.context())

        self.assertEqual(state["AIDEV_HOME"], str(self.project_root / "ai-dev"))
        self.assertEqual(
            state["AIDEV_STATE_HOME"],
            str(self.project_root / "ai-dev" / "local-dev"),
        )


if __name__ == "__main__":
    unittest.main()
