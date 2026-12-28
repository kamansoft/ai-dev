"""Interactive and scriptable installation wizard for ai-dev."""

import subprocess
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from types import MappingProxyType
from typing import Any, Literal

from .backup import atomic_write_bytes
from .compose import apply_compose_wiring, compose_wiring_values
from .context import Detection, GitignoreMode, InstallContext
from .detect import KNOWN_LANGUAGES, KNOWN_PROFILES, detect
from .executor import ExecutionResult, Executor
from .kit import KitModel, load_kit
from .lock import InstallLock, LockStore
from .migrate import LegacyLink, apply_migration, detect_legacy_links
from .plan import InstallPlan, PlanConflict, PlanMetadata, Planner
from .registry import registry
from .runtime import language_setting, runtime_artifacts


InputFunction = Callable[[str], str]
OutputFunction = Callable[[str], None]
WizardMode = Literal["init", "update", "plan"]
_GITIGNORE_BEGIN = "# >>> ai-dev:installed (managed, do not edit inside) >>>"
_GITIGNORE_END = "# <<< ai-dev:installed <<<"
_BACKUP_BEGIN = "# >>> ai-dev:backups (managed, do not edit inside) >>>"
_BACKUP_END = "# <<< ai-dev:backups <<<"


class WizardError(RuntimeError):
    """Raised when the wizard cannot safely continue."""


@dataclass(frozen=True)
class WizardConfig:
    """All answers and command-line overrides accepted by the wizard."""

    project_root: Path
    toolkit_root: Path
    mode: WizardMode = "init"
    tools: tuple[str, ...] | None = None
    components: tuple[str, ...] | None = None
    profile: str | None = None
    language: str | None = None
    gitignore: GitignoreMode | None = None
    track_notes: bool | None = None
    track_ai_dev: bool | None = None
    allow_track: tuple[str, ...] = ()
    untrack: tuple[str, ...] = ()
    untrack_all: bool = False
    options: Mapping[str, str] = field(default_factory=lambda: MappingProxyType({}))
    yes: bool = False
    dry_run: bool = False
    json_output: bool = False
    force: bool = False
    theirs: bool = False
    rewrite_jsonc: bool = False


@dataclass(frozen=True)
class WizardResult:
    """The outcome of an interactive or non-interactive wizard run."""

    exit_code: int = 0
    applied: bool = False
    refused: bool = False
    tools: tuple[str, ...] = ()
    components: tuple[str, ...] = ()
    profile: str = ""
    language: str = ""
    gitignore: GitignoreMode = "no"
    allow_track: tuple[str, ...] = ()
    untrack: tuple[str, ...] = ()
    untrack_all: bool = False
    execution: ExecutionResult | None = None
    plan: InstallPlan | None = None
    migration_paths: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        """Serialize the wizard result for machine-readable output."""

        payload: dict[str, Any] = {
            "command": "wizard",
            "exit_code": self.exit_code,
            "applied": self.applied,
            "refused": self.refused,
            "tools": list(self.tools),
            "components": list(self.components),
            "profile": self.profile,
            "language": self.language,
            "gitignore": self.gitignore,
            "allow_track": list(self.allow_track),
            "untrack": list(self.untrack),
            "untrack_all": self.untrack_all,
            "migrated": list(self.migration_paths),
        }
        if self.execution is not None:
            payload["changes"] = [
                {
                    "path": change.path,
                    "action": change.action,
                    "detail": change.detail,
                    "owners": list(change.owners),
                }
                for change in self.execution.changes
            ]
            payload["diffs"] = list(self.execution.diffs)
        return payload


class _RecordingStrategy:
    """Strategy wrapper that retains the raw artifacts collected by the planner."""

    def __init__(self, strategy: Any) -> None:
        self.strategy = strategy
        self.id = getattr(strategy, "id", "")
        self.artifacts: list[Any] = []

    def plan(self, context: InstallContext) -> list[Any]:
        """Collect and retain one strategy's artifacts."""

        artifacts = list(self.strategy.plan(context))
        self.artifacts.extend(artifacts)
        return artifacts


@dataclass(frozen=True)
class _Selection:
    """The selected strategies and resolved installation settings."""

    selected: tuple[Any, ...]
    tool_ids: tuple[str, ...]
    components: tuple[str, ...]
    profile: str
    language: str
    gitignore: GitignoreMode
    track_notes: bool
    track_ai_dev: bool
    allow_track: tuple[str, ...]
    untrack: tuple[str, ...]
    untrack_all: bool
    plan: InstallPlan
    context: InstallContext

    def result(
        self,
        *,
        exit_code: int = 0,
        applied: bool = False,
        refused: bool = False,
        execution: ExecutionResult | None = None,
        migration_paths: tuple[str, ...] = (),
    ) -> WizardResult:
        """Build a wizard result from the resolved selection."""

        return WizardResult(
            exit_code=exit_code,
            applied=applied,
            refused=refused,
            tools=self.tool_ids,
            components=self.components,
            profile=self.profile,
            language=self.language,
            gitignore=self.gitignore,
            allow_track=self.allow_track,
            untrack=self.untrack,
            untrack_all=self.untrack_all,
            execution=execution,
            plan=self.plan,
            migration_paths=migration_paths,
        )


def _available_strategies(strategies: Iterable[Any] | None) -> tuple[Any, ...]:
    """Return the registered strategies and reject an empty registry."""

    available = (
        tuple(strategies) if strategies is not None else _registered_strategies()
    )
    if not available:
        raise WizardError("no installation strategies are registered")
    return available


def run_wizard(
    config: WizardConfig,
    *,
    strategies: Iterable[Any] | None = None,
    input_fn: InputFunction = input,
    output_fn: OutputFunction = print,
) -> WizardResult:
    """Run the wizard and return its structured result."""

    project_root = Path(config.project_root).resolve()
    toolkit_root = Path(config.toolkit_root).resolve()
    available = _available_strategies(strategies)
    lock_store = LockStore(project_root)
    old_lock = lock_store.load()
    _preflight(project_root, old_lock, output_fn)
    if config.mode == "update" and old_lock is None:
        raise WizardError("update requires an existing ai-dev/install.lock.json")
    legacy_links, selected_links = _resolve_legacy_links(
        project_root,
        toolkit_root,
        config,
        input_fn=input_fn,
        output_fn=output_fn,
    )
    migrated = _migrate_links(project_root, legacy_links, selected_links)
    selection = _resolve_selection(
        config,
        available,
        old_lock,
        input_fn=input_fn,
        output_fn=output_fn,
    )
    executor = Executor(project_root)
    evaluation, conflict = _evaluate_plan(
        config,
        executor,
        selection.plan,
        old_lock,
    )
    if conflict is not None:
        output_fn(f"Conflict: {conflict}")
        return selection.result(exit_code=1, migration_paths=migrated)
    _show_plan(
        evaluation,
        _limitations(selection.selected, selection.context),
        output_fn,
        selection.plan,
    )
    if config.dry_run or config.mode == "plan":
        if (config.untrack or config.untrack_all) and config.dry_run:
            untrack_paths: list[str] = []
            if config.untrack_all:
                old_lock = lock_store.load()
                if old_lock is not None and old_lock.artifacts:
                    untrack_paths = [entry.path for entry in old_lock.artifacts]
                else:
                    untrack_paths = _plan_paths(selection.plan)
            else:
                untrack_paths = list(config.untrack)
            output_fn("Would untrack the following paths:")
            for p in untrack_paths:
                output_fn(f"  {p}")
        _show_diffs(evaluation.diffs, output_fn)
        return selection.result(
            exit_code=evaluation.exit_code,
            execution=evaluation,
            migration_paths=migrated,
        )
    if not _confirm_plan(config, evaluation, input_fn, output_fn):
        output_fn("Refused. Nothing was written.")
        return selection.result(
            refused=True,
            execution=evaluation,
            migration_paths=migrated,
        )
    result = _apply_and_verify(
        config,
        executor,
        selection.plan,
        old_lock,
        lock_store,
        selection,
        output_fn,
    )
    return selection.result(
        exit_code=result.exit_code,
        applied=result.exit_code == 0,
        execution=result,
        migration_paths=migrated,
    )


def _resolve_legacy_links(
    project_root: Path,
    toolkit_root: Path,
    config: WizardConfig,
    *,
    input_fn: InputFunction,
    output_fn: OutputFunction,
) -> tuple[tuple[LegacyLink, ...], tuple[LegacyLink, ...]]:
    """Detect legacy links and resolve the migration selection."""

    links = detect_legacy_links(project_root, toolkit_root)
    selected = _select_migration(
        links,
        config,
        input_fn=input_fn,
        output_fn=output_fn,
    )
    runtime_selected = any(link.kind == "aidev" for link in selected)
    if (project_root / "ai-dev").is_symlink() and not runtime_selected:
        raise WizardError(
            "the legacy ai-dev symlink must be migrated before installation"
        )
    return links, selected


def _resolve_selection(
    config: WizardConfig,
    available: tuple[Any, ...],
    old_lock: InstallLock | None,
    *,
    input_fn: InputFunction,
    output_fn: OutputFunction,
) -> _Selection:
    """Resolve wizard settings and build the complete installation plan."""

    profile, language = _select_profile_language(
        config,
        old_lock,
        input_fn=input_fn,
        output_fn=output_fn,
    )
    selected, tool_ids = _select_tools(
        available,
        config,
        old_lock,
        input_fn=input_fn,
        output_fn=output_fn,
    )
    components = _select_components(selected, config, old_lock, input_fn, output_fn)
    options = _collect_options(selected, config, input_fn, output_fn)
    gitignore = _select_gitignore(config, old_lock, input_fn, output_fn)
    track_notes, track_ai_dev = _select_tracking(config, old_lock, input_fn, output_fn)
    allow_track = _select_allow_track(config, old_lock)
    plan, context = build_install_plan(
        config,
        selected,
        tool_ids,
        components,
        profile,
        language,
        gitignore,
        options,
        track_notes=track_notes,
        track_ai_dev=track_ai_dev,
        allow_track=allow_track,
    )
    return _Selection(
        selected=selected,
        tool_ids=tool_ids,
        components=tuple(sorted(components)),
        profile=profile,
        language=language,
        gitignore=gitignore,
        track_notes=track_notes,
        track_ai_dev=track_ai_dev,
        allow_track=allow_track,
        untrack=config.untrack,
        untrack_all=config.untrack_all,
        plan=plan,
        context=context,
    )


def _evaluate_plan(
    config: WizardConfig,
    executor: Executor,
    plan: InstallPlan,
    old_lock: InstallLock | None,
) -> tuple[ExecutionResult, str | None]:
    """Evaluate an installation plan without writing project files."""

    try:
        evaluation = executor.execute(
            plan,
            mode="dry-run",
            old_lock=old_lock,
            force=config.force,
            theirs=config.theirs,
            rewrite_jsonc=config.rewrite_jsonc,
        )
    except PlanConflict as error:
        return ExecutionResult(exit_code=1), str(error)
    return evaluation, None


def _confirm_plan(
    config: WizardConfig,
    evaluation: ExecutionResult,
    input_fn: InputFunction,
    output_fn: OutputFunction,
) -> bool:
    """Ask whether the evaluated plan should be applied."""

    if config.yes:
        return True
    decision = _ask(
        input_fn,
        output_fn,
        "Apply this plan? [y/N/d to show diffs]: ",
    ).strip().lower()
    if decision == "d":
        _show_diffs(evaluation.diffs, output_fn)
        decision = _ask(
            input_fn,
            output_fn,
            "Apply this plan now? [y/N]: ",
        ).strip().lower()
    return decision in {"y", "yes"}


def _migrate_links(
    project_root: Path,
    links: tuple[LegacyLink, ...],
    selected_links: tuple[LegacyLink, ...],
) -> tuple[str, ...]:
    """Apply the legacy links confirmed by the wizard."""

    if not selected_links:
        return ()
    return apply_migration(
        project_root,
        links,
        {link.path for link in selected_links},
    )


def _apply_and_verify(
    config: WizardConfig,
    executor: Executor,
    plan: InstallPlan,
    old_lock: InstallLock | None,
    lock_store: LockStore,
    selection: _Selection,
    output_fn: OutputFunction,
) -> ExecutionResult:
    """Apply a plan, write its policy, and verify the installed result."""

    result = executor.execute(
        plan,
        mode="apply",
        old_lock=old_lock,
        force=config.force,
        approved=True,
        theirs=config.theirs,
        rewrite_jsonc=config.rewrite_jsonc,
    )
    if result.exit_code == 0:
        # --untrack / --untrack-all: run git rm --cached on specified paths
        if config.untrack or config.untrack_all:
            untrack_paths: list[str] = []
            if config.untrack_all:
                if old_lock is not None and old_lock.artifacts:
                    untrack_paths = [entry.path for entry in old_lock.artifacts]
                else:
                    untrack_paths = _plan_paths(plan)
            else:
                untrack_paths = list(config.untrack)
            # Validate paths against lock artifacts
            lock_for_validation = old_lock
            if lock_for_validation is not None:
                _validate_untrack_paths(untrack_paths, lock_for_validation)
            if not config.dry_run:
                if not config.yes:
                    output_fn("Untrack these files from git?")
                    for p in untrack_paths:
                        output_fn(f"  {p}")
                    answer = _ask(input_fn, output_fn, "Proceed? [y/N]: ").strip().lower()
                    if answer not in {"y", "yes"}:
                        output_fn("Untrack aborted.")
                        return result
                git_rm_cached(
                    selection.context.project_root,
                    untrack_paths,
                    dry_run=config.dry_run,
                )
                untrack_changes = result.changes + tuple(
                    Change(p, "untracked", "removed from git index", ())
                    for p in untrack_paths
                )
                result = ExecutionResult(
                    changes=untrack_changes,
                    exit_code=result.exit_code,
                    diffs=result.diffs,
                )
            else:
                output_fn("Would untrack the following paths:")
                for p in untrack_paths:
                    output_fn(f"  {p}")

        apply_gitignore_policy(
            selection.context.project_root,
            selection.gitignore,
            _plan_paths(plan),
            selection.allow_track,
        )
        if selection.gitignore != "local":
            notes_project = selection.context.options.get("project") or Path(
                selection.context.project_root
            ).name
            apply_tracking_policy(
                selection.context.project_root,
                selection.track_notes,
                selection.track_ai_dev,
                f"ai-dev/projects-dev-notes/{notes_project}",
                _plan_paths(plan),
                selection.allow_track,
            )
        if selection.context.profile == "compose-app":
            apply_compose_wiring(
                selection.context.project_root,
                selection.context.toolkit_root,
                selection.context,
                output=output_fn,
            )
        verification = executor.execute(
            plan,
            mode="check",
            old_lock=lock_store.load(),
            theirs=config.theirs,
            rewrite_jsonc=config.rewrite_jsonc,
        )
        if verification.exit_code != 0:
            result = ExecutionResult(
                changes=result.changes + verification.changes,
                exit_code=1,
                diffs=result.diffs,
            )
    _show_post_install(selection.selected, selection.context, output_fn)
    return result


def build_install_plan(
    config: WizardConfig,
    strategies: Iterable[Any],
    tool_ids: tuple[str, ...],
    components: Iterable[str],
    profile: str,
    language: str,
    gitignore: GitignoreMode,
    options: Mapping[str, str],
    track_notes: bool = True,
    track_ai_dev: bool = True,
    allow_track: tuple[str, ...] = (),
) -> tuple[InstallPlan, InstallContext]:
    """Build a complete strategy and runtime installation plan."""

    toolkit_root = Path(config.toolkit_root).resolve()
    version, commit = _toolkit_version(toolkit_root)
    kit = load_kit(toolkit_root, profile, language)
    context_options = dict(options)
    context_options.setdefault("project", Path(config.project_root).name)
    base_context = InstallContext(
        project_root=Path(config.project_root).resolve(),
        toolkit_root=toolkit_root,
        toolkit_version=version,
        profile=profile,
        language=language,
        gitignore=gitignore,
        components=frozenset(components),
        kit=kit,
        options=MappingProxyType(context_options),
        track_notes=track_notes,
        track_ai_dev=track_ai_dev,
    )
    context_options["lang_ub_gates"] = language_setting(base_context, "LANG_UB_GATES")
    if base_context.profile == "compose-app":
        compose = compose_wiring_values(base_context, toolkit_root, persist=False)
        context_options.update(
            {
                "app_service": compose["app_service"],
                "app_port": compose["app_port"],
                "app_health_port": compose["app_health_port"],
                "app_alias": compose["app_alias"],
                "api_port": compose["api_port"],
                "health_port": compose["health_port"],
                "pgdatabase": compose["pgdatabase"],
            }
        )
    context = InstallContext(
        project_root=base_context.project_root,
        toolkit_root=base_context.toolkit_root,
        toolkit_version=base_context.toolkit_version,
        profile=base_context.profile,
        language=base_context.language,
        gitignore=base_context.gitignore,
        components=base_context.components,
        kit=base_context.kit,
        options=MappingProxyType(context_options),
        track_notes=track_notes,
        track_ai_dev=track_ai_dev,
    )
    recorders = [_RecordingStrategy(strategy) for strategy in strategies]
    planner = Planner()
    strategy_plan = planner.collect(recorders, context)
    artifacts: list[Any] = []
    for recorder in recorders:
        artifacts.extend(recorder.artifacts)
    artifacts.extend(runtime_artifacts(context))
    metadata = PlanMetadata(
        toolkit_version=version,
        toolkit_commit=commit,
        profile=profile,
        language=language,
        gitignore=gitignore,
        track_notes=track_notes,
        track_ai_dev=track_ai_dev,
        allow_track=allow_track,
        tools=tool_ids,
        components=tuple(sorted(components)),
    )
    plan = planner.plan_artifacts(artifacts, metadata)
    if strategy_plan.files and not plan.files:
        raise WizardError("the planner produced no installation artifacts")
    return plan, context


def apply_gitignore_policy(
    project_root: Path | str,
    mode: GitignoreMode,
    artifact_paths: Iterable[str],
    allow_track: Iterable[str] = (),
) -> None:
    """Apply the selected local or shared git exclusion policy."""

    root = Path(project_root).resolve()
    allow = tuple(allow_track)
    patterns = sorted({
        path for path in artifact_paths
        if path and not any(path.startswith(prefix) for prefix in allow)
    })
    _replace_managed_block(
        root / ".gitignore",
        _BACKUP_BEGIN,
        _BACKUP_END,
        [
            "ai-dev/backups/",
            "ai-dev/local-dev/",
            "ai-dev/config/ai-dev.local.env",
        ],
    )
    if mode == "local":
        exclude = root / ".git" / "info" / "exclude"
        _replace_managed_block(exclude, _GITIGNORE_BEGIN, _GITIGNORE_END, patterns)
    elif mode == "shared":
        _replace_managed_block(
            root / ".gitignore",
            _GITIGNORE_BEGIN,
            _GITIGNORE_END,
            patterns,
        )
    else:
        _remove_managed_block(
            root / ".git" / "info" / "exclude",
            _GITIGNORE_BEGIN,
            _GITIGNORE_END,
        )
        _remove_managed_block(
            root / ".gitignore",
            _GITIGNORE_BEGIN,
            _GITIGNORE_END,
        )


def apply_tracking_policy(
    project_root: Path | str,
    track_notes: bool,
    track_ai_dev: bool,
    notes_rel_path: str,
    artifact_paths: Iterable[str],
    allow_track: Iterable[str] = (),
) -> None:
    """Apply per-folder git tracking choices to .git/info/exclude only.

    "Not tracked" always writes to the machine-local exclude file; .gitignore is
    never touched by this function.
    """

    root = Path(project_root).resolve()
    allow = tuple(allow_track)
    exclude_paths: list[str] = []
    if not track_notes:
        if not any(notes_rel_path.startswith(prefix) for prefix in allow):
            exclude_paths.append(notes_rel_path)
    if not track_ai_dev:
        for path in artifact_paths:
            if path and path != notes_rel_path and not any(path.startswith(prefix) for prefix in allow):
                exclude_paths.append(path)
    exclude = root / ".git" / "info" / "exclude"
    if exclude_paths:
        _replace_managed_block(exclude, _GITIGNORE_BEGIN, _GITIGNORE_END, sorted(set(exclude_paths)))
    else:
        _remove_managed_block(exclude, _GITIGNORE_BEGIN, _GITIGNORE_END)


def remove_backup_exclusion(project_root: Path | str) -> None:
    """Remove the managed backup exclusion after a complete uninstall."""

    root = Path(project_root).resolve()
    _remove_managed_block(root / ".gitignore", _BACKUP_BEGIN, _BACKUP_END)


def git_rm_cached(
    root: Path,
    paths: Iterable[str],
    *,
    dry_run: bool = False,
) -> list[str]:
    """Remove paths from the git index (git rm --cached). Returns actually-untracked paths."""

    root = Path(root).resolve()
    untracked: list[str] = []
    path_list = [p for p in paths if p]
    if not path_list:
        return untracked
    if dry_run:
        return path_list
    # Determine if any path is a directory (needs -r flag)
    has_dir = any((root / p).is_dir() for p in path_list)
    cmd = ["git", "rm", "--cached", "--ignore-unmatch"]
    if has_dir:
        cmd.append("-r")
    cmd.extend(["--", *path_list])
    try:
        completed = subprocess.run(
            cmd,
            cwd=root,
            capture_output=True,
            text=True,
            timeout=30,
        )
    except (OSError, subprocess.SubprocessError):
        return untracked
    if completed.returncode == 0:
        untracked.extend(path_list)
        return untracked
    # Partial success: some paths may have been removed, others already untracked
    # Parse stderr for "did not match" (already untracked) vs real errors
    for p in path_list:
        if p in completed.stdout or p in completed.stderr:
            continue
        # If git reports "did not match", it was already untracked (no-op)
        untracked.append(p)
    # If nothing matched, treat all as already-untracked (no-op)
    if not untracked:
        untracked.extend(path_list)
    return untracked


def _validate_untrack_paths(
    paths: Iterable[str],
    lock: InstallLock,
) -> tuple[str, ...]:
    """Validate that each path is a known installed artifact. Raise WizardError for unknowns."""

    artifact_paths = {entry.path for entry in lock.artifacts}
    unknown = [p for p in paths if p not in artifact_paths]
    if unknown:
        raise WizardError(
            f"cannot untrack paths not owned by ai-dev: {', '.join(unknown)}. "
            f"Owned artifact paths: {', '.join(sorted(artifact_paths))}"
        )
    return tuple(paths)


def _registered_strategies() -> tuple[Any, ...]:
    from . import strategies

    del strategies
    return tuple(_strategy_instance(strategy) for strategy in registry.all())


def _strategy_instance(strategy: Any) -> Any:
    if isinstance(strategy, type):
        return strategy()
    return strategy


def _preflight(
    project_root: Path,
    old_lock: InstallLock | None,
    output_fn: OutputFunction,
) -> None:
    if not project_root.is_dir():
        raise WizardError(f"project root does not exist: {project_root}")
    if not (project_root / ".git").exists():
        raise WizardError(f"project is not a git repository: {project_root}")
    if sys_version_info() < (3, 10):
        raise WizardError("Python 3.10 or newer is required")
    output_fn(f"Preflight: git repository at {project_root}")
    output_fn(f"Preflight: Python {sys_version()}")
    output_fn(
        "Preflight: existing installation lock "
        + ("found" if old_lock is not None else "not found")
    )


def sys_version_info() -> tuple[int, int]:
    """Return the running Python version as a comparable tuple."""

    import sys

    return sys.version_info[:2]


def sys_version() -> str:
    """Return the running Python version as text."""

    import sys

    return sys.version.split()[0]


def _select_migration(
    links: tuple[LegacyLink, ...],
    config: WizardConfig,
    *,
    input_fn: InputFunction,
    output_fn: OutputFunction,
) -> tuple[LegacyLink, ...]:
    if not links:
        return ()
    output_fn("Legacy symlink installation detected:")
    for index, link in enumerate(links, start=1):
        output_fn(f"  {index}. {link.path} -> {link.target}")
    if _is_noninteractive(config):
        return links
    selected = _ask(
        input_fn,
        output_fn,
        "Migrate which legacy links? [all numbers, blank means all]: ",
    )
    numbers = _parse_numbers(selected, len(links))
    if not numbers:
        return links
    return tuple(links[number - 1] for number in numbers)


def _select_profile_language(
    config: WizardConfig,
    old_lock: InstallLock | None,
    *,
    input_fn: InputFunction,
    output_fn: OutputFunction,
) -> tuple[str, str]:
    detected = detect(config.project_root)
    profile, language = _resolved_profile_language(config, old_lock, detected)
    if _profile_selection_is_explicit(config):
        return profile, language
    answer = _ask(
        input_fn,
        output_fn,
        f"Use detected profile {profile} and language {language}? [Y/n]: ",
    ).strip().lower()
    if answer in {"n", "no"}:
        profile = _ask_choice(
            input_fn,
            output_fn,
            "Profile: ",
            KNOWN_PROFILES,
            profile,
        )
        language = _ask_choice(
            input_fn,
            output_fn,
            "Language: ",
            KNOWN_LANGUAGES,
            language,
        )
    return profile, language


def _resolved_profile_language(
    config: WizardConfig,
    old_lock: InstallLock | None,
    detected: Detection,
) -> tuple[str, str]:
    """Resolve profile and language from flags, lock, then detection."""

    profile = config.profile
    if profile is None:
        profile = old_lock.profile if old_lock is not None else detected.profile
    language = config.language
    if language is None:
        language = old_lock.language if old_lock is not None else detected.language
    return profile, language


def _is_noninteractive(config: WizardConfig) -> bool:
    """Return whether the wizard must avoid interactive questions."""

    return config.yes or config.dry_run or config.mode == "plan"


def _profile_selection_is_explicit(config: WizardConfig) -> bool:
    """Return whether profile and language require no interactive confirmation."""

    return _is_noninteractive(config) or bool(config.profile and config.language)


def _select_tools(
    available: tuple[Any, ...],
    config: WizardConfig,
    old_lock: InstallLock | None,
    *,
    input_fn: InputFunction,
    output_fn: OutputFunction,
) -> tuple[tuple[Any, ...], tuple[str, ...]]:
    by_id = {getattr(strategy, "id", ""): strategy for strategy in available}
    if config.tools is not None:
        return _select_explicit_tools(config, by_id)
    if _is_noninteractive(config):
        return _select_default_tools(available, config, old_lock, by_id)
    return _select_interactive_tools(
        available,
        config,
        old_lock,
        by_id,
        input_fn=input_fn,
        output_fn=output_fn,
    )


def _select_explicit_tools(
    config: WizardConfig,
    by_id: Mapping[str, Any],
) -> tuple[tuple[Any, ...], tuple[str, ...]]:
    """Select and validate tools supplied explicitly by the caller."""

    requested = tuple(config.tools or ())
    _validate_tool_ids(requested, by_id)
    return tuple(by_id[tool_id] for tool_id in requested), requested


def _select_default_tools(
    available: tuple[Any, ...],
    config: WizardConfig,
    old_lock: InstallLock | None,
    by_id: Mapping[str, Any],
) -> tuple[tuple[Any, ...], tuple[str, ...]]:
    """Select locked or detected tools for a non-interactive run."""

    if old_lock is not None:
        requested = tuple(old_lock.tools)
    else:
        detected = tuple(
            strategy.id
            for strategy in available
            if _detect_tool(strategy, config.project_root).present
        )
        requested = detected or tuple(by_id)
    _validate_tool_ids(requested, by_id)
    return tuple(by_id[tool_id] for tool_id in requested), requested


def _select_interactive_tools(
    available: tuple[Any, ...],
    config: WizardConfig,
    old_lock: InstallLock | None,
    by_id: Mapping[str, Any],
    *,
    input_fn: InputFunction,
    output_fn: OutputFunction,
) -> tuple[tuple[Any, ...], tuple[str, ...]]:
    """Show detected tools and resolve an interactive numbered selection."""

    output_fn("Select tools:")
    for index, strategy in enumerate(available, start=1):
        detection = _detect_tool(strategy, config.project_root)
        evidence = (
            ", ".join(detection.evidence)
            if detection.evidence
            else "not detected"
        )
        display_name = getattr(strategy, "display_name", strategy.id)
        output_fn(
            f"  {index}. {strategy.id} ({display_name}) "
            f"[{'x' if detection.present else ' '}] {evidence}"
        )
    answer = _ask(
        input_fn,
        output_fn,
        "Select tools by number: ",
    )
    numbers = _parse_numbers(answer, len(available))
    requested = tuple(available[number - 1].id for number in numbers)
    if not requested and old_lock is not None:
        requested = tuple(old_lock.tools)
    if not requested:
        raise WizardError("at least one tool must be selected")
    return tuple(by_id[tool_id] for tool_id in requested), requested


def _select_components(
    selected: tuple[Any, ...],
    config: WizardConfig,
    old_lock: InstallLock | None,
    input_fn: InputFunction,
    output_fn: OutputFunction,
) -> tuple[str, ...]:
    supported = _supported_components(selected)
    if config.components is not None:
        return tuple(sorted(set(config.components)))
    if _reuse_locked_components(config, old_lock):
        return tuple(old_lock.components) if old_lock is not None else ()
    if _is_noninteractive(config):
        return tuple(supported)
    return _select_interactive_components(
        supported,
        input_fn=input_fn,
        output_fn=output_fn,
    )


def _supported_components(selected: tuple[Any, ...]) -> list[str]:
    """Return the sorted component names supported by selected strategies."""

    return sorted(
        {
            component
            for strategy in selected
            for component in getattr(strategy, "supported_components", ())
        }
    )


def _reuse_locked_components(
    config: WizardConfig,
    old_lock: InstallLock | None,
) -> bool:
    """Return whether an update should retain the locked component set."""

    return old_lock is not None and (
        config.mode == "update" or config.dry_run
    )


def _select_interactive_components(
    supported: list[str],
    *,
    input_fn: InputFunction,
    output_fn: OutputFunction,
) -> tuple[str, ...]:
    """Resolve an interactive numbered component selection."""

    output_fn("Select components:")
    for index, component in enumerate(supported, start=1):
        output_fn(f"  {index}. {component}")
    answer = _ask(
        input_fn,
        output_fn,
        "Select components by number (blank means all): ",
    ).strip()
    if not answer:
        return tuple(supported)
    numbers = _parse_numbers(answer, len(supported))
    return tuple(sorted({supported[number - 1] for number in numbers}))


def _collect_options(
    selected: tuple[Any, ...],
    config: WizardConfig,
    input_fn: InputFunction,
    output_fn: OutputFunction,
) -> dict[str, str]:
    values = dict(config.options)
    for strategy in selected:
        for option in getattr(strategy, "options", lambda: [])():
            if option.id in values:
                continue
            if _is_noninteractive(config):
                values[option.id] = option.default
                continue
            output_fn(f"{option.prompt} [{option.default}]: ")
            answer = input_fn("").strip()
            if not answer:
                answer = option.default
            if option.choices:
                answer = _choice_value(answer, option.choices)
            values[option.id] = answer
    return values


def _ask_yes_no(
    input_fn: InputFunction,
    output_fn: OutputFunction,
    prompt: str,
    default: bool = True,
) -> bool:
    """Ask a yes/no question, defaulting to ``default`` on an empty answer."""

    suffix = " [Y/n]:" if default else " [y/N]:"
    answer = _ask(input_fn, output_fn, prompt + suffix).strip().lower()
    if not answer:
        return default
    return answer in {"y", "yes"}


def _select_tracking(
    config: WizardConfig,
    old_lock: InstallLock | None,
    input_fn: InputFunction,
    output_fn: OutputFunction,
) -> tuple[bool, bool]:
    """Resolve whether the notes folder and the ai-dev/ folder are git-tracked.

    Both default to tracked (preserving today's behavior). An explicit flag wins;
    on update, a stored lock value is reused when no flag is given. "Not tracked"
    always resolves to .git/info/exclude, never .gitignore.
    """

    if config.gitignore is not None:
        return True, True
    if config.track_notes is not None:
        track_notes = config.track_notes
    elif old_lock is not None:
        track_notes = old_lock.track_notes
    else:
        track_notes = True
    if config.track_ai_dev is not None:
        track_ai_dev = config.track_ai_dev
    elif old_lock is not None:
        track_ai_dev = old_lock.track_ai_dev
    else:
        track_ai_dev = True
    return track_notes, track_ai_dev


def _select_gitignore(
    config: WizardConfig,
    old_lock: InstallLock | None,
    input_fn: InputFunction,
    output_fn: OutputFunction,
) -> GitignoreMode:
    if config.gitignore is not None:
        return config.gitignore
    if _is_noninteractive(config):
        return old_lock.gitignore if old_lock is not None else "local"
    default = old_lock.gitignore if old_lock is not None else "local"
    output_fn("Git policy:")
    output_fn("  1. Commit installed files")
    output_fn("  2. Exclude installed files locally (default)")
    output_fn("  3. Exclude installed files in shared .gitignore")
    answer = _ask(input_fn, output_fn, "Choose git policy [2]: ").strip()
    choices = {"1": "no", "2": "local", "3": "shared"}
    selected = choices.get(answer, default)
    if selected not in {"no", "local", "shared"}:
        selected = "local"
    return selected


def _select_allow_track(
    config: WizardConfig,
    old_lock: InstallLock | None,
) -> tuple[str, ...]:
    """Resolve allow_track from flag → stored lock → empty default."""

    if config.allow_track:
        return config.allow_track
    if old_lock is not None and old_lock.allow_track:
        return old_lock.allow_track
    return ()


def _detect_tool(strategy: Any, project_root: Path) -> Detection:
    try:
        return strategy.detect(project_root)
    except Exception:
        return Detection(False, [f"detection failed for {getattr(strategy, 'id', '')}"])


def _validate_tool_ids(requested: tuple[str, ...], by_id: Mapping[str, Any]) -> None:
    unknown = [tool_id for tool_id in requested if tool_id not in by_id]
    if unknown:
        raise WizardError(f"unknown tool ids: {', '.join(unknown)}")


def _ask(
    input_fn: InputFunction,
    output_fn: OutputFunction,
    prompt: str,
) -> str:
    output_fn(prompt.rstrip())
    return input_fn("")


def _ask_choice(
    input_fn: InputFunction,
    output_fn: OutputFunction,
    label: str,
    choices: tuple[str, ...],
    default: str,
) -> str:
    output_fn(label)
    for index, choice in enumerate(choices, start=1):
        output_fn(f"  {index}. {choice}")
    answer = _ask(input_fn, output_fn, f"Choose [1]: ").strip()
    if not answer:
        return default
    number = _parse_numbers(answer, len(choices))
    if number:
        return choices[number[0] - 1]
    if answer in choices:
        return answer
    return default


def _choice_value(answer: str, choices: tuple[str, ...]) -> str:
    if answer in choices:
        return answer
    numbers = _parse_numbers(answer, len(choices))
    if numbers:
        return choices[numbers[0] - 1]
    return choices[0]


def _parse_numbers(answer: str, maximum: int) -> tuple[int, ...]:
    numbers: list[int] = []
    for token in answer.replace(",", " ").split():
        try:
            number = int(token)
        except ValueError:
            continue
        if 1 <= number <= maximum and number not in numbers:
            numbers.append(number)
    return tuple(sorted(numbers))


def _show_plan(
    evaluation: ExecutionResult,
    limitations: list[str],
    output_fn: OutputFunction,
    plan: InstallPlan,
) -> None:
    output_fn("Plan:")
    partial_paths = {
        planned.path for planned in plan.regions
    } | {
        planned.path for planned in plan.json_keys
    }
    if evaluation.changes:
        for change in evaluation.changes:
            action = change.action
            if action in {"created", "updated"} and change.path in partial_paths:
                action = "merge"
            output_fn(f"  {action:14} {change.path}")
    else:
        output_fn("  no changes")
    for limitation in limitations:
        output_fn(f"Limitation: {limitation}")
    for change in evaluation.changes:
        if change.action == "conflict":
            output_fn(f"Conflict: {change.path}")


def _show_diffs(diffs: tuple[str, ...], output_fn: OutputFunction) -> None:
    if not diffs:
        output_fn("Unified diff: no differences")
        return
    for diff in diffs:
        output_fn("Unified diff:")
        output_fn(diff.rstrip())


def _show_post_install(
    selected: tuple[Any, ...],
    context: InstallContext,
    output_fn: OutputFunction,
) -> None:
    for strategy in selected:
        notes = getattr(strategy, "post_install_notes", lambda _context: [])
        for note in notes(context):
            output_fn(f"Note: {note}")


def _limitations(selected: tuple[Any, ...], context: InstallContext) -> list[str]:
    limitations: list[str] = []
    for strategy in selected:
        strategy_limitations = getattr(strategy, "limitations", lambda _context: [])
        for limitation in strategy_limitations(context):
            limitations.append(str(limitation))
    return limitations


def _plan_paths(plan: InstallPlan) -> tuple[str, ...]:
    paths = [planned.path for planned in plan.files]
    paths.extend(planned.path for planned in plan.regions)
    paths.extend(planned.path for planned in plan.json_keys)
    return tuple(sorted(set(paths)))


def _toolkit_version(toolkit_root: Path) -> tuple[str, str]:
    version_file = toolkit_root / "VERSION"
    version = (
        version_file.read_text(encoding="utf-8").strip()
        if version_file.is_file()
        else ""
    )
    commit = ""
    try:
        completed = subprocess.run(
            ["git", "-C", str(toolkit_root), "rev-parse", "--short", "HEAD"],
            check=False,
            capture_output=True,
            text=True,
            timeout=10,
        )
        if completed.returncode == 0:
            commit = completed.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        commit = ""
    return version, commit


def _replace_managed_block(
    path: Path,
    begin: str,
    end: str,
    patterns: list[str],
) -> None:
    original = path.read_text(encoding="utf-8") if path.is_file() else ""
    block = begin + "\n" + "\n".join(patterns) + ("\n" if patterns else "") + end
    if begin in original and end in original:
        start = original.index(begin)
        finish = original.index(end, start) + len(end)
        updated = original[:start] + block + original[finish:]
    elif original:
        separator = "\n" if original.endswith("\n") else "\n\n"
        updated = original + separator + block + "\n"
    else:
        updated = block + "\n"
    if updated != original:
        atomic_write_bytes(path, updated.encode("utf-8"), 0o644)


def _remove_managed_block(path: Path, begin: str, end: str) -> None:
    if not path.is_file():
        return
    original = path.read_text(encoding="utf-8")
    if begin not in original or end not in original:
        return
    start = original.index(begin)
    finish = original.index(end, start) + len(end)
    updated = original[:start] + original[finish:]
    updated = updated.rstrip() + "\n" if updated.strip() else ""
    atomic_write_bytes(path, updated.encode("utf-8"), 0o644)
