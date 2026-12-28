import hashlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "dev-tools" / "installer"))

from aidev_installer.executor import Executor, JsoncRewriteRefused
from aidev_installer.lock import InstallLock, LockEntry, LockStore
from aidev_installer.plan import (
    FileArtifact,
    JsonKeysArtifact,
    PlanConflict,
    PlanMetadata,
    Planner,
    RegionArtifact,
)


class StubStrategy:
    def __init__(self, strategy_id, artifacts):
        self.id = strategy_id
        self._artifacts = artifacts

    def plan(self, context):
        return list(self._artifacts)


class PlannerExecutorTest(unittest.TestCase):
    def setUp(self):
        self._temporary = tempfile.TemporaryDirectory()
        self.root = Path(self._temporary.name)
        self.metadata = PlanMetadata(
            toolkit_version="1.4.0",
            toolkit_commit="5b1c2da",
            profile="compose-app",
            language="nestjs-typescript",
            gitignore="no",
            tools=("kilo", "opencode"),
            components=("agents", "mcp", "rules"),
        )

    def tearDown(self):
        self._temporary.cleanup()

    def plan(self, artifacts, metadata=None):
        return Planner().plan_artifacts(artifacts, metadata or self.metadata)

    def file_plan(self, path, content, owner="kilo", mode=0o644, metadata=None):
        return self.plan(
            [FileArtifact(path=path, content=content, mode=mode, owner=owner)],
            metadata,
        )

    def apply(self, plan, **kwargs):
        return Executor(self.root).execute(plan, mode="apply", **kwargs)

    def actions(self, result):
        return [change.action for change in result.changes]

    def test_planner_merges_identical_files_and_retains_every_owner(self):
        artifacts = [
            FileArtifact(path="AGENTS.md", content=b"same\n", owner="kilo"),
            FileArtifact(path="AGENTS.md", content=b"same\n", owner="opencode"),
        ]

        plan = self.plan(artifacts)

        self.assertEqual(len(plan.files), 1)
        self.assertEqual(plan.files[0].owners, ("kilo", "opencode"))
        self.assertEqual(plan.files[0].content, b"same\n")

    def test_planner_collect_uses_strategy_ids_and_context_metadata(self):
        context = SimpleNamespace(
            toolkit_version="1.4.0+5b1c2da",
            profile="plain",
            language="none",
            gitignore="local",
            components=frozenset({"rules"}),
        )
        strategies = [
            StubStrategy(
                "kilo",
                [FileArtifact(path="AGENTS.md", content=b"same\n", owner="kilo")],
            ),
            StubStrategy(
                "opencode",
                [FileArtifact(path="AGENTS.md", content=b"same\n", owner="opencode")],
            ),
        ]

        plan = Planner().collect(strategies, context)

        self.assertEqual(plan.files[0].owners, ("kilo", "opencode"))
        self.assertEqual(plan.metadata.tools, ("kilo", "opencode"))
        self.assertEqual(plan.metadata.toolkit_commit, "5b1c2da")
        self.assertEqual(plan.metadata.gitignore, "local")

    def test_planner_rejects_divergent_whole_file_content_with_both_owners(self):
        artifacts = [
            FileArtifact(path="AGENTS.md", content=b"one\n", owner="kilo"),
            FileArtifact(path="AGENTS.md", content=b"two\n", owner="opencode"),
        ]

        with self.assertRaises(PlanConflict) as caught:
            self.plan(artifacts)

        self.assertEqual(caught.exception.path, "AGENTS.md")
        self.assertEqual(caught.exception.owners, ("kilo", "opencode"))
        self.assertIn("kilo", str(caught.exception))
        self.assertIn("opencode", str(caught.exception))

    def test_planner_allows_disjoint_regions_and_json_keys(self):
        artifacts = [
            RegionArtifact(
                path="shared.txt",
                region="rules",
                content="managed rules\n",
                comment="html",
                owner="kilo",
            ),
            RegionArtifact(
                path="shared.txt",
                region="hooks",
                content="managed hooks\n",
                comment="html",
                owner="opencode",
            ),
            JsonKeysArtifact(
                path="shared.txt",
                keys={"/mcp/aidev-qdrant": {"command": "qdrant"}},
                format="json",
                owner="kilo",
            ),
            JsonKeysArtifact(
                path="shared.txt",
                keys={"/mcp/aidev-aperio": {"command": "aperio"}},
                format="json",
                owner="opencode",
            ),
        ]

        plan = self.plan(artifacts)

        self.assertEqual(len(plan.regions), 2)
        self.assertEqual(len(plan.json_keys), 1)
        self.assertEqual(
            set(plan.json_keys[0].keys),
            {"/mcp/aidev-qdrant", "/mcp/aidev-aperio"},
        )

    def test_lock_schema_and_hashes_match_the_master_plan(self):
        plan = self.plan(
            [
                FileArtifact(path="owned.txt", content=b"owned\n", owner="kilo"),
                RegionArtifact(
                    path="shared.txt",
                    region="rules",
                    content="rules\n",
                    comment="html",
                    owner="opencode",
                ),
                JsonKeysArtifact(
                    path="config.json",
                    keys={"/mcp/aidev-qdrant": {"command": "qdrant"}},
                    format="json",
                    owner="kilo",
                ),
            ]
        )

        result = self.apply(plan)

        self.assertEqual(result.exit_code, 0)
        lock = json.loads((self.root / "ai-dev" / "install.lock.json").read_text())
        self.assertEqual(
            set(lock),
            {
                "schema",
                "toolkit",
                "profile",
                "language",
                "gitignore",
                "track_notes",
                "track_ai_dev",
                "allow_track",
                "tools",
                "components",
                "artifacts",
            },
        )
        self.assertEqual(lock["schema"], 1)
        self.assertEqual(
            lock["toolkit"], {"version": "1.4.0", "commit": "5b1c2da"}
        )
        by_kind = {entry["kind"]: entry for entry in lock["artifacts"]}
        self.assertEqual(
            set(by_kind["file"]),
            {"path", "kind", "owners", "sha256"},
        )
        self.assertEqual(
            set(by_kind["region"]),
            {"path", "kind", "region", "owners", "sha256"},
        )
        self.assertEqual(
            set(by_kind["json"]),
            {"path", "kind", "keys", "owners", "sha256"},
        )
        self.assertEqual(
            by_kind["file"]["sha256"],
            hashlib.sha256(b"owned\n").hexdigest(),
        )
        self.assertEqual(
            by_kind["region"]["sha256"],
            hashlib.sha256(b"rules").hexdigest(),
        )
        canonical = json.dumps(
            {"/mcp/aidev-qdrant": {"command": "qdrant"}},
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        ).encode()
        self.assertEqual(by_kind["json"]["sha256"], hashlib.sha256(canonical).hexdigest())

    def test_dry_run_and_plan_write_nothing(self):
        plan = self.file_plan("owned.txt", b"owned\n")
        before = self.snapshot(self.root)

        dry_run = Executor(self.root).execute(plan, mode="dry-run")
        planned = Executor(self.root).execute(plan, mode="plan")

        self.assertEqual(self.snapshot(self.root), before)
        self.assertNotEqual(dry_run.changes, ())
        self.assertNotEqual(planned.changes, ())

    def test_apply_is_idempotent_and_rewrites_no_unchanged_lock(self):
        plan = self.file_plan("owned.txt", b"owned\n")

        first = self.apply(plan)
        lock_path = self.root / "ai-dev" / "install.lock.json"
        first_lock_mtime = lock_path.stat().st_mtime_ns
        second = self.apply(plan)

        self.assertEqual(first.exit_code, 0)
        self.assertEqual(first.changed_count, 1)
        self.assertEqual(second.exit_code, 0)
        self.assertEqual(second.changed_count, 0)
        self.assertEqual(lock_path.stat().st_mtime_ns, first_lock_mtime)

    def test_equal_disk_and_new_lock_content_is_unchanged(self):
        plan = self.file_plan("owned.txt", b"same\n")
        self.apply(plan)

        result = self.apply(plan)

        self.assertEqual(result.changed_count, 0)
        self.assertEqual(self.actions(result), [])

    def test_unchanged_disk_and_changed_new_content_overwrites_with_backup(self):
        old_plan = self.file_plan("owned.txt", b"old\n")
        self.apply(old_plan)
        new_plan = self.file_plan("owned.txt", b"new\n")

        result = self.apply(new_plan)

        self.assertEqual(result.exit_code, 0)
        self.assertEqual(self.actions(result), ["updated"])
        self.assertEqual((self.root / "owned.txt").read_bytes(), b"new\n")
        backups = list((self.root / "ai-dev" / "backups").rglob("owned.txt"))
        self.assertEqual(len(backups), 1)
        self.assertEqual(backups[0].read_bytes(), b"old\n")

    def test_user_modified_disk_and_unchanged_new_content_is_kept(self):
        old_plan = self.file_plan("owned.txt", b"old\n")
        self.apply(old_plan)
        (self.root / "owned.txt").write_bytes(b"user\n")

        result = self.apply(old_plan)

        self.assertEqual(result.exit_code, 0)
        self.assertEqual(self.actions(result), ["local-modified"])
        self.assertEqual((self.root / "owned.txt").read_bytes(), b"user\n")

    def test_user_modified_disk_and_changed_new_content_conflicts_with_sidecar(self):
        old_plan = self.file_plan("owned.txt", b"old\n")
        self.apply(old_plan)
        (self.root / "owned.txt").write_bytes(b"user\n")
        lock_before = (self.root / "ai-dev" / "install.lock.json").read_bytes()
        new_plan = self.file_plan("owned.txt", b"new\n")

        result = self.apply(new_plan)

        self.assertEqual(result.exit_code, 1)
        self.assertEqual(self.actions(result), ["conflict"])
        self.assertEqual((self.root / "owned.txt").read_bytes(), b"user\n")
        self.assertEqual(
            (self.root / "owned.txt.ai-dev-new").read_bytes(), b"new\n"
        )
        self.assertEqual(
            (self.root / "ai-dev" / "install.lock.json").read_bytes(),
            lock_before,
        )

    def test_theirs_forces_the_toolkit_version_and_keeps_a_backup(self):
        old_plan = self.file_plan("owned.txt", b"old\n")
        self.apply(old_plan)
        (self.root / "owned.txt").write_bytes(b"user\n")
        new_plan = self.file_plan("owned.txt", b"new\n")

        result = self.apply(new_plan, theirs=True)

        self.assertEqual(result.exit_code, 0)
        self.assertEqual(self.actions(result), ["updated"])
        self.assertEqual((self.root / "owned.txt").read_bytes(), b"new\n")
        backups = list((self.root / "ai-dev" / "backups").rglob("owned.txt"))
        self.assertEqual(len(backups), 1)
        self.assertEqual(backups[0].read_bytes(), b"user\n")

    def test_missing_owned_file_is_restored_unless_keep_deleted_is_set(self):
        old_plan = self.file_plan("owned.txt", b"old\n")
        self.apply(old_plan)
        (self.root / "owned.txt").unlink()

        restored = self.apply(old_plan)
        self.assertEqual(self.actions(restored), ["restored"])
        self.assertEqual((self.root / "owned.txt").read_bytes(), b"old\n")

        (self.root / "owned.txt").unlink()
        kept = self.apply(old_plan, keep_deleted=True)
        self.assertEqual(self.actions(kept), ["kept-deleted"])
        self.assertFalse((self.root / "owned.txt").exists())

    def test_old_lock_artifact_absent_from_new_plan_is_removed_when_unmodified(self):
        old_plan = self.file_plan("old.txt", b"old\n")
        self.apply(old_plan)
        new_plan = self.file_plan("new.txt", b"new\n")

        result = self.apply(new_plan)

        self.assertEqual(result.exit_code, 0)
        self.assertIn("removed", self.actions(result))
        self.assertFalse((self.root / "old.txt").exists())
        self.assertTrue((self.root / "new.txt").exists())

    def test_old_lock_artifact_absent_from_new_plan_keeps_modified_file(self):
        old_plan = self.file_plan("old.txt", b"old\n")
        self.apply(old_plan)
        (self.root / "old.txt").write_bytes(b"user\n")
        new_plan = self.file_plan("new.txt", b"new\n")

        result = self.apply(new_plan)

        self.assertIn("orphan-modified", self.actions(result))
        self.assertEqual((self.root / "old.txt").read_bytes(), b"user\n")

    def test_update_removes_unmodified_old_regions_and_json_keys(self):
        shared = self.root / "shared.md"
        shared.write_text("before\nafter\n")
        config = self.root / "config.json"
        config.write_text('{"user": true}\n')
        old_plan = self.plan(
            [
                RegionArtifact(
                    path="shared.md",
                    region="rules",
                    content="managed\n",
                    comment="html",
                    owner="kilo",
                ),
                JsonKeysArtifact(
                    path="config.json",
                    keys={"/mcp/aidev-qdrant": {"command": "qdrant"}},
                    format="json",
                    owner="kilo",
                ),
            ]
        )
        self.apply(old_plan)

        result = self.apply(self.plan([]))

        self.assertEqual(result.exit_code, 0)
        self.assertNotIn("managed", shared.read_text())
        self.assertEqual(json.loads(config.read_text()), {"user": True})

    def test_pre_existing_non_owned_file_requires_approval_and_force_backs_it_up(self):
        path = self.root / "existing.txt"
        path.write_bytes(b"existing\n")
        plan = self.file_plan("existing.txt", b"managed\n")

        refused = self.apply(plan)
        self.assertEqual(refused.exit_code, 1)
        self.assertEqual(self.actions(refused), ["approval-required"])
        self.assertEqual(path.read_bytes(), b"existing\n")

        approved = self.apply(plan, approved=True)
        self.assertEqual(approved.exit_code, 0)
        self.assertEqual(path.read_bytes(), b"managed\n")
        backups = list((self.root / "ai-dev" / "backups").rglob("existing.txt"))
        self.assertEqual(len(backups), 1)
        self.assertEqual(backups[0].read_bytes(), b"existing\n")

    def test_region_merge_preserves_unrelated_text(self):
        path = self.root / "AGENTS.md"
        path.write_text("before\nafter\n")
        plan = self.plan(
            [
                RegionArtifact(
                    path="AGENTS.md",
                    region="rules",
                    content="managed\n",
                    comment="html",
                    owner="kilo",
                )
            ]
        )

        result = self.apply(plan)

        self.assertEqual(result.exit_code, 0)
        text = path.read_text()
        self.assertIn("before", text)
        self.assertIn("after", text)
        self.assertIn("managed", text)
        self.assertEqual(text.count("ai-dev:rules"), 2)

    def test_json_merge_preserves_unrelated_keys(self):
        path = self.root / "config.json"
        path.write_text('{"user": {"keep": true}, "mcp": {"other": 1}}\n')
        plan = self.plan(
            [
                JsonKeysArtifact(
                    path="config.json",
                    keys={"/mcp/aidev-qdrant": {"command": "qdrant"}},
                    format="json",
                    owner="kilo",
                )
            ]
        )

        result = self.apply(plan)

        self.assertEqual(result.exit_code, 0)
        data = json.loads(path.read_text())
        self.assertEqual(data["user"], {"keep": True})
        self.assertEqual(data["mcp"]["other"], 1)
        self.assertEqual(data["mcp"]["aidev-qdrant"], {"command": "qdrant"})

    def test_jsonc_with_comments_refuses_rewrite_unless_explicitly_enabled(self):
        path = self.root / "kilo.jsonc"
        original = '{\n  // user comment\n  "user": true,\n}\n'
        path.write_text(original)
        plan = self.plan(
            [
                JsonKeysArtifact(
                    path="kilo.jsonc",
                    keys={"/mcp/aidev-qdrant": {"command": "qdrant"}},
                    format="jsonc",
                    owner="kilo",
                )
            ]
        )

        with self.assertRaises(JsoncRewriteRefused) as caught:
            self.apply(plan)

        self.assertIn("aidev-qdrant", str(caught.exception))
        self.assertIn("rewrite_jsonc=True", str(caught.exception))
        self.assertEqual(path.read_text(), original)

        result = self.apply(plan, rewrite_jsonc=True)
        self.assertEqual(result.exit_code, 0)
        data = json.loads(path.read_text())
        self.assertTrue(data["user"])
        self.assertIn("aidev-qdrant", data["mcp"])

    def test_check_reports_drift_without_writing(self):
        plan = self.file_plan("owned.txt", b"expected\n")
        (self.root / "owned.txt").write_bytes(b"actual\n")
        before = self.snapshot(self.root)

        result = Executor(self.root).execute(plan, mode="check")

        self.assertEqual(result.exit_code, 1)
        self.assertTrue(result.changes)
        self.assertEqual(self.snapshot(self.root), before)
        self.assertFalse((self.root / "ai-dev" / "install.lock.json").exists())

    def test_atomic_file_writes_use_os_replace(self):
        plan = self.file_plan("owned.txt", b"owned\n")
        real_replace = os.replace
        calls = []

        def record_replace(source, destination):
            calls.append((source, destination))
            return real_replace(source, destination)

        with patch("aidev_installer.backup.os.replace", side_effect=record_replace):
            result = self.apply(plan)

        self.assertEqual(result.exit_code, 0)
        self.assertTrue(calls)
        self.assertTrue(all(call[0] != call[1] for call in calls))

    def test_backup_directory_is_always_excluded_from_git(self):
        self.apply(self.file_plan("owned.txt", b"owned\n"))

        gitignore = (self.root / ".gitignore").read_text()
        self.assertIn("ai-dev/backups/", gitignore)

    def test_uninstall_keeps_modified_files_and_reports_orphans(self):
        plan = self.file_plan("owned.txt", b"owned\n")
        self.apply(plan)
        (self.root / "owned.txt").write_bytes(b"user\n")

        result = Executor(self.root).uninstall()

        self.assertIn("orphan-modified", self.actions(result))
        self.assertEqual((self.root / "owned.txt").read_bytes(), b"user\n")

    def test_uninstall_strips_owned_regions_and_json_keys(self):
        shared = self.root / "shared.md"
        shared.write_text("before\nafter\n")
        config = self.root / "config.json"
        config.write_text('{"user": true}\n')
        plan = self.plan(
            [
                RegionArtifact(
                    path="shared.md",
                    region="rules",
                    content="managed\n",
                    comment="html",
                    owner="kilo",
                ),
                JsonKeysArtifact(
                    path="config.json",
                    keys={"/mcp/aidev-qdrant": {"command": "qdrant"}},
                    format="json",
                    owner="kilo",
                ),
            ]
        )
        self.apply(plan)

        result = Executor(self.root).uninstall()

        self.assertEqual(result.exit_code, 0)
        self.assertNotIn("managed", shared.read_text())
        self.assertIn("before", shared.read_text())
        self.assertIn("after", shared.read_text())
        self.assertEqual(json.loads(config.read_text()), {"user": True})

    def test_tool_filter_removes_only_that_tools_ownership(self):
        shared = self.plan(
            [
                FileArtifact(path="shared.txt", content=b"same\n", owner="kilo"),
                FileArtifact(path="shared.txt", content=b"same\n", owner="opencode"),
            ]
        )
        self.apply(shared)

        result = Executor(self.root).uninstall(tool="kilo")
        lock = LockStore(self.root).load()

        self.assertEqual(result.exit_code, 0)
        self.assertTrue((self.root / "shared.txt").exists())
        self.assertEqual(lock.artifacts[0].owners, ("opencode",))

    def test_region_conflict_writes_a_sidecar_and_keeps_the_file(self):
        path = self.root / "AGENTS.md"
        plan = self.plan(
            [
                RegionArtifact(
                    path="AGENTS.md",
                    region="rules",
                    content="rules text\n",
                    comment="html",
                    owner="kilo",
                )
            ]
        )
        self.apply(plan)
        path.write_text(path.read_text().replace("rules text", "user text"))
        new_plan = self.plan(
            [
                RegionArtifact(
                    path="AGENTS.md",
                    region="rules",
                    content="new rules text\n",
                    comment="html",
                    owner="kilo",
                )
            ]
        )

        result = self.apply(new_plan)

        self.assertEqual(result.exit_code, 1)
        self.assertEqual(self.actions(result), ["conflict"])
        self.assertIn("user text", path.read_text())
        self.assertIn("new rules text", (self.root / "AGENTS.md.ai-dev-new").read_text())

    def test_modified_region_is_kept_when_the_plan_drops_it(self):
        path = self.root / "AGENTS.md"
        plan = self.plan(
            [
                RegionArtifact(
                    path="AGENTS.md",
                    region="rules",
                    content="rules text\n",
                    comment="html",
                    owner="kilo",
                )
            ]
        )
        self.apply(plan)
        path.write_text(path.read_text().replace("rules text", "user text"))

        result = self.apply(self.plan([]))

        self.assertEqual(result.exit_code, 0)
        self.assertIn("orphan-modified", self.actions(result))
        self.assertIn("user text", path.read_text())

    def test_json_conflict_writes_a_sidecar_and_keeps_the_file(self):
        path = self.root / "config.json"
        plan = self.plan(
            [
                JsonKeysArtifact(
                    path="config.json",
                    keys={"/mcp/aidev-qdrant": {"command": "qdrant"}},
                    format="json",
                    owner="kilo",
                )
            ]
        )
        self.apply(plan)
        path.write_text(json.dumps({"mcp": {"aidev-qdrant": {"command": "user"}}}))
        new_plan = self.plan(
            [
                JsonKeysArtifact(
                    path="config.json",
                    keys={"/mcp/aidev-qdrant": {"command": "qdrant-new"}},
                    format="json",
                    owner="kilo",
                )
            ]
        )

        result = self.apply(new_plan)

        self.assertEqual(result.exit_code, 1)
        self.assertEqual(self.actions(result), ["conflict"])
        self.assertIn("user", path.read_text())
        self.assertIn("qdrant-new", (self.root / "config.json.ai-dev-new").read_text())

    def test_deleted_json_keys_are_restored_on_the_next_run(self):
        path = self.root / "config.json"
        plan = self.plan(
            [
                JsonKeysArtifact(
                    path="config.json",
                    keys={"/mcp/aidev-qdrant": {"command": "qdrant"}},
                    format="json",
                    owner="kilo",
                )
            ]
        )
        self.apply(plan)
        path.write_text(json.dumps({"mcp": {}}))

        result = self.apply(plan)

        self.assertEqual(result.exit_code, 0)
        self.assertEqual(self.actions(result), ["updated"])
        self.assertIn("aidev-qdrant", json.loads(path.read_text())["mcp"])

    def test_deleted_json_keys_are_kept_when_keep_deleted_is_set(self):
        path = self.root / "config.json"
        plan = self.plan(
            [
                JsonKeysArtifact(
                    path="config.json",
                    keys={"/mcp/aidev-qdrant": {"command": "qdrant"}},
                    format="json",
                    owner="kilo",
                )
            ]
        )
        self.apply(plan)
        path.write_text(json.dumps({"mcp": {}}))

        result = self.apply(plan, keep_deleted=True)

        self.assertEqual(result.exit_code, 0)
        self.assertEqual(self.actions(result), ["kept-deleted"])
        self.assertEqual(json.loads(path.read_text()), {"mcp": {}})

    def test_a_region_dropped_from_a_file_is_removed(self):
        path = self.root / "shared.md"
        plan = self.plan(
            [
                RegionArtifact(
                    path="shared.md",
                    region="rules",
                    content="rules text\n",
                    comment="html",
                    owner="kilo",
                ),
                RegionArtifact(
                    path="shared.md",
                    region="hooks",
                    content="hooks text\n",
                    comment="html",
                    owner="kilo",
                ),
            ]
        )
        self.apply(plan)
        new_plan = self.plan(
            [
                RegionArtifact(
                    path="shared.md",
                    region="rules",
                    content="rules text\n",
                    comment="html",
                    owner="kilo",
                )
            ]
        )

        result = self.apply(new_plan)

        self.assertEqual(result.exit_code, 0)
        self.assertIn("removed", self.actions(result))
        text = path.read_text()
        self.assertIn("rules text", text)
        self.assertNotIn("hooks text", text)

    def test_lock_store_round_trips_the_exact_schema(self):
        lock = InstallLock(
            toolkit_version="1.4.0",
            toolkit_commit="5b1c2da",
            profile="plain",
            language="none",
            gitignore="no",
            tools=("kilo",),
            components=("rules",),
            artifacts=(
                LockEntry(
                    path="owned.txt",
                    kind="file",
                    owners=("kilo",),
                    sha256=hashlib.sha256(b"owned\n").hexdigest(),
                ),
            ),
        )
        store = LockStore(self.root)

        store.write(lock)
        loaded = store.load()

        self.assertEqual(loaded, lock)
        self.assertEqual(
            store.to_dict(lock),
            json.loads((self.root / "ai-dev" / "install.lock.json").read_text()),
        )

    def snapshot(self, root):
        snapshot = {}
        for path in sorted(root.rglob("*")):
            if path.is_file():
                snapshot[str(path.relative_to(root))] = path.read_bytes()
        return snapshot


if __name__ == "__main__":
    unittest.main()
