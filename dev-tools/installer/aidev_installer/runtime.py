"""Copy model of the project runtime folder."""

import json
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .context import InstallContext
from .plan import FileArtifact

RUNTIME_ROOT = "ai-dev"
RUNTIME_MODEL_PATH = "agent-kit/model/runtime.json"
TEMPLATES_DIR = "dev-tools/core/templates"


@dataclass(frozen=True)
class RuntimeModel:
    """Copy set of the project runtime folder."""

    schema_version: int = 1
    components: dict[str, Any] = None
    hooks: tuple[dict[str, Any], ...] = ()
    config: tuple[dict[str, Any], ...] = ()
    project_owned: tuple[dict[str, Any], ...] = ()
    state: dict[str, Any] = None
    notes: dict[str, Any] = None
    excluded: tuple[str, ...] = ()
    machine_prerequisites: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "components", dict(self.components or {}))
        object.__setattr__(self, "state", dict(self.state or {}))
        object.__setattr__(self, "notes", dict(self.notes or {}))


def load_runtime_model(toolkit_root: Path) -> RuntimeModel:
    """Load the runtime copy model from the canonical model folder."""

    path = Path(toolkit_root) / RUNTIME_MODEL_PATH
    data = json.loads(path.read_text(encoding="utf-8"))
    return RuntimeModel(
        schema_version=int(data.get("schema_version", 1)),
        components=data.get("components", {}),
        hooks=tuple(data.get("hooks", ())),
        config=tuple(data.get("config", ())),
        project_owned=tuple(data.get("project_owned", ())),
        state=data.get("state", {}),
        notes=data.get("notes", {}),
        excluded=tuple(data.get("excluded", ())),
        machine_prerequisites=tuple(data.get("machine_prerequisites", ())),
    )


def component_enabled(spec: dict[str, Any], ctx: InstallContext) -> bool:
    """Return whether a runtime component applies to this installation."""

    if spec.get("always"):
        return True
    if not _components_match(spec, ctx):
        return False
    if not _profiles_match(spec, ctx):
        return False
    if not _languages_match(spec, ctx):
        return False
    return _options_match(spec, ctx)


def _components_match(spec: dict[str, Any], ctx: InstallContext) -> bool:
    components = spec.get("components")
    return not components or set(components).issubset(ctx.components)


def _profiles_match(spec: dict[str, Any], ctx: InstallContext) -> bool:
    profiles = spec.get("profiles")
    return not profiles or ctx.profile in profiles


def _languages_match(spec: dict[str, Any], ctx: InstallContext) -> bool:
    languages = spec.get("languages")
    return not languages or ctx.language in languages


def _options_match(spec: dict[str, Any], ctx: InstallContext) -> bool:
    options = spec.get("options")
    return not options or all(ctx.options.get(key) == value for key, value in options.items())


def state_home(ctx: InstallContext) -> Path:
    """Return the machine state home of this project."""

    configured = ctx.options.get("state_home")
    if configured:
        return Path(configured)
    return Path(ctx.project_root) / RUNTIME_ROOT / "local-dev"


def notes_dir(ctx: InstallContext) -> Path:
    """Return the project-local story notes folder of the runtime."""

    project = ctx.options.get("project") or Path(ctx.project_root).name
    return Path(ctx.project_root) / RUNTIME_ROOT / "projects-dev-notes" / project


def runtime_artifacts(ctx: InstallContext) -> list[FileArtifact]:
    """Return the artifacts that build the project runtime folder."""

    model = load_runtime_model(Path(ctx.toolkit_root))
    toolkit_root = Path(ctx.toolkit_root)
    artifacts: list[FileArtifact] = []

    for name, spec in sorted(model.components.items()):
        if not component_enabled(spec, ctx):
            continue
        for entry in spec.get("files", ()):
            artifacts.append(_file_artifact(toolkit_root, entry, RUNTIME_ROOT))
        for tree in spec.get("trees", ()):
            artifacts.extend(_tree_artifacts(toolkit_root, tree, RUNTIME_ROOT))

    for entry in model.hooks:
        artifacts.append(_file_artifact(toolkit_root, entry, f"{RUNTIME_ROOT}/hooks", basename_only=True))
    for entry in model.config:
        artifacts.append(_file_artifact(toolkit_root, entry, f"{RUNTIME_ROOT}/config", basename_only=True))
    for entry in model.project_owned:
        artifacts.append(
            FileArtifact(
                path=entry["path"],
                content=str(entry.get("content", "")).encode("utf-8"),
                mode=int(str(entry.get("mode", "0644")), 8),
                owner="runtime",
            )
        )

    artifacts.append(
        FileArtifact(
            path=f"{RUNTIME_ROOT}/VERSION",
            content=version_descriptor(ctx).encode("utf-8"),
            mode=0o644,
            owner="runtime",
        )
    )
    artifacts.append(
        FileArtifact(
            path=f"{RUNTIME_ROOT}/local-dev/project.env",
            content=project_env_content(ctx).encode("utf-8"),
            mode=0o644,
            owner="runtime",
        )
    )
    artifacts.append(
        FileArtifact(
            path=f"{RUNTIME_ROOT}/local-dev/README.md",
            content=_local_dev_readme(ctx).encode("utf-8"),
            mode=0o644,
            owner="runtime",
        )
    )
    return artifacts


def version_descriptor(ctx: InstallContext) -> str:
    """Render the runtime descriptor: version, commit and the toolkit that produced the copy."""

    toolkit_root = Path(ctx.toolkit_root).resolve()
    lines = [
        f"version={ctx.toolkit_version}",
        f"commit={toolkit_commit(toolkit_root)}",
        f"toolkit={toolkit_root}",
    ]
    return "\n".join(lines) + "\n"


def toolkit_commit(toolkit_root: Path) -> str:
    """Return the short commit of the toolkit, or "unknown" outside a git checkout."""

    try:
        result = subprocess.run(
            ["git", "-C", str(toolkit_root), "rev-parse", "--short", "HEAD"],
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return "unknown"
    commit = result.stdout.strip()
    if result.returncode != 0 or not commit:
        return "unknown"
    return commit


def project_env_content(ctx: InstallContext) -> str:
    """Render the project knobs file of the runtime."""

    toolkit_root = Path(ctx.toolkit_root)
    template = (toolkit_root / TEMPLATES_DIR / "project.env.tmpl").read_text(encoding="utf-8")
    project = ctx.options.get("project") or Path(ctx.project_root).name
    content = template.replace("{{PROJECT_NAME}}", project).replace(
        "{{REPO_PATH}}", str(Path(ctx.project_root))
    )
    knobs = [
        f"AIDEV_PROFILE={ctx.profile}",
        f"AIDEV_LANGUAGE={ctx.language}",
        f"AIDEV_DEFAULT_BRANCH={ctx.options.get('default_branch', 'main')}",
        f"AIDEV_SOURCE_DIR={language_setting(ctx, 'LANG_SOURCE_DIRS') or 'src'}",
    ]
    for key, option in (
        ("AIDEV_APP_SERVICE", "app_service"),
        ("AIDEV_APP_PORT", "app_port"),
        ("AIDEV_APP_HEALTH_PORT", "app_health_port"),
        ("AIDEV_APP_ALIAS", "app_alias"),
        ("AIDEV_API_PORT", "api_port"),
        ("AIDEV_HEALTH_PORT", "health_port"),
        ("AIDEV_PGDATABASE", "pgdatabase"),
    ):
        if ctx.options.get(option):
            knobs.append(f"{key}={ctx.options[option]}")
    if language_setting(ctx, "LANG_UB_GATES") == "yes":
        knobs.extend(
            [
                "UB_CRAP_MAX=10",
                "UB_DRY_MIN=0.8",
                "UB_MUTATE_MAX_WORKERS=4",
                f"UB_SRC={language_setting(ctx, 'LANG_SOURCE_DIRS') or 'src'}",
            ]
        )
        for name in ("TEST_CMD", "COVERAGE_CMD", "APP_WORKDIR", "KEEP_IMAGE_DIRS"):
            value = language_setting(ctx, f"LANG_UB_{name}")
            if value:
                knobs.append(f"UB_{name}={value}")
    return content.rstrip("\n") + "\n" + "\n".join(knobs) + "\n"


def language_setting(ctx: InstallContext, key: str) -> str:
    """Return one setting from the detected language template."""

    path = (
        Path(ctx.toolkit_root)
        / TEMPLATES_DIR
        / "languages"
        / f"{ctx.language}.env"
    )
    if not path.is_file():
        return ""
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped.startswith("#") or "=" not in stripped:
            continue
        name, _, value = stripped.partition("=")
        if name.strip() == key:
            return value.strip().strip('"')
    return ""


def _file_artifact(
    toolkit_root: Path,
    entry: dict[str, Any],
    target_root: str,
    basename_only: bool = False,
) -> FileArtifact:
    source = entry["source"]
    content = (toolkit_root / source).read_bytes()
    target = f"{target_root}/{Path(source).name}" if basename_only else f"{target_root}/{source}"
    return FileArtifact(
        path=target,
        content=content,
        mode=int(str(entry.get("mode", "0644")), 8),
        owner="runtime",
    )


def _tree_artifacts(toolkit_root: Path, tree: str, target_root: str) -> list[FileArtifact]:
    source_dir = toolkit_root / tree
    artifacts: list[FileArtifact] = []
    for source in sorted(source_dir.rglob("*")):
        if not source.is_file():
            continue
        relative = source.relative_to(source_dir).as_posix()
        mode = 0o755 if source.suffix in {".sh", ".py"} else 0o644
        artifacts.append(
            FileArtifact(
                path=f"{target_root}/{tree}/{relative}",
                content=source.read_bytes(),
                mode=mode,
                owner="runtime",
            )
        )
    return artifacts


def _local_dev_readme(ctx: InstallContext) -> str:
    path = Path(ctx.toolkit_root) / TEMPLATES_DIR / "local-dev-README.md.tmpl"
    if not path.is_file():
        return "# Local development state\n"
    content = path.read_text(encoding="utf-8")
    project = ctx.options.get("project") or Path(ctx.project_root).name
    return content.replace("{{PROJECT_NAME}}", project).replace(
        "{{REPO_PATH}}", str(Path(ctx.project_root))
    )


def environment_state(ctx: InstallContext) -> dict[str, str]:
    """Return the environment variables the runtime needs."""

    return {
        "AIDEV_HOME": str(Path(ctx.project_root) / RUNTIME_ROOT),
        "AIDEV_STATE_HOME": str(state_home(ctx)),
    }


def current_state_home() -> str:
    """Return the state home configured in the environment, if any."""

    return os.environ.get("AIDEV_STATE_HOME", "")
