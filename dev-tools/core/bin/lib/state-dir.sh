#!/usr/bin/env bash
# state-dir.sh — per-project tool state under projects-dev-notes/<project>/local-dev/. Source after project-root.sh.
#
#   project.env   AIDEV_* knobs (class C). Created once, knobs are only ever appended, never overwritten.
#   env/ tmp/ logs/ backup/   runtime files (class A: agents never open them)
#   README.md     what this folder is
# A value exported in the shell wins over project.env.
set -euo pipefail

_SD_TEMPLATES="$AIDEV_HOME/dev-tools/core/templates"

_sd_info() { echo "[state-dir] $*" >&2; }

# render_template <src> <dest> — fills {{PLACEHOLDER}} values from the environment (empty when unset).
render_template() {
  local src="$1" dest="$2"
  [[ -f "$src" ]] || { _sd_info "ERROR: template not found: $src"; return 1; }
  mkdir -p "$(dirname "$dest")"
  sed -e "s|{{PROJECT_NAME}}|${_SD_PROJECT_NAME:-}|g" \
      -e "s|{{REPO_PATH}}|${_SD_REPO_ROOT:-}|g" \
      -e "s|{{STATE_DIR}}|${_SD_STATE_DIR:-}|g" \
      -e "s|{{APP_SERVICE}}|${AIDEV_APP_SERVICE:-app}|g" \
      -e "s|{{APP_PORT}}|${AIDEV_APP_PORT:-3000}|g" \
      -e "s|{{APP_HEALTH_PORT}}|${AIDEV_APP_HEALTH_PORT:-${AIDEV_APP_PORT:-3000}}|g" \
      -e "s|{{ALIAS}}|${AIDEV_APP_ALIAS:-app}|g" \
      -e "s|{{API_PORT}}|${AIDEV_API_PORT:-5100}|g" \
      -e "s|{{HEALTH_PORT}}|${AIDEV_HEALTH_PORT:-5200}|g" \
      -e "s|{{PGDATABASE}}|${AIDEV_PGDATABASE:-app}|g" \
      -e "s|{{NETWORK}}|${AIDEV_NETWORK:-aidev-net}|g" \
      -e "s|{{PREFIX}}|${AIDEV_PREFIX:-aidev}|g" \
      "$src" > "$dest"
}

# load_project_env <file> — export KEY=VALUE lines that are not already set in the environment.
load_project_env() { aidev_load_env "$1"; }

# derive_pgdatabase <project> — a valid Postgres database name from the project name.
derive_pgdatabase() { printf '%s\n' "$1" | tr '[:upper:]' '[:lower:]' | sed -E 's/[^a-z0-9]+/_/g; s/^_+//; s/_+$//' | cut -c1-60; }

# ensure_state_dir <repo-root> — create the folder, project.env and README once; export STATE_DIR.
ensure_state_dir() {
  _SD_REPO_ROOT="$1"
  _SD_PROJECT_NAME="$(resolve_project_name "$_SD_REPO_ROOT")"
  STATE_DIR="$(resolve_state_dir "$_SD_REPO_ROOT")"
  export STATE_DIR
  mkdir -p "$STATE_DIR/env" "$STATE_DIR/tmp" "$STATE_DIR/logs" "$STATE_DIR/backup"
  # The compose override reads this file; compose refuses to start when it is missing. data/bin/seed.sh fills it with the database password.
  [[ -f "$STATE_DIR/env/database.env" ]] || ( umask 077; : > "$STATE_DIR/env/database.env" )
  if [[ ! -f "$STATE_DIR/project.env" ]]; then
    render_template "$_SD_TEMPLATES/project.env.tmpl" "$STATE_DIR/project.env"
    _sd_info "created $STATE_DIR/project.env"
  fi
  load_project_env "$STATE_DIR/project.env"
  if [[ -n "${AIDEV_REPO_PATH:-}" && "$AIDEV_REPO_PATH" != "$_SD_REPO_ROOT" ]]; then
    _sd_info "WARNING: the notes folder '$_SD_PROJECT_NAME' belongs to $AIDEV_REPO_PATH, not $_SD_REPO_ROOT. Set AIDEV_PROJECT to use a different name."
  fi
  [[ -f "$STATE_DIR/README.md" ]] || render_template "$_SD_TEMPLATES/local-dev-README.md.tmpl" "$STATE_DIR/README.md"
}
