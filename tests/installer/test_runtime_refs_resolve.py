"""Tests that every runtime reference resolves inside the copied runtime."""

import json
import re
import unittest
from pathlib import Path

from aidev_installer.runtime import RUNTIME_ROOT, load_runtime_model

ROOT = Path(__file__).resolve().parents[2]
TOOLKIT_ROOT = ROOT
REFERENCE_PATTERN = re.compile(r"ai-dev/[A-Za-z0-9_./<>${}-]+")
REFERENCE_EXCEPTIONS = {
    "ai-dev/AGENTS.md": "the shared project-root AGENTS.md is rendered, not copied",
    "ai-dev/projects-dev-notes": "the installer creates the project-local notes folder",
    "ai-dev/registry": "the ports registry stays in the machine state home",
    "ai-dev/config/ai-dev.local.env": "project-owned local configuration",
    "ai-dev/config/guards.conf": "the copied guard policy lives under ai-dev/config",
    "ai-dev/docs": "toolkit documentation is not runtime",
    "ai-dev/examples": "toolkit examples are not runtime",
    "ai-dev/README.md": "the installer writes the runtime README",
    "ai-dev/dev-tools/data/env/data.env": "class A secret generated at run time, never copied",
    "ai-dev/dev-tools/core/bin/install.sh": "known gap G7: the installer replaces install.sh",
}
HOOK_RELOCATIONS = {
    "ai-dev/dev-tools/core/hooks/aidev-guards.py": f"{RUNTIME_ROOT}/hooks/aidev-guards.py",
    "ai-dev/dev-tools/core/hooks/aidev-planner-guard.py": f"{RUNTIME_ROOT}/hooks/aidev-planner-guard.py",
    "ai-dev/dev-tools/core/hooks/aidev_guard_io.py": f"{RUNTIME_ROOT}/hooks/aidev_guard_io.py",
}


def runtime_paths() -> set[str]:
    """Return every path the runtime model can copy into a project."""

    model = load_runtime_model(TOOLKIT_ROOT)
    paths: set[str] = set()
    for spec in model.components.values():
        for entry in spec.get("files", ()):
            paths.add(f"{RUNTIME_ROOT}/{entry['source']}")
        for tree in spec.get("trees", ()):
            source_dir = TOOLKIT_ROOT / tree
            for source in source_dir.rglob("*"):
                if source.is_file():
                    relative = source.relative_to(source_dir).as_posix()
                    paths.add(f"{RUNTIME_ROOT}/{tree}/{relative}")
    for entry in model.hooks:
        paths.add(f"{RUNTIME_ROOT}/hooks/{Path(entry['source']).name}")
    for entry in model.config:
        paths.add(f"{RUNTIME_ROOT}/config/{Path(entry['source']).name}")
    for entry in model.project_owned:
        paths.add(entry["path"])
    return paths


def references() -> dict[str, list[str]]:
    """Return every runtime reference in the canonical kit, with its sources."""

    found: dict[str, list[str]] = {}
    for path in sorted((TOOLKIT_ROOT / "agent-kit").rglob("*.md")):
        text = path.read_text(encoding="utf-8")
        for match in REFERENCE_PATTERN.findall(text):
            reference = match.rstrip(".,;:)")
            found.setdefault(reference, []).append(str(path.relative_to(TOOLKIT_ROOT)))
    return found


def resolves(reference: str, copied: set[str]) -> bool:
    """Return whether a reference points at a copied path, folder or pattern."""

    if reference in copied:
        return True
    if reference.endswith("/"):
        return any(path.startswith(reference) for path in copied)
    if "<" in reference:
        prefix = reference.split("<", 1)[0]
        return any(path.startswith(prefix) for path in copied)
    return False


class RuntimeReferenceTest(unittest.TestCase):
    def test_runtime_model_sources_exist_in_the_toolkit(self):
        model = load_runtime_model(TOOLKIT_ROOT)
        for spec in model.components.values():
            for entry in spec.get("files", ()):
                with self.subTest(source=entry["source"]):
                    self.assertTrue((TOOLKIT_ROOT / entry["source"]).is_file())
            for tree in spec.get("trees", ()):
                with self.subTest(tree=tree):
                    self.assertTrue((TOOLKIT_ROOT / tree).is_dir())
        for entry in model.hooks + model.config:
            with self.subTest(source=entry["source"]):
                self.assertTrue((TOOLKIT_ROOT / entry["source"]).is_file())

    def test_every_runtime_reference_resolves_to_a_copied_path(self):
        copied = runtime_paths()
        unresolved: list[str] = []
        for reference, sources in references().items():
            if reference in HOOK_RELOCATIONS:
                self.assertIn(HOOK_RELOCATIONS[reference], copied)
                continue
            if any(reference == exception or reference.startswith(exception) for exception in REFERENCE_EXCEPTIONS):
                continue
            if resolves(reference, copied):
                continue
            unresolved.append(f"{reference} ({sources[0]})")
        self.assertEqual(unresolved, [])

    def test_excluded_state_and_secrets_are_not_copied(self):
        model = load_runtime_model(TOOLKIT_ROOT)
        copied = runtime_paths()
        for excluded in model.excluded:
            with self.subTest(excluded=excluded):
                self.assertFalse(
                    any(path.startswith(f"{RUNTIME_ROOT}/{excluded}") for path in copied),
                    f"{excluded} must stay out of the runtime copy set",
                )

    def test_state_and_backup_folders_are_always_excluded(self):
        model = load_runtime_model(TOOLKIT_ROOT)
        self.assertEqual(model.state.get("env"), "AIDEV_STATE_HOME")
        self.assertEqual(model.state.get("git"), "exclude")
        self.assertIn(f"{RUNTIME_ROOT}/local-dev", model.state.get("paths", ()))
        self.assertIn(f"{RUNTIME_ROOT}/backups", model.state.get("paths", ()))

    def test_project_owned_configuration_is_created_empty(self):
        model = load_runtime_model(TOOLKIT_ROOT)
        owned = {entry["path"]: entry for entry in model.project_owned}
        self.assertIn(f"{RUNTIME_ROOT}/config/guards.local.conf", owned)
        self.assertIn(f"{RUNTIME_ROOT}/config/ai-dev.local.env", owned)
        for path, entry in owned.items():
            with self.subTest(path=path):
                self.assertEqual(entry.get("content", ""), "")

    def test_runtime_model_declares_the_machine_prerequisites(self):
        model = load_runtime_model(TOOLKIT_ROOT)
        self.assertIn("docker", model.machine_prerequisites)
        self.assertTrue(
            any(item.startswith("aidev-workbench") for item in model.machine_prerequisites)
        )

    def test_runtime_model_is_valid_json_with_a_schema_version(self):
        data = json.loads((TOOLKIT_ROOT / "agent-kit/model/runtime.json").read_text(encoding="utf-8"))
        self.assertEqual(data.get("schema_version"), 1)


if __name__ == "__main__":
    unittest.main()
