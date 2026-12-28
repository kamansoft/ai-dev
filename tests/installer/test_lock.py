"""Tests for the installation lock schema and its validation."""

import json
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "dev-tools" / "installer"))

from aidev_installer.lock import (
    InstallLock,
    LockEntry,
    LockError,
    LockStore,
    lock_from_dict,
)


def valid_lock_data() -> dict:
    """Return a lock document that matches the master-plan schema."""

    return {
        "schema": 1,
        "toolkit": {"version": "1.4.0", "commit": "5b1c2da"},
        "profile": "plain",
        "language": "none",
        "gitignore": "no",
        "tools": ["copilot"],
        "components": ["rules"],
        "artifacts": [
            {
                "path": "AGENTS.md",
                "kind": "region",
                "region": "rules",
                "owners": ["copilot"],
                "sha256": "a" * 64,
            }
        ],
    }


class LockSchemaTest(unittest.TestCase):
    """Exercise the lock validation rules."""

    def test_valid_document_is_accepted(self) -> None:
        """A document that matches the schema builds a lock."""

        lock = lock_from_dict(valid_lock_data())

        self.assertEqual(lock.toolkit_version, "1.4.0")
        self.assertEqual(lock.tools, ("copilot",))
        self.assertEqual(lock.artifacts[0].region, "rules")

    def test_a_non_object_document_is_rejected(self) -> None:
        """A lock that is not an object is rejected."""

        with self.assertRaises(LockError):
            lock_from_dict([])

    def test_unknown_fields_are_rejected(self) -> None:
        """A lock with an extra field is rejected."""

        data = valid_lock_data()
        data["extra"] = True

        with self.assertRaises(LockError):
            lock_from_dict(data)

    def test_an_unsupported_schema_is_rejected(self) -> None:
        """A lock from a future schema is rejected."""

        data = valid_lock_data()
        data["schema"] = 2

        with self.assertRaises(LockError):
            lock_from_dict(data)

    def test_a_broken_toolkit_block_is_rejected(self) -> None:
        """A lock without the toolkit version and commit is rejected."""

        data = valid_lock_data()
        data["toolkit"] = {"version": "1.4.0"}

        with self.assertRaises(LockError):
            lock_from_dict(data)

    def test_artifacts_must_be_a_list(self) -> None:
        """A lock whose artifacts are not a list is rejected."""

        data = valid_lock_data()
        data["artifacts"] = {}

        with self.assertRaises(LockError):
            lock_from_dict(data)

    def test_an_unknown_gitignore_mode_is_rejected(self) -> None:
        """A lock with an unknown gitignore mode is rejected."""

        data = valid_lock_data()
        data["gitignore"] = "sometimes"

        with self.assertRaises(LockError):
            lock_from_dict(data)

    def test_a_non_string_field_is_rejected(self) -> None:
        """A lock whose profile is not a string is rejected."""

        data = valid_lock_data()
        data["profile"] = 7

        with self.assertRaises(LockError):
            lock_from_dict(data)

    def test_a_tool_list_with_other_types_is_rejected(self) -> None:
        """A lock whose tools are not strings is rejected."""

        data = valid_lock_data()
        data["tools"] = ["copilot", 3]

        with self.assertRaises(LockError):
            lock_from_dict(data)

    def test_an_artifact_that_is_not_an_object_is_rejected(self) -> None:
        """An artifact entry that is not an object is rejected."""

        data = valid_lock_data()
        data["artifacts"] = ["AGENTS.md"]

        with self.assertRaises(LockError):
            lock_from_dict(data)

    def test_an_unknown_artifact_kind_is_rejected(self) -> None:
        """An artifact with an unknown kind is rejected."""

        data = valid_lock_data()
        data["artifacts"][0]["kind"] = "symlink"

        with self.assertRaises(LockError):
            lock_from_dict(data)

    def test_an_artifact_with_wrong_fields_is_rejected(self) -> None:
        """An artifact with fields of another kind is rejected."""

        data = valid_lock_data()
        del data["artifacts"][0]["region"]

        with self.assertRaises(LockError):
            lock_from_dict(data)

    def test_an_artifact_without_owners_is_rejected(self) -> None:
        """An artifact without an owner is rejected."""

        data = valid_lock_data()
        data["artifacts"][0]["owners"] = []

        with self.assertRaises(LockError):
            lock_from_dict(data)

    def test_an_artifact_with_a_broken_digest_is_rejected(self) -> None:
        """An artifact whose digest is not a SHA-256 is rejected."""

        data = valid_lock_data()
        data["artifacts"][0]["sha256"] = "abc"

        with self.assertRaises(LockError):
            lock_from_dict(data)

    def test_a_json_artifact_without_keys_is_rejected(self) -> None:
        """A JSON artifact without owned keys is rejected."""

        data = valid_lock_data()
        data["artifacts"][0] = {
            "path": ".mcp.json",
            "kind": "json",
            "keys": [],
            "owners": ["copilot"],
            "sha256": "a" * 64,
        }

        with self.assertRaises(LockError):
            lock_from_dict(data)

    def test_a_corrupt_lock_file_is_reported(self) -> None:
        """A lock file that is not JSON is reported as a lock error."""

        root = self.project()
        path = root / "ai-dev" / "install.lock.json"
        path.parent.mkdir(parents=True)
        path.write_text("{not json", encoding="utf-8")

        with self.assertRaises(LockError):
            LockStore(root).load()

    def test_a_missing_lock_file_is_not_an_error(self) -> None:
        """A project without a lock has no installation."""

        self.assertIsNone(LockStore(self.project()).load())

    def project(self) -> Path:
        """Return a temporary project directory."""

        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        return Path(directory.name)


class LockAllowTrackTest(unittest.TestCase):
    """Exercise the allow_track field on InstallLock."""

    def test_allow_track_round_trips_empty_default(self) -> None:
        """A lock without allow_track deserializes to an empty tuple."""

        data = valid_lock_data()
        lock = lock_from_dict(data)
        self.assertEqual(lock.allow_track, ())

    def test_allow_track_round_trips_non_empty(self) -> None:
        """allow_track serializes and deserializes as a list of strings."""

        data = valid_lock_data()
        data["allow_track"] = [".claude/agents/", ".kilo/"]
        lock = lock_from_dict(data)
        self.assertEqual(lock.allow_track, (".claude/agents/", ".kilo/"))

        serialized = LockStore(Path("/tmp")).to_dict(lock)
        self.assertEqual(serialized["allow_track"], [".claude/agents/", ".kilo/"])

    def test_allow_track_absent_field_defaults_to_empty(self) -> None:
        """allow_track absent from JSON defaults to empty tuple."""

        data = valid_lock_data()
        lock = lock_from_dict(data)
        self.assertEqual(lock.allow_track, ())

    def test_allow_track_absolute_path_is_rejected(self) -> None:
        """An absolute path in allow_track raises LockError."""

        data = valid_lock_data()
        data["allow_track"] = ["/etc/passwd"]

        with self.assertRaises(LockError):
            lock_from_dict(data)

    def test_allow_track_dotdot_path_is_rejected(self) -> None:
        """A path with .. in allow_track raises LockError."""

        data = valid_lock_data()
        data["allow_track"] = ["../etc/passwd"]

        with self.assertRaises(LockError):
            lock_from_dict(data)

    def test_allow_track_empty_string_is_rejected(self) -> None:
        """An empty string in allow_track raises LockError."""

        data = valid_lock_data()
        data["allow_track"] = [""]

        with self.assertRaises(LockError):
            lock_from_dict(data)


if __name__ == "__main__":
    unittest.main()
