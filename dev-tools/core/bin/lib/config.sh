#!/usr/bin/env bash
# config.sh — locate the toolkit home and load its configuration. Source this first.
#
# AIDEV_HOME is derived from this file's own location (or taken from the environment), so the folder can be moved.
# Values come from config/ai-dev.local.env (machine-specific, git-ignored) and config/ai-dev.env (defaults). A variable that is
# already exported always wins, so a one-off override is `AIDEV_QDRANT_HTTP_PORT=27333 some-script.sh`.
set -euo pipefail

AIDEV_HOME="${AIDEV_HOME:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../../../.." && pwd -P)}"
export AIDEV_HOME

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

aidev_load_env "$AIDEV_HOME/config/ai-dev.local.env"
aidev_load_env "$AIDEV_HOME/config/ai-dev.env"
