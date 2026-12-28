"""Command-line interface for the ai-dev installer."""

import argparse
import json
import os
import shutil
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from . import strategies
from .context import InstallContext
from .detect import KNOWN_LANGUAGES, KNOWN_PROFILES
from .distroot import resolve_toolkit_root
from .executor import Change, ExecutionResult, Executor, JsoncRewriteRefused
from .lock import InstallLock, LockError, LockStore, hash_bytes
from .render.jsonc import parse_jsonc
from .plan import PlanConflict
from .registry import registry
from .wizard import (
    WizardConfig,
    WizardError,
    WizardResult,
    apply_gitignore_policy,
    build_install_plan,
    remove_backup_exclusion,
    run_wizard,
)


def build_parser() -> argparse.ArgumentParser:
    """Build the ai-dev command-line parser."""

    common = argparse.ArgumentParser(add_help=False, argument_default=argparse.SUPPRESS)
    common.add_argument(
        "--tools",
        metavar="IDS",
        help="comma-separated tools: copilot,kilo,opencode,antigravity,cursor,claude",
    )
    common.add_argument(
        "--components",
        metavar="IDS",
        help="comma-separated components: agents,skills,rules,hooks,mcp,commands",
    )
    common.add_argument(
        "--profile",
        choices=KNOWN_PROFILES,
        help="project profile override",
    )
    common.add_argument(
        "--language",
        choices=KNOWN_LANGUAGES,
        help="project language override",
    )
    common.add_argument(
        "--gitignore",
        nargs="?",
        const="local",
        choices=("local", "shared"),
        help="exclude installed files locally or in shared .gitignore",
    )
    common.add_argument(
        "--track-notes",
        choices=("yes", "no"),
        help="track the project notes folder in git (default: yes)",
    )
    common.add_argument(
        "--track-ai-dev",
        choices=("yes", "no"),
        help="track the rendered ai-dev/ folder in git (default: yes)",
    )
    common.add_argument(
        "--allow-track",
        metavar="PATH",
        action="append",
        dest="allow_track",
        help="allow tracking of a specific installed artifact path or folder prefix "
        "(repeatable); removes matched paths from the git-exclude block",
    )
    common.add_argument(
        "--untrack",
        metavar="PATH",
        action="append",
        dest="untrack",
        help="remove a currently-tracked installed artifact from git (git rm --cached) "
        "and add it to the exclude block (repeatable)",
    )
    common.add_argument(
        "--untrack-all",
        action="store_true",
        dest="untrack_all",
        help="untrack all ai-dev-installed files from git at once (git rm --cached on every "
        "artifact path in the lock), then exclude them all",
    )
    common.add_argument("--yes", action="store_true", help="accept confirmations")
    common.add_argument(
        "--dry-run",
        action="store_true",
        help="show changes without writing",
    )
    common.add_argument(
        "--json",
        action="store_true",
        help="emit machine-readable JSON",
    )
    common.add_argument(
        "--force",
        action="store_true",
        help="replace unowned files",
    )
    common.add_argument(
        "--theirs",
        action="store_true",
        help="prefer toolkit content on conflict",
    )
    common.add_argument(
        "--rewrite-jsonc",
        action="store_true",
        help="allow JSONC comments to be discarded during rewrite",
    )

    parser = argparse.ArgumentParser(
        prog="ai-dev",
        description="Install and manage project-scoped ai-dev configuration.",
        parents=[common],
    )
    parser.set_defaults(
        tools=None,
        components=None,
        profile=None,
        language=None,
        gitignore=None,
        yes=False,
        dry_run=False,
        json=False,
        force=False,
        theirs=False,
        rewrite_jsonc=False,
        track_notes=None,
        track_ai_dev=None,
        allow_track=None,
        untrack=None,
        untrack_all=False,
    )
    commands = parser.add_subparsers(dest="command", required=True)
    command_help = {
        "init": "run the interactive installation wizard",
        "update": "re-render installed artifacts from the current toolkit",
        "verify": "check installed artifacts for drift",
        "uninstall": "remove artifacts owned by ai-dev",
        "plan": "show planned artifact changes without writing",
        "list-tools": "list registered installation strategies",
        "doctor": "check the installer runtime and toolkit",
    }
    for command, help_text in command_help.items():
        aliases = ["check"] if command == "verify" else []
        subparser = commands.add_parser(
            command,
            aliases=aliases,
            help=help_text,
            description=help_text,
            parents=[common],
        )
        subparser.set_defaults(command=command)
        if command == "uninstall":
            subparser.add_argument(
                "--tool",
                metavar="ID",
                help="remove only one tool's ownership",
            )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the command-line interface and return its exit code."""

    parser = build_parser()
    arguments = parser.parse_args(argv)
    try:
        if arguments.command == "list-tools":
            return _list_tools(arguments)
        if arguments.command == "doctor":
            return _doctor(arguments)
        if arguments.command in {"verify", "check"}:
            return _verify(arguments)
        if arguments.command == "uninstall":
            return _uninstall(arguments)
        return _install(arguments)
    except (
        WizardError,
        LockError,
        PlanConflict,
        JsoncRewriteRefused,
        OSError,
        ValueError,
    ) as error:
        _print_error(arguments, error)
        return 1


def _install(arguments: argparse.Namespace) -> int:
    project_root = Path.cwd().resolve()
    toolkit_root = resolve_toolkit_root()
    old_lock = LockStore(project_root).load()
    command = arguments.command
    if arguments.gitignore is not None and (
        arguments.track_notes is not None
        or arguments.track_ai_dev is not None
        or arguments.allow_track is not None
        or arguments.untrack is not None
        or arguments.untrack_all
    ):
        raise WizardError(
            "--gitignore and --track-notes/--track-ai-dev/--allow-track/--untrack/"
            "--untrack-all are mutually exclusive; use one or the other"
        )
    mode = "update" if command == "update" else "init"
    dry_run = bool(arguments.dry_run)
    if command == "plan":
        mode = "update" if old_lock is not None else "init"
        dry_run = True
    config = WizardConfig(
        project_root=project_root,
        toolkit_root=toolkit_root,
        mode=mode,
        tools=_csv(arguments.tools),
        components=_csv(arguments.components),
        profile=arguments.profile,
        language=arguments.language,
        gitignore=arguments.gitignore,
        track_notes=_yes_no(arguments.track_notes),
        track_ai_dev=_yes_no(arguments.track_ai_dev),
        allow_track=tuple(arguments.allow_track or []),
        untrack=tuple(arguments.untrack or []),
        untrack_all=bool(arguments.untrack_all),
        yes=bool(arguments.yes),
        dry_run=dry_run,
        json_output=bool(arguments.json),
        force=bool(arguments.force),
        theirs=bool(arguments.theirs),
        rewrite_jsonc=bool(arguments.rewrite_jsonc),
    )
    output = _json_output if arguments.json else print
    result = run_wizard(config, output_fn=output)
    if arguments.json:
        payload = result.to_dict()
        payload["command"] = command
        print(json.dumps(payload, sort_keys=True))
    return result.exit_code


def _verify(arguments: argparse.Namespace) -> int:
    project_root = Path.cwd().resolve()
    toolkit_root = resolve_toolkit_root()
    lock = LockStore(project_root).load()
    if lock is None:
        raise WizardError("verify requires an existing ai-dev/install.lock.json")
    selected = _selected_strategies(lock.tools)
    config = WizardConfig(
        project_root=project_root,
        toolkit_root=toolkit_root,
        mode="update",
        tools=lock.tools,
        components=lock.components,
        profile=lock.profile,
        language=lock.language,
        gitignore=lock.gitignore,
        yes=True,
    )
    plan, context = build_install_plan(
        config,
        selected,
        lock.tools,
        lock.components,
        lock.profile,
        lock.language,
        lock.gitignore,
        {},
    )
    execution = Executor(project_root).execute(
        plan,
        mode="check",
        old_lock=lock,
    )
    findings = _strategy_findings(selected, context, lock)
    exit_code = _verification_exit_code(execution, findings)
    if arguments.json:
        payload = {
            "command": "verify",
            "exit_code": exit_code,
            "drift": exit_code,
            "changes": [
                {
                    "path": change.path,
                    "action": change.action,
                    "detail": change.detail,
                    "owners": list(change.owners),
                }
                for change in execution.changes
            ],
            "findings": findings,
        }
        print(json.dumps(payload, sort_keys=True))
    else:
        if execution.changes:
            for change in execution.changes:
                print(f"{change.action:14} {change.path}")
        for finding in findings:
            print(f"{finding['severity']:14} {finding['path']} {finding['message']}")
        print("No drift." if exit_code == 0 else "Drift detected.")
    return exit_code


def _strategy_findings(
    selected: tuple[Any, ...],
    context: InstallContext,
    lock: InstallLock,
) -> list[dict[str, str]]:
    """Collect tool-specific verification findings."""

    findings: list[dict[str, str]] = []
    for strategy in selected:
        verify = getattr(strategy, "verify", lambda _context, _lock: [])
        for finding in verify(context, lock):
            findings.append(
                {
                    "path": getattr(finding, "path", ""),
                    "severity": getattr(finding, "severity", "warning"),
                    "message": getattr(finding, "message", str(finding)),
                }
            )
    return findings


def _verification_exit_code(
    execution: ExecutionResult,
    findings: list[dict[str, str]],
) -> int:
    """Return one for executor drift or tool-specific findings."""

    if execution.exit_code:
        return 1
    if findings:
        return 1
    return 0


def _uninstall(arguments: argparse.Namespace) -> int:
    project_root = Path.cwd().resolve()
    store = LockStore(project_root)
    old_lock = store.load()
    if old_lock is None:
        _print_nothing_to_uninstall(arguments)
        return 0
    tool = arguments.tool
    _validate_uninstall_tool(tool, old_lock)
    preexisting_backups = _backup_artifact_paths(project_root)
    execution = Executor(project_root).uninstall(
        tool=tool,
        rewrite_jsonc=bool(arguments.rewrite_jsonc),
    )
    new_lock = store.load()
    execution, new_lock = _remove_last_tool_runtime(
        project_root,
        old_lock,
        tool,
        store,
        execution,
        new_lock,
    )
    removed_paths = _remove_empty_managed_files(
        project_root,
        old_lock,
        tool,
        execution,
        preexisting_backups,
    )
    _remove_empty_artifact_directories(project_root, old_lock, removed_paths)
    if new_lock is None:
        wiring_changes = _remove_harness_wiring(project_root)
        execution = ExecutionResult(
            changes=execution.changes + wiring_changes,
            exit_code=execution.exit_code,
            diffs=execution.diffs,
        )
    _apply_uninstall_policy(project_root, new_lock)
    _print_uninstall_result(arguments, execution)
    return execution.exit_code


def _print_nothing_to_uninstall(arguments: argparse.Namespace) -> None:
    """Report an uninstall request when no installation lock exists."""

    if arguments.json:
        print(
            json.dumps(
                {"command": "uninstall", "exit_code": 0, "changes": []},
                sort_keys=True,
            )
        )
    else:
        print("Nothing to uninstall.")


def _validate_uninstall_tool(
    tool: str | None,
    old_lock: InstallLock,
) -> None:
    """Reject an uninstall request for a tool that is not installed."""

    if tool is not None and tool not in old_lock.tools:
        raise WizardError(f"tool {tool!r} is not installed")


def _remove_last_tool_runtime(
    project_root: Path,
    old_lock: InstallLock,
    tool: str | None,
    store: LockStore,
    execution: ExecutionResult,
    new_lock: InstallLock | None,
) -> tuple[ExecutionResult, InstallLock | None]:
    """Remove the shared runtime when its final installed tool is removed."""

    remaining_tools = tuple(name for name in old_lock.tools if name != tool)
    if tool is None or remaining_tools:
        return execution, new_lock
    runtime_changes = _remove_shared_runtime(project_root, old_lock)
    execution = ExecutionResult(
        changes=execution.changes + runtime_changes,
        exit_code=execution.exit_code,
        diffs=execution.diffs,
    )
    if store.path.exists():
        store.path.unlink()
    return execution, None


def _apply_uninstall_policy(
    project_root: Path,
    new_lock: InstallLock | None,
) -> None:
    """Apply the git exclusion and runtime cleanup policy after uninstall."""

    if new_lock is None:
        apply_gitignore_policy(project_root, "no", ())
        remove_backup_exclusion(project_root)
        _remove_empty_runtime(project_root)
        return
    apply_gitignore_policy(
        project_root,
        new_lock.gitignore,
        (entry.path for entry in new_lock.artifacts),
    )


def _print_uninstall_result(
    arguments: argparse.Namespace,
    execution: ExecutionResult,
) -> None:
    """Print the machine-readable or human-readable uninstall result."""

    if arguments.json:
        payload = {
            "command": "uninstall",
            "exit_code": execution.exit_code,
            "changes": [
                {
                    "path": change.path,
                    "action": change.action,
                    "detail": change.detail,
                    "owners": list(change.owners),
                }
                for change in execution.changes
            ],
        }
        print(json.dumps(payload, sort_keys=True))
        return
    for change in execution.changes:
        if change.action == "removed":
            print(f"{change.action:14} {change.path}")
        else:
            print(f"{change.action:14} {change.path}  ({change.detail})")
    print("Uninstall complete.")


def _list_tools(arguments: argparse.Namespace) -> int:
    project_root = Path.cwd().resolve()
    payload: list[dict[str, Any]] = []
    for strategy in registry.all():
        instance = strategy() if isinstance(strategy, type) else strategy
        try:
            detection = instance.detect(project_root)
            present = bool(detection.present)
            evidence = list(detection.evidence)
        except Exception:
            present = False
            evidence = [f"detection failed for {strategy.id}"]
        payload.append(
            {
                "id": instance.id,
                "display_name": getattr(instance, "display_name", instance.id),
                "present": present,
                "evidence": evidence,
            }
        )
    if arguments.json:
        print(json.dumps({"tools": payload}, sort_keys=True))
        return 0
    if not payload:
        print("No tools registered.")
        return 0
    for item in payload:
        state = "detected" if item["present"] else "not detected"
        evidence = "; ".join(item["evidence"])
        print(f"{item['id']}\t{item['display_name']}\t{state}\t{evidence}")
    return 0


def _doctor(arguments: argparse.Namespace) -> int:
    project_root = Path.cwd().resolve()
    toolkit_root = resolve_toolkit_root()
    version, commit = _toolkit_version(toolkit_root)
    runtime_path = project_root / "ai-dev"
    guard_root = toolkit_root / "dev-tools" / "core" / "hooks"
    dialects = ("copilot", "claude", "cursor", "antigravity", "plugin-json")
    checks: list[dict[str, Any]] = []
    for dialect in dialects:
        general = _guard_self_test(
            guard_root / "aidev-guards.py",
            dialect,
            project_root,
            _general_payload(dialect, project_root),
        )
        planner = _guard_self_test(
            guard_root / "aidev-planner-guard.py",
            dialect,
            project_root,
            _planner_payload(dialect, project_root),
        )
        checks.append({"dialect": dialect, "guard": general})
        checks.append({"dialect": dialect, "planner_guard": planner})
    passed = all(
        result.get("passed") is True
        for check in checks
        for name, result in check.items()
        if name != "dialect"
    )
    exit_code = 0 if passed else 1
    payload = {
        "command": "doctor",
        "exit_code": exit_code,
        "python": sys.version.split()[0],
        "runtime_path": str(runtime_path),
        "runtime_exists": runtime_path.is_dir(),
        "toolkit_root": str(toolkit_root),
        "toolkit_version": version,
        "toolkit_commit": commit,
        "checks": checks,
    }
    if arguments.json:
        print(json.dumps(payload, sort_keys=True))
    else:
        print(f"Python: {payload['python']}")
        print(f"Runtime path: {payload['runtime_path']}")
        print(f"Toolkit version: {version} ({commit})")
        for check in checks:
            dialect = check["dialect"]
            for name, result in check.items():
                if name == "dialect":
                    continue
                status = "ok" if result.get("passed") else "failed"
                print(f"{dialect:12} {name:14} {status}")
    return exit_code


def _json_output(message: str) -> None:
    """Suppress human-readable wizard output in JSON mode."""

    del message


def _selected_strategies(tool_ids: tuple[str, ...]) -> tuple[Any, ...]:
    selected: list[Any] = []
    missing: list[str] = []
    for tool_id in tool_ids:
        strategy = registry.get(tool_id)
        if strategy is None:
            missing.append(tool_id)
        else:
            selected.append(strategy() if isinstance(strategy, type) else strategy)
    if missing:
        raise WizardError(f"tool strategies are not registered: {', '.join(missing)}")
    return tuple(selected)


def _yes_no(value: str | None) -> bool | None:
    if value is None:
        return None
    return value == "yes"


def _csv(value: str | None) -> tuple[str, ...] | None:
    if value is None:
        return None
    return tuple(item.strip() for item in value.split(",") if item.strip())


def run() -> None:
    """Zero-argument entry point used by the npm launcher and (later) a console-script."""

    raise SystemExit(main())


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


def _guard_self_test(
    script: Path,
    dialect: str,
    project_root: Path,
    payload: dict[str, Any],
) -> dict[str, Any]:
    if not script.is_file():
        return {"passed": False, "error": f"guard script is missing: {script}"}
    try:
        completed = subprocess.run(
            [sys.executable, str(script), "--dialect", dialect],
            input=json.dumps(payload),
            check=False,
            capture_output=True,
            text=True,
            cwd=project_root,
            timeout=15,
        )
    except (OSError, subprocess.SubprocessError) as error:
        return {"passed": False, "error": str(error)}
    passed = completed.returncode == 0 and _contains_deny(completed.stdout)
    return {
        "passed": passed,
        "exit_code": completed.returncode,
        "output": completed.stdout.strip(),
        "error": completed.stderr.strip(),
    }


def _general_payload(dialect: str, project_root: Path) -> dict[str, Any]:
    if dialect == "copilot":
        return {
            "toolName": "bash",
            "toolArgs": {"command": "git add -A"},
            "cwd": str(project_root),
        }
    if dialect == "antigravity":
        return {
            "toolCall": {"name": "run_command", "args": {"CommandLine": "git add -A"}},
            "cwd": str(project_root),
        }
    if dialect == "plugin-json":
        return {
            "tool": "bash",
            "args": {"command": "git add -A"},
            "cwd": str(project_root),
        }
    return {
        "tool_name": "run_in_terminal",
        "tool_input": {"command": "git add -A"},
        "cwd": str(project_root),
    }


def _planner_payload(dialect: str, project_root: Path) -> dict[str, Any]:
    target = str(project_root / "outside-planner-notes.txt")
    if dialect == "copilot":
        return {
            "toolName": "Write",
            "toolArgs": {"filePath": target, "content": "x"},
            "cwd": str(project_root),
        }
    if dialect == "antigravity":
        return {
            "toolCall": {
                "name": "write_file",
                "args": {"filePath": target, "content": "x"},
            },
            "cwd": str(project_root),
        }
    if dialect == "plugin-json":
        return {
            "tool": "write_file",
            "args": {"filePath": target, "content": "x"},
            "cwd": str(project_root),
        }
    return {
        "tool_name": "write_file",
        "tool_input": {"filePath": target, "content": "x"},
        "cwd": str(project_root),
    }


def _contains_deny(output: str) -> bool:
    try:
        payload = json.loads(output)
    except json.JSONDecodeError:
        return False
    return _contains_value(payload, "deny")


def _contains_value(value: Any, expected: str) -> bool:
    if isinstance(value, dict):
        return any(_contains_value(item, expected) for item in value.values())
    if isinstance(value, list):
        return any(_contains_value(item, expected) for item in value)
    return value == expected


def _remove_shared_runtime(
    project_root: Path,
    old_lock: InstallLock,
) -> tuple[Change, ...]:
    """Remove unmodified runtime files after the final tool is uninstalled."""

    changes: list[Change] = []
    for entry in old_lock.artifacts:
        if not entry.path.startswith("ai-dev/") or "runtime" not in entry.owners:
            continue
        path = project_root / entry.path
        if not path.is_file():
            continue
        if entry.kind == "file" and hash_bytes(path.read_bytes()) == entry.sha256:
            path.unlink()
            changes.append(
                Change(
                    entry.path,
                    "removed",
                    "runtime ownership removed",
                    entry.owners,
                )
            )
        else:
            changes.append(
                Change(
                    entry.path,
                    "orphan-modified",
                    "modified runtime file was kept",
                    entry.owners,
                )
            )
    return tuple(changes)


def _remove_harness_wiring(project_root: Path) -> tuple[Change, ...]:
    """Remove the wiring files that pointed into the runtime that just went away."""

    changes: list[Change] = []
    dgit = project_root / "dgit.sh"
    if dgit.is_symlink() and dgit.readlink().as_posix().startswith("ai-dev/"):
        dgit.unlink()
        changes.append(Change("dgit.sh", "removed", "link into the removed runtime", ()))
    for name in ("docker-compose.override.yaml", "docker-compose.override.ub.yaml"):
        path = project_root / name
        if not path.is_file():
            continue
        changes.append(
            Change(
                name,
                "orphan-modified",
                "kept: it may hold project extras, remove it by hand",
                (),
            )
        )
    return tuple(changes)


def _remove_empty_managed_files(
    project_root: Path,
    old_lock: InstallLock,
    tool: str | None,
    execution: ExecutionResult,
    preexisting_backups: set[str],
) -> set[str]:
    """Remove empty merged files that ai-dev created during installation."""

    modified = {
        change.path
        for change in execution.changes
        if change.action == "orphan-modified"
    }
    removed: set[str] = set()
    for entry in old_lock.artifacts:
        if entry.kind not in {"region", "json"}:
            continue
        if not _ownership_removed(entry, tool):
            continue
        if entry.path in modified or entry.path in preexisting_backups:
            continue
        path = project_root / entry.path
        if not path.is_file() or not _is_empty_managed_file(path, entry.kind):
            continue
        path.unlink()
        removed.add(entry.path)
    return removed


def _ownership_removed(entry: InstallLock, tool: str | None) -> bool:
    """Return whether uninstalling a tool removes all ownership of an entry."""

    if tool is None:
        return True
    return entry.owners == (tool,)


def _is_empty_managed_file(path: Path, kind: str) -> bool:
    """Return whether a merged file contains no user content."""

    text = path.read_text(encoding="utf-8")
    if kind == "region":
        return not text.strip()
    document = parse_jsonc(text)
    return not document.has_comments and document.data == {}


def _backup_artifact_paths(project_root: Path) -> set[str]:
    """Return artifact paths that have a backup from an earlier installation step."""

    backup_root = project_root / "ai-dev" / "backups"
    if not backup_root.is_dir():
        return set()
    paths: set[str] = set()
    for path in backup_root.rglob("*"):
        if not path.is_file():
            continue
        parts = path.relative_to(backup_root).parts
        if len(parts) > 1:
            paths.add("/".join(parts[1:]))
    return paths


def _remove_empty_artifact_directories(
    project_root: Path,
    old_lock: InstallLock,
    removed_paths: set[str],
) -> None:
    """Remove directories that became empty after uninstalling ai-dev artifacts."""

    candidates = {entry.path for entry in old_lock.artifacts} | removed_paths
    for artifact_path in candidates:
        directory = (project_root / artifact_path).parent
        while directory != project_root and project_root in directory.parents:
            try:
                directory.rmdir()
            except OSError:
                break
            directory = directory.parent


def _remove_empty_runtime(project_root: Path) -> None:
    runtime = project_root / "ai-dev"
    backups = runtime / "backups"
    if backups.is_dir():
        shutil.rmtree(backups)
    _remove_untracked_empty_gitignore(project_root)
    if not runtime.is_dir():
        return
    for path in sorted(
        runtime.rglob("*"),
        key=lambda item: len(item.parts),
        reverse=True,
    ):
        if path.is_dir() and not path.is_symlink():
            try:
                path.rmdir()
            except OSError:
                pass
    try:
        runtime.rmdir()
    except OSError:
        pass


def _remove_untracked_empty_gitignore(project_root: Path) -> None:
    gitignore = project_root / ".gitignore"
    if not gitignore.is_file() or gitignore.read_text(encoding="utf-8").strip():
        return
    try:
        completed = subprocess.run(
            [
                "git",
                "-C",
                str(project_root),
                "ls-files",
                "--error-unmatch",
                ".gitignore",
            ],
            check=False,
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return
    if completed.returncode != 0:
        gitignore.unlink()


def _print_error(arguments: argparse.Namespace, error: Exception) -> None:
    if getattr(arguments, "json", False):
        print(
            json.dumps(
                {
                    "command": getattr(arguments, "command", "ai-dev"),
                    "error": str(error),
                },
                sort_keys=True,
            )
        )
    else:
        print(f"ai-dev: {error}", file=sys.stderr)
