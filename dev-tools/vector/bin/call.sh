#!/usr/bin/env bash
# call.sh: call one tool of one MCP server of the vector stack from the shell, without an editor.
#   call.sh <qdrant|better-qdrant|aperio> --list [--project <name>]
#   call.sh <qdrant|better-qdrant|aperio> <tool> '<json-arguments>' [--project <name>]
# --project defaults to the wired repository you run it in. Prints the tool's text result; exit code 1 when the tool reports an error.
# Examples:  call.sh qdrant search_code '{"query":"where is the health check","limit":5}'   call.sh aperio recall '{"query":"decision"}'
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
server="${1:-}"; tool="${2:-}"; shift 2 || true
args=""; [[ "${1:-}" != --project && -n "${1:-}" ]] && { args="$1"; shift; }
VS_PROJECT=""; VS_SOURCE_PATH="-"; VS_REPO=""
while [[ $# -gt 0 ]]; do
  case "$1" in --project) VS_PROJECT="${2:?--project needs a value}"; shift 2 ;; *) vs_die "unknown option: $1" ;; esac
done
case "$server" in qdrant|better-qdrant|aperio) ;; *) sed -n '2,7p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; exit 2 ;; esac
[[ -n "$tool" ]] || { sed -n '2,7p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; exit 2; }
vs_docker_ok
vs_resolve_project_context
vs_container_running || vs_die "the vector stack is not running. Start it: up.sh"
docker exec -i "$VS_CONTAINER" mcp-call "$server" "$VS_PROJECT" "$tool" ${args:+"$args"}
