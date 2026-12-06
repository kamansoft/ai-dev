#!/usr/bin/env bash
# mcp-launch.sh: start one MCP server of the vector stack for the repository the editor opened.
#   usage: mcp-launch.sh <qdrant|better-qdrant|aperio> [--project <name>]
# One user-level MCP entry per server serves every wired repository: the editor starts this script with the workspace folder as the
# working directory, the script finds that repository's project and runs
#   docker exec -i <prefix>-vector mcp-<server> --project <name>
# stdout belongs to the MCP protocol, so every message here goes to stderr.
set -euo pipefail
CORE_LIB="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../core/bin/lib" && pwd -P)"
# shellcheck disable=SC1091
source "$CORE_LIB/config.sh"
source "$CORE_LIB/project-root.sh"
VS_CONTAINER="${AIDEV_PREFIX}-vector"
err() { echo "[mcp-launch] $*" >&2; exit 1; }

server="${1:-}"; shift || true
case "$server" in qdrant|better-qdrant|aperio) ;; *) err "usage: mcp-launch.sh <qdrant|better-qdrant|aperio> [--project <name>]" ;; esac
project=""
while [[ $# -gt 0 ]]; do
  case "$1" in --project) project="${2:?--project needs a value}"; shift ;; *) err "unknown option: $1" ;; esac
  shift
done

if [[ -z "$project" ]]; then
  root="$(resolve_project_root 2>/dev/null)" || err "the working directory ($PWD) is not inside a git repository; open a repository folder"
  project="$(resolve_project_name "$root")"
fi
[[ "$project" =~ ^[A-Za-z0-9][A-Za-z0-9._-]*$ ]] || err "invalid project name '$project'"

# Only wired projects have a notes folder with local-dev/project.env (install.sh creates it).
notes="$AIDEV_HOME/projects-dev-notes/$project"
[[ -f "$notes/local-dev/project.env" ]] || err "'$project' is not wired (no $notes/local-dev/project.env). Run dev-tools/core/bin/install.sh in the repository."

docker info >/dev/null 2>&1 || err "Docker daemon not reachable"
[[ "$(docker inspect -f '{{.State.Status}}' "$VS_CONTAINER" 2>/dev/null || true)" == running ]] \
  || err "$VS_CONTAINER is not running. Start it: dev-tools/vector/bin/up.sh"

exec docker exec -i "$VS_CONTAINER" "mcp-$server" --project "$project"
