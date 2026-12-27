"""Compose-app runtime wiring for ``ai-dev init`` (Option A).

Wires the compose-app project runtime so that ``run.sh up`` works without a
separate ``install.sh`` step: host port allocation,
``docker-compose.override.yaml`` rendering, and the ``dgit.sh`` shim.

The host command does everything: this module is invoked by the wizard during
install, so a CLI-installed compose-app project is fully wired by ``ai-dev init``
and never needs the toolkit's ``install.sh``.
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

from .context import InstallContext

_COMPOSE_FILENAMES = (
    "docker-compose.yaml",
    "docker-compose.yml",
    "compose.yaml",
    "compose.yml",
)
_SERVICE_PATTERN = re.compile(r"^  ([A-Za-z0-9_.-]+):[ \t]*$")
_BUILD_PATTERN = re.compile(r"^    build:")
_ITEM_PATTERN = re.compile(r"^      - (.*)")
_LEAVES_SERVICES = re.compile(r"[^ \t#]")
_TEMPLATE_NAME = "docker-compose.override.yaml.tmpl"
_TEMPLATES_DIR = "dev-tools/core/templates"
_CONFIG_NAME = "config/ai-dev.env"
_DGIT_TARGET = Path("ai-dev") / "dev-tools" / "core" / "bin" / "dgit.sh"


def compose_file(repo_root: Path) -> Path | None:
    """Return the first compose file present in the repo, else None."""

    for filename in _COMPOSE_FILENAMES:
        candidate = repo_root / filename
        if candidate.is_file():
            return candidate
    return None


def compose_app_service(repo_root: Path) -> str | None:
    """Name of the first compose service that is built from source."""

    compose_path = compose_file(repo_root)
    if compose_path is None:
        return None
    try:
        lines = compose_path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    in_services = False
    service_name: str | None = None
    for line in lines:
        if re.fullmatch(r"services:[ \t]*", line):
            in_services = True
            continue
        if not in_services:
            continue
        if _LEAVES_SERVICES.fullmatch(line):
            in_services = False
            continue
        service_match = _SERVICE_PATTERN.fullmatch(line)
        if service_match:
            service_name = service_match.group(1)
        if service_name and _BUILD_PATTERN.match(line):
            return service_name
    return None


def compose_app_port(repo_root: Path, service: str) -> str | None:
    """Container port of the first published port of the named service."""

    compose_path = compose_file(repo_root)
    if compose_path is None or not service:
        return None
    try:
        lines = compose_path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    in_services = False
    in_ports = False
    current_service: str | None = None
    for line in lines:
        if re.fullmatch(r"services:[ \t]*", line):
            in_services = True
            continue
        if not in_services:
            continue
        if _LEAVES_SERVICES.fullmatch(line):
            in_services = False
            continue
        service_match = _SERVICE_PATTERN.fullmatch(line)
        if service_match:
            current_service = service_match.group(1)
            in_ports = False
            continue
        if current_service == service and re.fullmatch(r"    ports:[ \t]*", line):
            in_ports = True
            continue
        if current_service == service and in_ports and re.fullmatch(r"    [A-Za-z_]", line):
            in_ports = False
            continue
        if current_service == service and in_ports:
            item_match = _ITEM_PATTERN.fullmatch(line)
            if item_match:
                value = item_match.group(1).strip().strip('"').strip("'")
                parts = value.split(":")
                port = parts[-1].split("/")[0]
                if port.isdigit():
                    return port
    return None


def ports_alias_for(project: str) -> str:
    """Normalise a project name into a lowercase, hyphenated network alias."""

    alias = re.sub(r"[^a-z0-9]+", "-", project.lower())
    alias = re.sub(r"-+", "-", alias).strip("-")
    return alias or "app"


def derive_pgdatabase(project: str) -> str:
    """Derive a valid Postgres database name from a project name."""

    name = re.sub(r"[^a-z0-9]+", "_", project.lower())
    name = re.sub(r"_+", "_", name).strip("_")
    return name[:60] or "app"


def _load_env(toolkit_root: Path) -> dict[str, str]:
    """Read KEY=VALUE settings from config/ai-dev.env (environment overrides win)."""

    settings: dict[str, str] = {}
    path = toolkit_root / _CONFIG_NAME
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or "=" not in stripped:
                continue
            key, _, value = stripped.partition("=")
            settings[key.strip()] = value.strip().strip('"')
    return settings


def port_ranges(toolkit_root: Path) -> tuple[str, str]:
    """Return (api_range, health_range) from config/ai-dev.env."""

    settings = _load_env(toolkit_root)
    return (
        settings.get("AIDEV_API_PORT_RANGE", "5100-5199"),
        settings.get("AIDEV_HEALTH_PORT_RANGE", "5200-5299"),
    )


def ports_file(toolkit_root: Path) -> Path:
    """Return the host port registry path (overridable via AIDEV_PORTS_FILE)."""

    override = os.environ.get("AIDEV_PORTS_FILE")
    if override:
        return Path(override)
    return toolkit_root / "registry" / "ports.tsv"


def _ports_rows(ports_file: Path) -> list[list[str]]:
    if not ports_file.is_file():
        return []
    rows: list[list[str]] = []
    for line in ports_file.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        parts = stripped.split("\t")
        if len(parts) >= 4:
            rows.append(parts)
    return rows


def ports_row(ports_file: Path, project: str) -> list[str] | None:
    """Return the existing registry row for a project, else None."""

    for row in _ports_rows(ports_file):
        if row[0] == project:
            return row
    return None


def _first_free(used: set[str], min_max: str) -> int | None:
    minimum, _, maximum = min_max.partition("-")
    for port in range(int(minimum), int(maximum) + 1):
        if str(port) not in used:
            return port
    return None


def allocate_ports(
    ports_file: Path,
    project: str,
    alias: str,
    api_range: str,
    health_range: str,
    persist: bool = False,
) -> tuple[str, str, str]:
    """Resolve (alias, api_port, health_port) for a project.

    Reuses an existing registry row. Otherwise allocates the first free ports and,
    when ``persist`` is true, appends a row to the registry.
    """

    existing = ports_row(ports_file, project)
    if existing is not None:
        return existing[1], existing[2], existing[3]

    rows = _ports_rows(ports_file)
    used_aliases = {row[1] for row in rows}
    if alias in used_aliases:
        raise ValueError(f"alias '{alias}' is already used by another project")
    used_api = {row[2] for row in rows}
    used_health = {row[3] for row in rows}

    api = _first_free(used_api, api_range)
    if api is None:
        raise ValueError(f"no free API port in {api_range}")
    health = _first_free(used_health, health_range)
    if health is None:
        raise ValueError(f"no free health port in {health_range}")

    if persist:
        ports_file.parent.mkdir(parents=True, exist_ok=True)
        if not ports_file.is_file():
            example = ports_file.with_name("ports.tsv.example")
            header = "# project\talias\tapi\thealth\n"
            if example.is_file():
                header = example.read_text(encoding="utf-8")
                if not header.endswith("\n"):
                    header += "\n"
            ports_file.write_text(header, encoding="utf-8")
        ports_file.write_text(
            ports_file.read_text(encoding="utf-8")
            + f"{project}\t{alias}\t{api}\t{health}\n",
            encoding="utf-8",
        )
    return alias, str(api), str(health)


def render_override(toolkit_root: Path, values: dict[str, str]) -> str:
    """Render the compose override template with the resolved wiring values."""

    template = (toolkit_root / _TEMPLATES_DIR / _TEMPLATE_NAME).read_text(encoding="utf-8")
    defaults = {
        "PROJECT_NAME": values.get("project", "app"),
        "REPO_PATH": values.get("repo_path", ""),
        "STATE_DIR": values.get("state_dir", ""),
        "APP_SERVICE": values.get("app_service", "app"),
        "APP_PORT": values.get("app_port", "3000"),
        "APP_HEALTH_PORT": values.get("app_health_port", values.get("app_port", "3000")),
        "ALIAS": values.get("app_alias", "app"),
        "API_PORT": values.get("api_port", "5100"),
        "HEALTH_PORT": values.get("health_port", "5200"),
        "PGDATABASE": values.get("pgdatabase", "app"),
        "NETWORK": values.get("network", "aidev-net"),
        "PREFIX": values.get("prefix", "aidev"),
    }
    content = template
    for key, value in defaults.items():
        content = content.replace("{{" + key + "}}", str(value))
    return content


def compose_wiring_values(
    ctx: InstallContext,
    toolkit_root: Path,
    persist: bool = False,
) -> dict[str, str]:
    """Resolve all compose-app wiring values for a project.

    Reuses an existing registry row or allocates first-free host ports. When
    ``persist`` is true the registry row is appended to the port registry.
    """

    project_root = ctx.project_root
    project = ctx.options.get("project") or project_root.name
    service = compose_app_service(project_root)
    container_port = compose_app_port(project_root, service) if service else ""
    app_port = container_port or ctx.options.get("app_port") or "3000"

    api_range, health_range = port_ranges(toolkit_root)
    registry = ports_file(toolkit_root)
    alias = ports_alias_for(project)
    alias, api_port, health_port = allocate_ports(
        registry, project, alias, api_range, health_range, persist=persist
    )
    pgdatabase = derive_pgdatabase(project)
    state_home = ctx.options.get("state_home") or str(project_root / "ai-dev" / "local-dev")
    settings = _load_env(toolkit_root)

    return {
        "project": project,
        "repo_path": str(project_root),
        "state_dir": state_home,
        "app_service": service or "app",
        "app_port": app_port,
        "app_health_port": app_port,
        "app_alias": alias,
        "api_port": api_port,
        "health_port": health_port,
        "pgdatabase": pgdatabase,
        "network": settings.get("AIDEV_NETWORK", "aidev-net"),
        "prefix": settings.get("AIDEV_PREFIX", "aidev"),
    }


def override_path(project_root: Path) -> Path:
    """Return the project's compose override path."""

    return project_root / "docker-compose.override.yaml"


def ensure_state_dir(state_home: Path, output=None) -> list[dict[str, str]]:
    """Mirror install.sh's ensure_state_dir: create the state folder structure
    and the empty database.env the compose override references as an env_file."""

    changes: list[dict[str, str]] = []
    for sub in ("env", "tmp", "logs", "backup"):
        (state_home / sub).mkdir(parents=True, exist_ok=True)
    database_env = state_home / "env" / "database.env"
    if not database_env.is_file():
        database_env.write_text("", encoding="utf-8")
        database_env.chmod(0o600)
        changes.append(
            {
                "path": str(database_env),
                "action": "created",
                "detail": "empty database.env for the compose override env_file",
            }
        )
    if output is not None:
        for change in changes:
            output(f"[compose] {change['action']:10} {change['path']} ({change['detail']})")
    return changes


def apply_compose_wiring(
    project_root: Path,
    toolkit_root: Path,
    ctx: InstallContext,
    *,
    output=None,
) -> list[dict[str, str]]:
    """Apply compose-app runtime wiring to a project.

    Persists the host port registry row, renders ``docker-compose.override.yaml``
    only when it is absent (project extras are never touched), creates the
    ``dgit.sh`` shim so git runs inside the application container, and ensures the
    state folder structure (``env/``, ``tmp/``, ``logs/``, ``backup/``) plus the
    empty ``env/database.env`` the compose override references. Returns a list of
    change records for reporting.
    """

    changes: list[dict[str, str]] = []
    values = compose_wiring_values(ctx, toolkit_root, persist=True)

    project = ctx.options.get("project") or project_root.name
    registry = ports_file(toolkit_root)
    if not ports_row(registry, project):
        changes.append(
            {
                "path": str(registry),
                "action": "created",
                "detail": f"allocated api {values['api_port']}, health {values['health_port']}",
            }
        )

    # State folder structure mirrors install.sh's ensure_state_dir so the compose
    # override's env_file (env/database.env) exists for `run.sh up`.
    state_home = Path(values["state_dir"])
    changes.extend(ensure_state_dir(state_home, output=None))

    override = override_path(project_root)
    if not override.is_file():
        override.write_text(render_override(toolkit_root, values), encoding="utf-8")
        changes.append(
            {
                "path": str(override),
                "action": "created",
                "detail": "rendered docker-compose.override.yaml",
            }
        )

    dgit = project_root / "dgit.sh"
    if not dgit.is_symlink():
        dgit.symlink_to(_DGIT_TARGET)
        changes.append(
            {
                "path": "dgit.sh",
                "action": "created",
                "detail": f"dgit.sh -> {_DGIT_TARGET}",
            }
        )

    if output is not None:
        for change in changes:
            output(f"[compose] {change['action']:10} {change['path']} ({change['detail']})")
    return changes
