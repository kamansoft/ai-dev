#!/usr/bin/env bash
# project-root.sh — resolve the repository the user works in, the project name and its state folder. Source after config.sh.
#
# The repository is where the user stands (git top level of $PWD), never where this toolkit lives, so every script is byte-identical
# for every project. Order: $AIDEV_REPO_ROOT, git top level, the nearest folder with a compose file.
set -euo pipefail

resolve_project_root() {
  if [[ -n "${AIDEV_REPO_ROOT:-}" ]]; then
    if [[ -d "$AIDEV_REPO_ROOT" ]]; then (cd "$AIDEV_REPO_ROOT" && pwd -P); return 0; fi
    echo "[project-root] ERROR: AIDEV_REPO_ROOT is set but not a directory: $AIDEV_REPO_ROOT" >&2; return 1
  fi
  local root
  if root="$(git -C "$PWD" rev-parse --show-toplevel 2>/dev/null)" && [[ -n "$root" ]]; then printf '%s\n' "$root"; return 0; fi
  local d="$PWD" f
  while [[ "$d" != "/" ]]; do
    for f in docker-compose.yaml docker-compose.yml compose.yaml compose.yml; do
      [[ -f "$d/$f" ]] && { printf '%s\n' "$d"; return 0; }
    done
    d="$(dirname "$d")"
  done
  echo "[project-root] ERROR: could not find the repository. Run from inside a git repository, or set AIDEV_REPO_ROOT." >&2
  return 1
}

# resolve_project_name <repo-root> — the folder name under projects-dev-notes/.
resolve_project_name() { printf '%s\n' "${AIDEV_PROJECT:-$(basename "$1")}"; }

# resolve_state_dir_for_project <project-name> — the per-project state folder (knobs, logs, backups).
# AIDEV_STATE_HOME wins when the developer points it somewhere; otherwise the toolkit that produced the
# runtime copy hosts the state; a copy without its toolkit keeps the state in its own local-dev folder.
resolve_state_dir_for_project() {
  local project="$1"
  if [[ -n "${AIDEV_STATE_HOME:-}" ]]; then printf '%s\n' "$AIDEV_STATE_HOME"; return 0; fi
  # A runtime copy keeps its own state under ai-dev/local-dev, exactly where
  # `ai-dev init` wrote project.env. Check this before the toolkit home so a
  # CLI-installed project finds its knobs instead of looking in the toolkit.
  if [[ "${AIDEV_RUNTIME_COPY:-false}" == true ]]; then printf '%s\n' "$AIDEV_HOME/local-dev"; return 0; fi
  if [[ -n "${AIDEV_TOOLKIT_HOME:-}" ]]; then printf '%s\n' "$AIDEV_TOOLKIT_HOME/projects-dev-notes/$project/local-dev"; return 0; fi
  printf '%s\n' "$AIDEV_HOME/projects-dev-notes/$project/local-dev"
}

# resolve_state_dir <repo-root> — per-project tool state.
resolve_state_dir() { resolve_state_dir_for_project "$(resolve_project_name "$1")"; }
