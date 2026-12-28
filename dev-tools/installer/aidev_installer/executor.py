"""Compare, apply, verify, and uninstall installation plans."""

import difflib
import json
import stat
from copy import deepcopy
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

from .backup import BackupManager, atomic_write_bytes
from .lock import (
    InstallLock,
    LockEntry,
    LockStore,
    hash_bytes,
    hash_json,
)
from .plan import InstallPlan, PlanMetadata, PlannedFile, PlannedJsonKeys, PlannedRegion
from .render.jsonc import JsoncError, parse_jsonc, rewrite_jsonc as render_jsonc
from .render.regions import (
    REGION_END_TEMPLATE,
    REGION_START_TEMPLATE,
    render_region,
    strip_region,
)


class JsoncRewriteRefused(ValueError):
    """Raised when a JSONC rewrite would discard user comments."""

    def __init__(self, path: str, snippet: str) -> None:
        self.path = path
        self.snippet = snippet
        super().__init__(
            f"refusing to rewrite JSONC file {path!r} because it contains comments; "
            "pass rewrite_jsonc=True to allow replacing it with JSON. "
            f"Paste this managed snippet manually if needed:\n{snippet}"
        )


@dataclass(frozen=True)
class Change:
    """One user-visible installation decision."""

    path: str
    action: str
    detail: str = ""
    owners: tuple[str, ...] = ()


@dataclass(frozen=True)
class ExecutionResult:
    """The outcome of planning, checking, applying, or uninstalling."""

    changes: tuple[Change, ...] = ()
    exit_code: int = 0
    diffs: tuple[str, ...] = ()

    @property
    def changed_count(self) -> int:
        """Return the number of reported changes."""

        return len(self.changes)

    @property
    def findings(self) -> tuple[Change, ...]:
        """Return drift findings, using the same shape as changes."""

        return self.changes


@dataclass(frozen=True)
class _WriteOperation:
    path: str
    content: bytes
    mode: int | None
    backup: bool
    change: Change


@dataclass(frozen=True)
class _DeleteOperation:
    path: str
    change: Change


@dataclass(frozen=True)
class _ModeOperation:
    path: str
    mode: int
    change: Change


@dataclass
class _Evaluation:
    changes: list[Change]
    operations: list[_WriteOperation | _DeleteOperation | _ModeOperation]
    lock_entries: list[LockEntry]
    hard_conflict: bool = False
    skipped_files: set[str] = field(default_factory=set)
    skipped_regions: set[tuple[str, str]] = field(default_factory=set)
    skipped_json: set[tuple[str, str]] = field(default_factory=set)


@dataclass
class _JsonGroups:
    """How the owned JSON key groups of one file are classified."""

    update: list[LockEntry] = field(default_factory=list)
    local: list[LockEntry] = field(default_factory=list)
    covered: set[str] = field(default_factory=set)
    conflict: bool = False


class Executor:
    """Execute installation plans without writing outside a project root."""

    def __init__(self, project_root: Path) -> None:
        self.project_root = Path(project_root).resolve()
        self.lock_store = LockStore(self.project_root)
        self.backups = BackupManager(self.project_root)

    def execute(
        self,
        plan: InstallPlan,
        mode: str = "apply",
        *,
        old_lock: InstallLock | None = None,
        force: bool = False,
        approved: bool = False,
        theirs: bool = False,
        keep_deleted: bool = False,
        rewrite_jsonc: bool = False,
    ) -> ExecutionResult:
        """Execute a plan in dry-run, plan, check, or apply mode."""

        normalized_mode = mode.lower()
        if normalized_mode not in {"dry-run", "plan", "check", "apply"}:
            raise ValueError(f"unknown executor mode {mode!r}")
        current_lock = self.lock_store.load() if old_lock is None else old_lock
        evaluation = self._evaluate(
            plan,
            current_lock,
            approved=approved or force,
            theirs=theirs,
            keep_deleted=keep_deleted,
            rewrite_jsonc=rewrite_jsonc,
            raise_jsonc=normalized_mode == "apply",
        )
        if normalized_mode in {"dry-run", "plan"}:
            return self._report(evaluation, conflict_exit=True)
        if normalized_mode == "check":
            return self._report(evaluation, conflict_exit=False)
        if evaluation.hard_conflict:
            return self._apply_conflict(evaluation)
        return self._apply_plan(plan, evaluation, current_lock)

    def _report(self, evaluation: _Evaluation, *, conflict_exit: bool) -> ExecutionResult:
        exit_code = 1 if (evaluation.hard_conflict if conflict_exit else evaluation.changes) else 0
        return ExecutionResult(
            changes=tuple(evaluation.changes),
            exit_code=exit_code,
            diffs=self._diffs(evaluation.operations),
        )

    def _apply_conflict(self, evaluation: _Evaluation) -> ExecutionResult:
        self._ensure_backup_exclusion()
        sidecars = [
            operation
            for operation in evaluation.operations
            if isinstance(operation, _WriteOperation)
            and operation.path.endswith(".ai-dev-new")
        ]
        self._apply_operations(sidecars)
        return ExecutionResult(changes=tuple(evaluation.changes), exit_code=1)

    def _apply_plan(
        self,
        plan: InstallPlan,
        evaluation: _Evaluation,
        current_lock: InstallLock | None,
    ) -> ExecutionResult:
        self._ensure_backup_exclusion()
        self._apply_operations(evaluation.operations)
        new_lock = self._new_lock(plan.metadata, current_lock, evaluation.lock_entries)
        self._write_lock_if_changed(new_lock, current_lock)
        return ExecutionResult(changes=tuple(evaluation.changes), exit_code=0)

    def apply(
        self,
        plan: InstallPlan,
        **kwargs: Any,
    ) -> ExecutionResult:
        """Apply a plan and persist the resulting lock."""

        return self.execute(plan, mode="apply", **kwargs)

    def check(
        self,
        plan: InstallPlan,
        **kwargs: Any,
    ) -> ExecutionResult:
        """Compare a plan with the project without writing files."""

        return self.execute(plan, mode="check", **kwargs)

    def dry_run(
        self,
        plan: InstallPlan,
        **kwargs: Any,
    ) -> ExecutionResult:
        """Describe a plan without writing files."""

        return self.execute(plan, mode="dry-run", **kwargs)

    def uninstall(
        self,
        *,
        tool: str | None = None,
        rewrite_jsonc: bool = False,
    ) -> ExecutionResult:
        """Remove unlocked ownership and its unmodified artifacts."""

        lock = self.lock_store.load()
        if lock is None:
            return ExecutionResult()
        changes: list[Change] = []
        operations: list[_WriteOperation | _DeleteOperation | _ModeOperation] = []
        retained: list[LockEntry] = []
        for entry in lock.artifacts:
            owners = _remove_owner(entry.owners, tool)
            if owners == entry.owners:
                retained.append(entry)
                continue
            if owners:
                retained.append(replace(entry, owners=owners))
                changes.append(
                    Change(
                        path=entry.path,
                        action="ownership-updated",
                        detail=f"removed owner {tool!r}; retained {', '.join(owners)}",
                        owners=owners,
                    )
                )
                continue
            self._uninstall_entry(entry, changes, operations, rewrite_jsonc)
        new_lock = replace(
            lock,
            tools=tuple(name for name in lock.tools if name != tool),
            artifacts=tuple(retained),
        )
        self._apply_operations(operations)
        self._write_uninstall_lock(new_lock, lock)
        return ExecutionResult(changes=tuple(changes), exit_code=0)

    def _evaluate(
        self,
        plan: InstallPlan,
        old_lock: InstallLock | None,
        *,
        approved: bool,
        theirs: bool,
        keep_deleted: bool,
        rewrite_jsonc: bool,
        raise_jsonc: bool,
    ) -> _Evaluation:
        evaluation = _Evaluation(changes=[], operations=[], lock_entries=[])
        old_files = _old_file_entries(old_lock)
        old_regions = _old_region_entries(old_lock)
        old_json = _old_json_entries(old_lock)
        self._evaluate_files(
            plan,
            old_files,
            evaluation,
            approved=approved,
            theirs=theirs,
            keep_deleted=keep_deleted,
        )
        self._evaluate_regions(
            plan,
            old_regions,
            evaluation,
            approved=approved,
            theirs=theirs,
            keep_deleted=keep_deleted,
        )
        self._evaluate_json(
            plan,
            old_json,
            evaluation,
            theirs=theirs,
            keep_deleted=keep_deleted,
            rewrite_jsonc=rewrite_jsonc,
            raise_jsonc=raise_jsonc,
        )
        self._evaluate_stale_files(plan, old_files, evaluation)
        self._evaluate_stale_regions(plan, old_regions, evaluation)
        self._evaluate_stale_json(plan, old_json, evaluation, rewrite_jsonc, raise_jsonc)
        return evaluation

    def _evaluate_files(
        self,
        plan: InstallPlan,
        old_files: Mapping[str, LockEntry],
        evaluation: _Evaluation,
        *,
        approved: bool,
        theirs: bool,
        keep_deleted: bool,
    ) -> None:
        for planned in plan.files:
            self._evaluate_file(
                planned,
                old_files.get(planned.path),
                evaluation,
                approved=approved,
                theirs=theirs,
                keep_deleted=keep_deleted,
            )

    def _evaluate_file(
        self,
        planned: PlannedFile,
        old: LockEntry | None,
        evaluation: _Evaluation,
        *,
        approved: bool,
        theirs: bool,
        keep_deleted: bool,
    ) -> None:
        path = self._project_path(planned.path)
        desired_hash = hash_bytes(planned.content)
        if not path.exists():
            self._file_missing(planned, old, desired_hash, evaluation, keep_deleted)
            return
        current_hash = hash_bytes(path.read_bytes())
        if old is None:
            self._file_unowned(planned, current_hash, desired_hash, evaluation, approved)
            return
        self._file_owned(planned, old, current_hash, desired_hash, evaluation, theirs)

    def _file_missing(
        self,
        planned: PlannedFile,
        old: LockEntry | None,
        desired_hash: str,
        evaluation: _Evaluation,
        keep_deleted: bool,
    ) -> None:
        if old is not None and keep_deleted:
            evaluation.changes.append(
                Change(
                    planned.path,
                    "kept-deleted",
                    "artifact was deleted and keep_deleted is set",
                )
            )
            evaluation.skipped_files.add(planned.path)
            return
        action = "restored" if old else "created"
        evaluation.operations.append(
            _WriteOperation(
                planned.path,
                planned.content,
                planned.mode,
                False,
                Change(planned.path, action, owners=planned.owners),
            )
        )
        evaluation.changes.append(Change(planned.path, action, owners=planned.owners))
        evaluation.lock_entries.append(_file_lock_entry(planned, desired_hash))

    def _file_unowned(
        self,
        planned: PlannedFile,
        current_hash: str,
        desired_hash: str,
        evaluation: _Evaluation,
        approved: bool,
    ) -> None:
        if current_hash == desired_hash:
            evaluation.lock_entries.append(_file_lock_entry(planned, desired_hash))
            return
        if not approved:
            evaluation.changes.append(
                Change(
                    planned.path,
                    "approval-required",
                    "pre-existing non-owned file requires force or confirmed approval",
                    planned.owners,
                )
            )
            evaluation.hard_conflict = True
            return
        self._file_write(planned, evaluation)
        evaluation.lock_entries.append(_file_lock_entry(planned, desired_hash))

    def _file_owned(
        self,
        planned: PlannedFile,
        old: LockEntry,
        current_hash: str,
        desired_hash: str,
        evaluation: _Evaluation,
        theirs: bool,
    ) -> None:
        current_matches = current_hash == old.sha256
        new_matches = desired_hash == old.sha256
        if current_matches and not new_matches:
            self._file_write(planned, evaluation)
        elif not current_matches and new_matches:
            evaluation.changes.append(
                Change(
                    planned.path,
                    "local-modified",
                    "local content differs from the locked toolkit content",
                    planned.owners,
                )
            )
        elif not current_matches and not new_matches:
            self._file_conflict(planned, evaluation, theirs)
        self._file_mode(planned, evaluation, current_matches, new_matches)
        if planned.path not in evaluation.skipped_files:
            evaluation.lock_entries.append(_file_lock_entry(planned, desired_hash))

    def _file_write(self, planned: PlannedFile, evaluation: _Evaluation) -> None:
        evaluation.operations.append(
            _WriteOperation(
                planned.path,
                planned.content,
                planned.mode,
                True,
                Change(planned.path, "updated", owners=planned.owners),
            )
        )
        evaluation.changes.append(Change(planned.path, "updated", owners=planned.owners))

    def _file_conflict(
        self,
        planned: PlannedFile,
        evaluation: _Evaluation,
        theirs: bool,
    ) -> None:
        if theirs:
            self._file_write(planned, evaluation)
            return
        evaluation.operations.append(
            _WriteOperation(
                f"{planned.path}.ai-dev-new",
                planned.content,
                planned.mode,
                True,
                Change(planned.path, "conflict", owners=planned.owners),
            )
        )
        evaluation.changes.append(Change(planned.path, "conflict", owners=planned.owners))
        evaluation.hard_conflict = True

    def _file_mode(
        self,
        planned: PlannedFile,
        evaluation: _Evaluation,
        current_matches: bool,
        new_matches: bool,
    ) -> None:
        if not current_matches or not new_matches:
            return
        path = self._project_path(planned.path)
        current_mode = stat.S_IMODE(path.stat().st_mode)
        if current_mode == planned.mode:
            return
        evaluation.operations.append(
            _ModeOperation(
                planned.path,
                planned.mode,
                Change(planned.path, "updated", "file mode changed", planned.owners),
            )
        )
        evaluation.changes.append(
            Change(planned.path, "updated", "file mode changed", planned.owners)
        )

    def _evaluate_regions(
        self,
        plan: InstallPlan,
        old_regions: Mapping[tuple[str, str], LockEntry],
        evaluation: _Evaluation,
        *,
        approved: bool,
        theirs: bool,
        keep_deleted: bool,
    ) -> None:
        for path, planned_regions in _group_regions(plan.regions).items():
            self._evaluate_region_file(
                path,
                planned_regions,
                old_regions,
                evaluation,
                approved=approved,
                theirs=theirs,
                keep_deleted=keep_deleted,
            )

    def _evaluate_region_file(
        self,
        path: str,
        planned_regions: Sequence[PlannedRegion],
        old_regions: Mapping[tuple[str, str], LockEntry],
        evaluation: _Evaluation,
        *,
        approved: bool,
        theirs: bool,
        keep_deleted: bool,
    ) -> None:
        file_path = self._project_path(path)
        exists = file_path.exists()
        original = file_path.read_text(encoding="utf-8") if exists else ""
        final = original
        write_needed = False
        conflict = False
        for planned in planned_regions:
            key = (planned.path, planned.region)
            old = old_regions.get(key)
            action, final = self._evaluate_region(
                planned,
                old,
                original,
                final,
                exists,
                evaluation,
                approved=approved,
                theirs=theirs,
                keep_deleted=keep_deleted,
            )
            if action == "write":
                write_needed = True
            elif action == "conflict":
                conflict = True
        final, removed = self._remove_stale_regions(
            path, planned_regions, old_regions, original, final, evaluation
        )
        write_needed = write_needed or removed
        self._write_region_file(
            path,
            planned_regions,
            file_path,
            original,
            final,
            exists,
            evaluation,
            conflict=conflict,
            write_needed=write_needed,
        )

    def _evaluate_region(
        self,
        planned: PlannedRegion,
        old: LockEntry | None,
        original: str,
        final: str,
        exists: bool,
        evaluation: _Evaluation,
        *,
        approved: bool,
        theirs: bool,
        keep_deleted: bool,
    ) -> tuple[str, str]:
        desired_hash = hash_bytes(_region_bytes(planned.content))
        if not exists:
            return self._region_in_missing_file(
                planned, old, desired_hash, final, evaluation, keep_deleted
            )
        current_hash = _region_hash(original, planned.region)
        if old is not None and current_hash is None:
            return self._region_deleted(
                planned, desired_hash, final, evaluation, keep_deleted
            )
        if old is None and current_hash is None:
            return self._region_written(planned, desired_hash, final, evaluation, "updated")
        if old is None and current_hash != desired_hash:
            return self._region_foreign(
                planned, desired_hash, final, evaluation, approved
            )
        return self._region_compare(
            planned, old, current_hash, desired_hash, final, evaluation, theirs
        )

    def _region_in_missing_file(
        self,
        planned: PlannedRegion,
        old: LockEntry | None,
        desired_hash: str,
        final: str,
        evaluation: _Evaluation,
        keep_deleted: bool,
    ) -> tuple[str, str]:
        if old is not None and keep_deleted:
            evaluation.changes.append(
                Change(
                    planned.path,
                    "kept-deleted",
                    "managed region was deleted and keep_deleted is set",
                )
            )
            evaluation.skipped_regions.add((planned.path, planned.region))
            return "skip", final
        action = "restored" if old else "created"
        evaluation.changes.append(Change(planned.path, action, owners=planned.owners))
        evaluation.lock_entries.append(_region_lock_entry(planned, desired_hash))
        return "write", render_region(final, planned.region, planned.content)

    def _region_deleted(
        self,
        planned: PlannedRegion,
        desired_hash: str,
        final: str,
        evaluation: _Evaluation,
        keep_deleted: bool,
    ) -> tuple[str, str]:
        if keep_deleted:
            evaluation.changes.append(
                Change(
                    planned.path,
                    "kept-deleted",
                    f"managed region {planned.region!r} was deleted "
                    "and keep_deleted is set",
                    planned.owners,
                )
            )
            evaluation.skipped_regions.add((planned.path, planned.region))
            return "skip", final
        evaluation.changes.append(
            Change(planned.path, "restored", owners=planned.owners)
        )
        evaluation.lock_entries.append(_region_lock_entry(planned, desired_hash))
        return "write", render_region(final, planned.region, planned.content)

    def _region_written(
        self,
        planned: PlannedRegion,
        desired_hash: str,
        final: str,
        evaluation: _Evaluation,
        action: str,
    ) -> tuple[str, str]:
        evaluation.changes.append(Change(planned.path, action, owners=planned.owners))
        evaluation.lock_entries.append(_region_lock_entry(planned, desired_hash))
        return "write", render_region(final, planned.region, planned.content)

    def _region_foreign(
        self,
        planned: PlannedRegion,
        desired_hash: str,
        final: str,
        evaluation: _Evaluation,
        approved: bool,
    ) -> tuple[str, str]:
        if not approved:
            evaluation.changes.append(
                Change(
                    planned.path,
                    "approval-required",
                    f"pre-existing managed region {planned.region!r} differs",
                    planned.owners,
                )
            )
            evaluation.hard_conflict = True
            evaluation.lock_entries.append(_region_lock_entry(planned, desired_hash))
            return "skip", final
        return self._region_written(planned, desired_hash, final, evaluation, "updated")

    def _region_compare(
        self,
        planned: PlannedRegion,
        old: LockEntry | None,
        current_hash: str | None,
        desired_hash: str,
        final: str,
        evaluation: _Evaluation,
        theirs: bool,
    ) -> tuple[str, str]:
        verdict = _region_verdict(current_hash, desired_hash, old)
        if verdict == "unchanged":
            evaluation.lock_entries.append(_region_lock_entry(planned, desired_hash))
            return "skip", final
        if verdict == "update":
            return self._region_written(planned, desired_hash, final, evaluation, "updated")
        if verdict == "local":
            evaluation.changes.append(
                Change(
                    planned.path,
                    "local-modified",
                    f"managed region {planned.region!r} differs locally",
                    planned.owners,
                )
            )
            evaluation.lock_entries.append(_region_lock_entry(planned, desired_hash))
            return "skip", final
        if theirs:
            return self._region_written(planned, desired_hash, final, evaluation, "updated")
        evaluation.changes.append(
            Change(
                planned.path,
                "conflict",
                f"managed region {planned.region!r} differs locally "
                "and in the new plan",
                planned.owners,
            )
        )
        return "conflict", final

    def _remove_stale_regions(
        self,
        path: str,
        planned_regions: Sequence[PlannedRegion],
        old_regions: Mapping[tuple[str, str], LockEntry],
        original: str,
        final: str,
        evaluation: _Evaluation,
    ) -> tuple[str, bool]:
        planned_keys = {(planned.path, planned.region) for planned in planned_regions}
        removed = False
        for (old_path, region), old in old_regions.items():
            if old_path != path or (old_path, region) in planned_keys:
                continue
            current_hash = _region_hash(original, region)
            if current_hash == old.sha256:
                final = strip_region(final, region)
                removed = True
                evaluation.changes.append(Change(path, "removed", "managed region removed"))
            elif current_hash is not None:
                evaluation.changes.append(
                    Change(path, "orphan-modified", "modified managed region was kept")
                )
        return final, removed

    def _write_region_file(
        self,
        path: str,
        planned_regions: Sequence[PlannedRegion],
        file_path: Path,
        original: str,
        final: str,
        exists: bool,
        evaluation: _Evaluation,
        *,
        conflict: bool,
        write_needed: bool,
    ) -> None:
        if conflict:
            sidecar = original
            for planned in planned_regions:
                sidecar = render_region(sidecar, planned.region, planned.content)
            evaluation.operations.append(
                _WriteOperation(
                    f"{path}.ai-dev-new",
                    sidecar.encode(),
                    None,
                    True,
                    Change(path, "conflict", owners=_plan_region_owners(planned_regions)),
                )
            )
            evaluation.hard_conflict = True
            return
        if not write_needed:
            return
        mode = stat.S_IMODE(file_path.stat().st_mode) if exists else 0o644
        evaluation.operations.append(
            _WriteOperation(
                path,
                final.encode(),
                mode,
                exists,
                Change(path, "updated" if exists else "created"),
            )
        )

    def _evaluate_json(
        self,
        plan: InstallPlan,
        old_json: Mapping[str, list[LockEntry]],
        evaluation: _Evaluation,
        *,
        theirs: bool,
        keep_deleted: bool,
        rewrite_jsonc: bool,
        raise_jsonc: bool,
    ) -> None:
        for planned in plan.json_keys:
            self._evaluate_json_file(
                planned,
                old_json.get(planned.path, []),
                evaluation,
                theirs=theirs,
                keep_deleted=keep_deleted,
                rewrite_jsonc=rewrite_jsonc,
                raise_jsonc=raise_jsonc,
            )

    def _evaluate_json_file(
        self,
        planned: PlannedJsonKeys,
        old_entries: Sequence[LockEntry],
        evaluation: _Evaluation,
        *,
        theirs: bool,
        keep_deleted: bool,
        rewrite_jsonc: bool,
        raise_jsonc: bool,
    ) -> None:
        path = planned.path
        file_path = self._project_path(path)
        desired = _thaw(planned.keys)
        lock_values = {
            pointer: value
            for pointer, value in desired.items()
            if (path, pointer) not in evaluation.skipped_json
        }
        if not file_path.exists():
            self._json_missing_file(
                planned, old_entries, desired, lock_values, evaluation, keep_deleted
            )
            return
        original = file_path.read_text(encoding="utf-8")
        document = parse_jsonc(original)
        current = _as_dict(document.data)
        groups = self._classify_json_groups(
            planned, old_entries, current, desired, evaluation, theirs, keep_deleted
        )
        if groups.conflict:
            self._json_conflict(
                planned, old_entries, current, desired, lock_values, evaluation
            )
            return
        final = self._json_apply_updates(current, groups.update, lock_values, groups.covered)
        for old in groups.local:
            evaluation.changes.append(
                Change(
                    path,
                    "local-modified",
                    "owned JSON keys differ locally",
                    planned.owners,
                )
            )
        self._json_write(
            planned,
            original,
            document.has_comments,
            current,
            final,
            evaluation,
            rewrite_jsonc=rewrite_jsonc,
            raise_jsonc=raise_jsonc,
            lock_values=lock_values,
        )

    def _json_missing_file(
        self,
        planned: PlannedJsonKeys,
        old_entries: Sequence[LockEntry],
        desired: Mapping[str, Any],
        lock_values: Mapping[str, Any],
        evaluation: _Evaluation,
        keep_deleted: bool,
    ) -> None:
        path = planned.path
        if old_entries and keep_deleted:
            evaluation.changes.append(
                Change(
                    path,
                    "kept-deleted",
                    "managed JSON file was deleted and keep_deleted is set",
                    planned.owners,
                )
            )
            evaluation.skipped_json.update((path, pointer) for pointer in desired)
            return
        data: dict[str, Any] = {}
        for pointer, value in desired.items():
            _set_pointer(data, pointer, value)
        content = _json_text(data)
        evaluation.operations.append(
            _WriteOperation(
                path,
                content.encode(),
                0o644,
                False,
                Change(path, "created", owners=planned.owners),
            )
        )
        evaluation.changes.append(Change(path, "created", owners=planned.owners))
        evaluation.lock_entries.extend(_json_lock_entries(planned, lock_values))

    def _classify_json_groups(
        self,
        planned: PlannedJsonKeys,
        old_entries: Sequence[LockEntry],
        current: Mapping[str, Any],
        desired: Mapping[str, Any],
        evaluation: _Evaluation,
        theirs: bool,
        keep_deleted: bool,
    ) -> _JsonGroups:
        groups = _JsonGroups()
        for old in old_entries:
            self._classify_json_entry(
                planned,
                old,
                current,
                desired,
                groups,
                evaluation,
                theirs,
                keep_deleted,
            )
        return groups

    def _classify_json_entry(
        self,
        planned: PlannedJsonKeys,
        old: LockEntry,
        current: Mapping[str, Any],
        desired: Mapping[str, Any],
        groups: _JsonGroups,
        evaluation: _Evaluation,
        theirs: bool,
        keep_deleted: bool,
    ) -> None:
        groups.covered.update(old.keys)
        current_values = _pointer_values(current, old.keys)
        if old.keys and not current_values:
            self._classify_deleted_json_keys(
                planned, old, desired, groups, evaluation, keep_deleted
            )
            return
        verdict = _json_verdict(
            current_values,
            {pointer: desired[pointer] for pointer in old.keys if pointer in desired},
            old.sha256,
        )
        if verdict == "unchanged":
            return
        if verdict == "update":
            groups.update.append(old)
            return
        if verdict == "local":
            groups.local.append(old)
            return
        if theirs:
            groups.update.append(old)
            return
        groups.conflict = True
        evaluation.changes.append(
            Change(
                planned.path,
                "conflict",
                "owned JSON keys differ locally and in the new plan",
                planned.owners,
            )
        )

    def _classify_deleted_json_keys(
        self,
        planned: PlannedJsonKeys,
        old: LockEntry,
        desired: Mapping[str, Any],
        groups: _JsonGroups,
        evaluation: _Evaluation,
        keep_deleted: bool,
    ) -> None:
        if not keep_deleted:
            groups.update.append(old)
            return
        evaluation.changes.append(
            Change(
                planned.path,
                "kept-deleted",
                "owned JSON keys were deleted and keep_deleted is set",
                planned.owners,
            )
        )
        evaluation.skipped_json.update(
            (planned.path, pointer) for pointer in old.keys if pointer in desired
        )

    def _json_apply_updates(
        self,
        current: Mapping[str, Any],
        update_groups: Sequence[LockEntry],
        lock_values: Mapping[str, Any],
        covered: set[str],
    ) -> dict[str, Any]:
        final = deepcopy(dict(current))
        for old in update_groups:
            for pointer in old.keys:
                if pointer in lock_values:
                    _set_pointer(final, pointer, lock_values[pointer])
                else:
                    _delete_pointer(final, pointer)
        for pointer, value in lock_values.items():
            if pointer not in covered:
                _set_pointer(final, pointer, value)
        return final

    def _json_conflict(
        self,
        planned: PlannedJsonKeys,
        old_entries: Sequence[LockEntry],
        current: Mapping[str, Any],
        desired: Mapping[str, Any],
        lock_values: Mapping[str, Any],
        evaluation: _Evaluation,
    ) -> None:
        path = planned.path
        sidecar_data = deepcopy(dict(current))
        for old in old_entries:
            for pointer in old.keys:
                if pointer not in desired:
                    _delete_pointer(sidecar_data, pointer)
        for pointer, value in lock_values.items():
            _set_pointer(sidecar_data, pointer, value)
        evaluation.operations.append(
            _WriteOperation(
                f"{path}.ai-dev-new",
                _json_text(sidecar_data).encode(),
                None,
                True,
                Change(path, "conflict", owners=planned.owners),
            )
        )
        evaluation.hard_conflict = True
        evaluation.lock_entries.extend(_json_lock_entries(planned, lock_values))

    def _json_write(
        self,
        planned: PlannedJsonKeys,
        original: str,
        has_comments: bool,
        current: Mapping[str, Any],
        final: Mapping[str, Any],
        evaluation: _Evaluation,
        *,
        rewrite_jsonc: bool,
        raise_jsonc: bool,
        lock_values: Mapping[str, Any],
    ) -> None:
        path = planned.path
        if final == current:
            evaluation.lock_entries.extend(_json_lock_entries(planned, lock_values))
            return
        if has_comments and not rewrite_jsonc:
            if raise_jsonc:
                raise JsoncRewriteRefused(path, _json_snippet(_thaw(planned.keys)))
            evaluation.changes.append(
                Change(
                    path,
                    "jsonc-refused",
                    "JSONC comments require rewrite_jsonc=True",
                    planned.owners,
                )
            )
            evaluation.hard_conflict = True
            evaluation.lock_entries.extend(_json_lock_entries(planned, lock_values))
            return
        content = render_jsonc(original, dict(final), rewrite_jsonc=True)
        mode = stat.S_IMODE(self._project_path(path).stat().st_mode)
        evaluation.operations.append(
            _WriteOperation(
                path,
                content.encode(),
                mode,
                True,
                Change(path, "updated", owners=planned.owners),
            )
        )
        evaluation.changes.append(Change(path, "updated", owners=planned.owners))
        evaluation.lock_entries.extend(_json_lock_entries(planned, lock_values))

    def _evaluate_stale_files(
        self,
        plan: InstallPlan,
        old_files: Mapping[str, LockEntry],
        evaluation: _Evaluation,
    ) -> None:
        new_paths = {planned.path for planned in plan.files}
        for path, old in old_files.items():
            if path in new_paths:
                continue
            file_path = self._project_path(path)
            if not file_path.exists():
                continue
            if hash_bytes(file_path.read_bytes()) == old.sha256:
                change = Change(
                    path,
                    "removed",
                    "artifact removed from the new plan",
                )
                evaluation.operations.append(_DeleteOperation(path, change))
                evaluation.changes.append(change)
            else:
                evaluation.changes.append(
                    Change(path, "orphan-modified", "modified removed artifact was kept")
                )

    def _evaluate_stale_regions(
        self,
        plan: InstallPlan,
        old_regions: Mapping[tuple[str, str], LockEntry],
        evaluation: _Evaluation,
    ) -> None:
        new_paths = {planned.path for planned in plan.regions}
        for path, entries in _group_old_regions(old_regions).items():
            if path in new_paths:
                continue
            file_path = self._project_path(path)
            if not file_path.exists():
                continue
            original = file_path.read_text(encoding="utf-8")
            final = original
            removed = False
            for old in entries:
                final, changed = self._remove_stale_region(path, old, original, final, evaluation)
                removed = removed or changed
            if removed:
                self._write_stale_regions(path, file_path, final, evaluation)

    def _remove_stale_region(
        self,
        path: str,
        old: LockEntry,
        original: str,
        final: str,
        evaluation: _Evaluation,
    ) -> tuple[str, bool]:
        region = old.region or ""
        if _region_hash(original, region) != old.sha256:
            evaluation.changes.append(
                Change(path, "orphan-modified", "modified managed region was kept")
            )
            return final, False
        evaluation.changes.append(Change(path, "removed", "managed region removed"))
        return strip_region(final, region), True

    def _write_stale_regions(
        self,
        path: str,
        file_path: Path,
        final: str,
        evaluation: _Evaluation,
    ) -> None:
        mode = stat.S_IMODE(file_path.stat().st_mode)
        evaluation.operations.append(
            _WriteOperation(
                path,
                final.encode(),
                mode,
                True,
                Change(path, "removed", "managed region removed"),
            )
        )

    def _evaluate_stale_json(
        self,
        plan: InstallPlan,
        old_json: Mapping[str, list[LockEntry]],
        evaluation: _Evaluation,
        rewrite_jsonc: bool,
        raise_jsonc: bool,
    ) -> None:
        new_paths = {planned.path for planned in plan.json_keys}
        for path, entries in old_json.items():
            if path in new_paths:
                continue
            file_path = self._project_path(path)
            if not file_path.exists():
                continue
            original = file_path.read_text(encoding="utf-8")
            document = parse_jsonc(original)
            current = _as_dict(document.data)
            final = deepcopy(current)
            removed = False
            for old in entries:
                final, changed = self._remove_stale_json_keys(path, old, current, final, evaluation)
                removed = removed or changed
            if removed and final != current:
                self._write_stale_json(
                    path,
                    file_path,
                    original,
                    document.has_comments,
                    final,
                    evaluation,
                    rewrite_jsonc=rewrite_jsonc,
                    raise_jsonc=raise_jsonc,
                )

    def _remove_stale_json_keys(
        self,
        path: str,
        old: LockEntry,
        current: Mapping[str, Any],
        final: dict[str, Any],
        evaluation: _Evaluation,
    ) -> tuple[dict[str, Any], bool]:
        current_values = _pointer_values(current, old.keys)
        if hash_json(current_values) != old.sha256:
            evaluation.changes.append(
                Change(path, "orphan-modified", "modified owned JSON keys were kept")
            )
            return final, False
        for pointer in old.keys:
            _delete_pointer(final, pointer)
        evaluation.changes.append(Change(path, "removed", "owned JSON keys removed"))
        return final, True

    def _write_stale_json(
        self,
        path: str,
        file_path: Path,
        original: str,
        has_comments: bool,
        final: Mapping[str, Any],
        evaluation: _Evaluation,
        *,
        rewrite_jsonc: bool,
        raise_jsonc: bool,
    ) -> None:
        if has_comments and not rewrite_jsonc:
            if raise_jsonc:
                raise JsoncRewriteRefused(path, _json_snippet({}))
            evaluation.changes.append(
                Change(path, "jsonc-refused", "JSONC comments require rewrite_jsonc=True")
            )
            evaluation.hard_conflict = True
            return
        content = render_jsonc(original, dict(final), rewrite_jsonc=True)
        mode = stat.S_IMODE(file_path.stat().st_mode)
        evaluation.operations.append(
            _WriteOperation(
                path,
                content.encode(),
                mode,
                True,
                Change(path, "removed", "owned JSON keys removed"),
            )
        )

    def _uninstall_entry(
        self,
        entry: LockEntry,
        changes: list[Change],
        operations: list[_WriteOperation | _DeleteOperation | _ModeOperation],
        rewrite_jsonc: bool,
    ) -> None:
        path = self._project_path(entry.path)
        if not path.exists():
            return
        if entry.kind == "file":
            self._uninstall_file(entry, path, changes, operations)
            return
        if entry.kind == "region":
            self._uninstall_region(entry, path, changes, operations)
            return
        self._uninstall_json(entry, path, changes, operations, rewrite_jsonc)

    def _uninstall_file(
        self,
        entry: LockEntry,
        path: Path,
        changes: list[Change],
        operations: list[_WriteOperation | _DeleteOperation | _ModeOperation],
    ) -> None:
        if hash_bytes(path.read_bytes()) != entry.sha256:
            changes.append(Change(entry.path, "orphan-modified", "modified file was kept"))
            return
        changes.append(Change(entry.path, "removed", "ownership removed"))
        operations.append(
            _DeleteOperation(entry.path, Change(entry.path, "removed", "ownership removed"))
        )

    def _uninstall_region(
        self,
        entry: LockEntry,
        path: Path,
        changes: list[Change],
        operations: list[_WriteOperation | _DeleteOperation | _ModeOperation],
    ) -> None:
        original = path.read_text(encoding="utf-8")
        if _region_hash(original, entry.region or "") != entry.sha256:
            changes.append(
                Change(entry.path, "orphan-modified", "modified managed region was kept")
            )
            return
        final = strip_region(original, entry.region or "")
        mode = stat.S_IMODE(path.stat().st_mode)
        operations.append(
            _WriteOperation(
                entry.path,
                final.encode(),
                mode,
                True,
                Change(entry.path, "removed", "managed region removed"),
            )
        )
        changes.append(Change(entry.path, "removed", "managed region removed"))

    def _uninstall_json(
        self,
        entry: LockEntry,
        path: Path,
        changes: list[Change],
        operations: list[_WriteOperation | _DeleteOperation | _ModeOperation],
        rewrite_jsonc: bool,
    ) -> None:
        original = path.read_text(encoding="utf-8")
        document = parse_jsonc(original)
        current = _as_dict(document.data)
        current_values = _pointer_values(current, entry.keys)
        if hash_json(current_values) != entry.sha256:
            changes.append(
                Change(entry.path, "orphan-modified", "modified owned JSON keys were kept")
            )
            return
        final = deepcopy(current)
        for pointer in entry.keys:
            _delete_pointer(final, pointer)
        if document.has_comments and not rewrite_jsonc:
            raise JsoncRewriteRefused(entry.path, _json_snippet({}))
        content = render_jsonc(original, final, rewrite_jsonc=True)
        mode = stat.S_IMODE(path.stat().st_mode)
        operations.append(
            _WriteOperation(
                entry.path,
                content.encode(),
                mode,
                True,
                Change(entry.path, "removed", "owned JSON keys removed"),
            )
        )
        changes.append(Change(entry.path, "removed", "owned JSON keys removed"))

    def _new_lock(
        self,
        metadata: PlanMetadata,
        old_lock: InstallLock | None,
        entries: Sequence[LockEntry],
    ) -> InstallLock:
        return InstallLock(
            toolkit_version=_lock_value(metadata.toolkit_version, old_lock, "toolkit_version"),
            toolkit_commit=_lock_value(metadata.toolkit_commit, old_lock, "toolkit_commit"),
            profile=_lock_value(metadata.profile, old_lock, "profile"),
            language=_lock_value(metadata.language, old_lock, "language"),
            gitignore=_lock_value(metadata.gitignore, old_lock, "gitignore") or "no",
            tools=metadata.tools or (old_lock.tools if old_lock else ()),
            components=metadata.components or (old_lock.components if old_lock else ()),
            track_notes=metadata.track_notes,
            track_ai_dev=metadata.track_ai_dev,
            allow_track=metadata.allow_track,
            artifacts=tuple(entries),
        )

    def _write_lock_if_changed(
        self,
        new_lock: InstallLock,
        old_lock: InstallLock | None,
    ) -> None:
        new_data = self.lock_store.to_dict(new_lock)
        old_data = self.lock_store.to_dict(old_lock) if old_lock else None
        if new_data == old_data:
            return
        if self.lock_store.path.exists():
            self.backups.backup(self.lock_store.path.relative_to(self.project_root))
        self.lock_store.write(new_lock)

    def _write_uninstall_lock(self, new_lock: InstallLock, old_lock: InstallLock) -> None:
        if new_lock.artifacts:
            self._write_lock_if_changed(new_lock, old_lock)
            return
        if self.lock_store.path.exists():
            self.lock_store.path.unlink()

    def _apply_operations(
        self,
        operations: Iterable[_WriteOperation | _DeleteOperation | _ModeOperation],
    ) -> None:
        for operation in operations:
            if isinstance(operation, _WriteOperation):
                path = self._project_path(operation.path)
                if operation.backup and path.exists():
                    self.backups.backup(operation.path)
                mode = operation.mode
                if mode is None:
                    mode = stat.S_IMODE(path.stat().st_mode) if path.exists() else 0o644
                atomic_write_bytes(path, operation.content, mode)
            elif isinstance(operation, _DeleteOperation):
                path = self._project_path(operation.path)
                if path.exists():
                    path.unlink()
            else:
                path = self._project_path(operation.path)
                path.chmod(operation.mode)

    def _ensure_backup_exclusion(self) -> None:
        path = self.project_root / ".gitignore"
        start = "# >>> ai-dev:backups (managed, do not edit inside) >>>"
        end = "# <<< ai-dev:backups <<<"
        block = f"{start}\nai-dev/backups/\n{end}\n"
        if path.exists():
            original = path.read_text(encoding="utf-8")
        else:
            original = ""
        if start in original and end in original:
            start_index = original.index(start)
            end_index = original.index(end, start_index) + len(end)
            updated = original[:start_index] + block.rstrip() + original[end_index:]
        elif original:
            updated = original.rstrip() + "\n\n" + block
        else:
            updated = block
        if updated == original:
            return
        if path.exists():
            self.backups.backup(".gitignore")
        atomic_write_bytes(path, updated.encode(), 0o644)

    def _diffs(
        self,
        operations: Iterable[_WriteOperation | _DeleteOperation | _ModeOperation],
    ) -> tuple[str, ...]:
        diffs: list[str] = []
        for operation in operations:
            if not isinstance(operation, _WriteOperation):
                continue
            path = self._project_path(operation.path)
            current = path.read_text(encoding="utf-8") if path.exists() else ""
            desired = operation.content.decode("utf-8", errors="replace")
            diff = "".join(
                difflib.unified_diff(
                    current.splitlines(keepends=True),
                    desired.splitlines(keepends=True),
                    fromfile=operation.path,
                    tofile=operation.path,
                )
            )
            if diff:
                diffs.append(diff)
        return tuple(diffs)

    def _project_path(self, relative_path: str) -> Path:
        candidate = (self.project_root / relative_path).resolve()
        try:
            candidate.relative_to(self.project_root)
        except ValueError as error:
            raise ValueError(f"artifact path escapes the project: {relative_path!r}") from error
        return candidate


def _old_file_entries(lock: InstallLock | None) -> dict[str, LockEntry]:
    if lock is None:
        return {}
    return {entry.path: entry for entry in lock.artifacts if entry.kind == "file"}


def _old_region_entries(lock: InstallLock | None) -> dict[tuple[str, str], LockEntry]:
    if lock is None:
        return {}
    return {
        (entry.path, entry.region or ""): entry
        for entry in lock.artifacts
        if entry.kind == "region"
    }


def _old_json_entries(lock: InstallLock | None) -> dict[str, list[LockEntry]]:
    if lock is None:
        return {}
    result: dict[str, list[LockEntry]] = {}
    for entry in lock.artifacts:
        if entry.kind == "json":
            result.setdefault(entry.path, []).append(entry)
    return result


def _group_regions(regions: Sequence[PlannedRegion]) -> dict[str, list[PlannedRegion]]:
    result: dict[str, list[PlannedRegion]] = {}
    for region in regions:
        result.setdefault(region.path, []).append(region)
    return result


def _group_old_regions(entries: Mapping[tuple[str, str], LockEntry]) -> dict[str, list[LockEntry]]:
    result: dict[str, list[LockEntry]] = {}
    for entry in entries.values():
        result.setdefault(entry.path, []).append(entry)
    return result


def _lock_value(
    new_value: str,
    old_lock: InstallLock | None,
    field: str,
) -> str:
    if new_value:
        return new_value
    if old_lock is None:
        return ""
    return str(getattr(old_lock, field, ""))


def _file_lock_entry(planned: PlannedFile, desired_hash: str) -> LockEntry:
    return LockEntry(
        path=planned.path,
        kind="file",
        owners=planned.owners,
        sha256=desired_hash,
    )


def _region_lock_entry(
    planned: PlannedRegion,
    desired_hash: str,
) -> LockEntry:
    return LockEntry(
        path=planned.path,
        kind="region",
        owners=planned.owners,
        sha256=desired_hash,
        region=planned.region,
    )


def _plan_region_owners(regions: Sequence[PlannedRegion]) -> tuple[str, ...]:
    owners: list[str] = []
    for region in regions:
        for owner in region.owners:
            if owner not in owners:
                owners.append(owner)
    return tuple(owners)


def _json_verdict(
    current_values: Mapping[str, Any],
    desired_values: Mapping[str, Any],
    old_sha256: str,
) -> str:
    """Classify how owned JSON keys compare with the lock and the new plan."""

    current_matches = hash_json(current_values) == old_sha256
    new_matches = hash_json(desired_values) == old_sha256
    if current_matches and new_matches:
        return "unchanged"
    if current_matches:
        return "update"
    if new_matches:
        return "local"
    return "conflict"


def _region_verdict(
    current_hash: str | None,
    desired_hash: str,
    old: LockEntry | None,
) -> str:
    """Classify how a managed region compares with the lock and the new plan."""

    if old is None:
        return "unchanged" if current_hash == desired_hash else "foreign"
    current_matches = current_hash == old.sha256
    new_matches = desired_hash == old.sha256
    if current_matches and new_matches:
        return "unchanged"
    if current_matches:
        return "update"
    if new_matches:
        return "local"
    return "conflict"


def _region_bytes(content: str) -> bytes:
    return content.rstrip("\n").encode()


def _region_hash(text: str, region: str) -> str | None:
    start = REGION_START_TEMPLATE.format(region=region)
    end = REGION_END_TEMPLATE.format(region=region)
    start_index = text.find(start)
    if start_index < 0:
        return None
    end_index = text.find(end, start_index + len(start))
    if end_index < 0:
        return None
    body = text[start_index + len(start) : end_index]
    if body.startswith("\n"):
        body = body[1:]
    if body.endswith("\n"):
        body = body[:-1]
    return hash_bytes(body.encode())


def _json_lock_entries(
    planned: PlannedJsonKeys,
    values: Mapping[str, Any],
) -> list[LockEntry]:
    grouped: dict[tuple[str, ...], list[str]] = {}
    for pointer in sorted(values):
        owners = tuple(planned.key_owners.get(pointer, planned.owners))
        grouped.setdefault(owners, []).append(pointer)
    return [
        LockEntry(
            path=planned.path,
            kind="json",
            owners=owners,
            sha256=hash_json({pointer: values[pointer] for pointer in pointers}),
            keys=tuple(pointers),
        )
        for owners, pointers in grouped.items()
    ]


def _pointer_values(data: Mapping[str, Any], pointers: Sequence[str]) -> dict[str, Any]:
    values: dict[str, Any] = {}
    for pointer in pointers:
        found, value = _get_pointer(data, pointer)
        if found:
            values[pointer] = value
    return values


def _get_pointer(data: Mapping[str, Any], pointer: str) -> tuple[bool, Any]:
    current: Any = data
    for token in _pointer_tokens(pointer):
        if not isinstance(current, Mapping) or token not in current:
            return False, None
        current = current[token]
    return True, current


def _set_pointer(data: dict[str, Any], pointer: str, value: Any) -> None:
    tokens = _pointer_tokens(pointer)
    if not tokens:
        raise ValueError("the JSON root cannot be owned by a pointer")
    current = data
    for token in tokens[:-1]:
        child = current.get(token)
        if not isinstance(child, dict):
            child = {}
            current[token] = child
        current = child
    current[tokens[-1]] = deepcopy(value)


def _delete_pointer(data: dict[str, Any], pointer: str) -> None:
    tokens = _pointer_tokens(pointer)
    if not tokens:
        return
    parents: list[tuple[dict[str, Any], str]] = []
    current: Any = data
    for token in tokens[:-1]:
        if not isinstance(current, dict) or token not in current:
            return
        parents.append((current, token))
        current = current[token]
    if not isinstance(current, dict):
        return
    current.pop(tokens[-1], None)
    for parent, token in reversed(parents):
        child = parent.get(token)
        if isinstance(child, dict) and not child:
            parent.pop(token, None)
            continue
        break


def _pointer_tokens(pointer: str) -> list[str]:
    if not pointer.startswith("/"):
        raise ValueError(f"invalid JSON pointer {pointer!r}")
    return [token.replace("~1", "/").replace("~0", "~") for token in pointer[1:].split("/")]


def _json_snippet(values: Mapping[str, Any]) -> str:
    data: dict[str, Any] = {}
    for pointer, value in values.items():
        _set_pointer(data, pointer, value)
    return json.dumps(data, indent=2, ensure_ascii=False, sort_keys=True)


def _json_text(data: Mapping[str, Any]) -> str:
    return json.dumps(data, indent=2, ensure_ascii=False, sort_keys=True) + "\n"


def _as_dict(data: Any) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise JsoncError("managed JSON root must be an object")
    return data


def _thaw(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {key: _thaw(item) for key, item in value.items()}
    if isinstance(value, tuple):
        return [_thaw(item) for item in value]
    if isinstance(value, list):
        return [_thaw(item) for item in value]
    return value


def _remove_owner(owners: tuple[str, ...], tool: str | None) -> tuple[str, ...]:
    if tool is None:
        return ()
    return tuple(owner for owner in owners if owner != tool)
