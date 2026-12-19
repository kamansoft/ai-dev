import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from aidev_installer.detect import detect_language, detect_profile


REPOSITORY_ROOT = Path(__file__).resolve().parents[2]


class DetectionParityTests(unittest.TestCase):
    def assert_parity(self, fixture: Path, expected: tuple[str, str]) -> None:
        environment = os.environ.copy()
        environment["AIDEV_HOME"] = str(REPOSITORY_ROOT)
        script = """
source "$1/dev-tools/core/bin/lib/profile.sh"
language=$(detect_language "$2")
profile=$(detect_profile "$2" "$language")
printf '%s %s\\n' "$language" "$profile"
"""
        result = subprocess.run(
            ["bash", "-c", script, "profile-helper", str(REPOSITORY_ROOT), str(fixture)],
            check=True,
            capture_output=True,
            text=True,
            env=environment,
        )
        bash_result = tuple(result.stdout.strip().split())

        python_result = (
            detect_language(fixture),
            detect_profile(fixture, detect_language(fixture)),
        )

        assert bash_result == expected, result.stderr
        assert python_result == bash_result

    def test_compose_app_nestjs_fixture(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            fixture = Path(temporary)
            (fixture / "nest-cli.json").write_text("{}\n", encoding="utf-8")
            (fixture / "docker-compose.yml").write_text(
                "services:\n  app:\n    build:\n", encoding="utf-8"
            )

            self.assert_parity(fixture, ("nestjs-typescript", "compose-app"))

    def test_compose_app_inline_build_fixture(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            fixture = Path(temporary)
            (fixture / "pyproject.toml").write_text("[project]\nname='sample'\n", encoding="utf-8")
            (fixture / "docker-compose.yaml").write_text(
                "services:\n  api:\n    build: .\n    ports:\n      - \"3000:3000\"\n",
                encoding="utf-8",
            )

            self.assert_parity(fixture, ("python", "compose-app"))

    def test_terraform_plain_fixture(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            fixture = Path(temporary)
            (fixture / "infra").mkdir()
            (fixture / "infra" / "main.tf").write_text("resource {}\n", encoding="utf-8")

            self.assert_parity(fixture, ("none", "terraform"))

    def test_typescript_library_fixture(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            fixture = Path(temporary)
            (fixture / "package.json").write_text(
                json.dumps({"main": "index.js", "scripts": {"build": "tsc"}}),
                encoding="utf-8",
            )

            self.assert_parity(fixture, ("typescript", "library"))

    def test_php_library_fixture(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            fixture = Path(temporary)
            (fixture / "composer.json").write_text(
                json.dumps({"type": "library"}), encoding="utf-8"
            )

            self.assert_parity(fixture, ("php", "library"))

    def test_node_typescript_fixture(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            fixture = Path(temporary)
            (fixture / "package.json").write_text(
                json.dumps({"scripts": {"build": "tsc", "start": "node index.js"}}),
                encoding="utf-8",
            )

            self.assert_parity(fixture, ("typescript", "node"))

    def test_python_application_fixture(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            fixture = Path(temporary)
            (fixture / "pyproject.toml").write_text("[project]\nname='sample'\n", encoding="utf-8")

            self.assert_parity(fixture, ("python", "python"))

    def test_php_application_fixture(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            fixture = Path(temporary)
            (fixture / "composer.json").write_text(
                json.dumps({"type": "project"}), encoding="utf-8"
            )

            self.assert_parity(fixture, ("php", "php"))

    def test_plain_fixture(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            fixture = Path(temporary)
            (fixture / "README.md").write_text("sample\n", encoding="utf-8")

            self.assert_parity(fixture, ("none", "plain"))


if __name__ == "__main__":
    unittest.main()
