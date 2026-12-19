#!/usr/bin/env bash
# config.sh — locate the toolkit home and load its configuration. Source this first.
#
# AIDEV_HOME is derived from this file's own location (or taken from the environment), so the folder can be moved.
# Values come from config/ai-dev.local.env (machine-specific, git-ignored) and config/ai-dev.env (defaults). A variable that is
# already exported always wins, so a one-off override is `AIDEV_QDRANT_HTTP_PORT=27333 some-script.sh`.
set -euo pipefail

AIDEV_HOME="${AIDEV_HOME:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../../../.." && pwd -P)}"
export AIDEV_HOME

# The runtime descriptor of a project runtime copy: version, commit and the toolkit that produced it.
# AIDEV_TOOLKIT_HOME points at that toolkit when it is still on this machine; AIDEV_RUNTIME_COPY marks
# the folder as a copy, so the machine state falls back to the copy's own local-dev folder.
AIDEV_RUNTIME_VERSION=""
AIDEV_RUNTIME_COMMIT=""
AIDEV_TOOLKIT_HOME=""
if [[ -f "$AIDEV_HOME/VERSION" ]]; then
  while IFS='=' read -r _aidev_key _aidev_value; do
    case "$_aidev_key" in
      version) AIDEV_RUNTIME_VERSION="$_aidev_value" ;;
      commit) AIDEV_RUNTIME_COMMIT="$_aidev_value" ;;
      toolkit) AIDEV_TOOLKIT_HOME="$_aidev_value" ;;
    esac
  done < "$AIDEV_HOME/VERSION"
fi
[[ -d "$AIDEV_TOOLKIT_HOME" ]] || AIDEV_TOOLKIT_HOME=""
AIDEV_RUNTIME_COPY=false
[[ -f "$AIDEV_HOME/install.lock.json" ]] && AIDEV_RUNTIME_COPY=true
export AIDEV_RUNTIME_VERSION AIDEV_RUNTIME_COMMIT AIDEV_TOOLKIT_HOME AIDEV_RUNTIME_COPY

# aidev_load_env <file> — export KEY=VALUE lines that are not already set in the environment.
aidev_load_env() {
  local file="$1" line key val
  [[ -f "$file" ]] || return 0
  while IFS= read -r line || [[ -n "$line" ]]; do
    [[ "$line" =~ ^[[:space:]]*(#|$) ]] && continue
    key="${line%%=*}"; val="${line#*=}"
    [[ "$key" =~ ^[A-Z_][A-Z0-9_]*$ ]] || continue
    [[ -z "${!key+x}" ]] || continue
    val="${val%\"}"; val="${val#\"}"
    export "$key=$val"
  done < "$file"
}

# The machine-wide local configuration lives in the toolkit that produced a runtime copy; the copy's own
# file only fills the gaps, and the defaults come last.
if [[ -n "$AIDEV_TOOLKIT_HOME" ]]; then aidev_load_env "$AIDEV_TOOLKIT_HOME/config/ai-dev.local.env"; fi
aidev_load_env "$AIDEV_HOME/config/ai-dev.local.env"
aidev_load_env "$AIDEV_HOME/config/ai-dev.env"
